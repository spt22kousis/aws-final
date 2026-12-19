"""控制機的背景程式：每 5 秒掃一次 DynamoDB，把每個還沒結束的工作往下推一步。

狀態流程（README 第二節「共用約定」）：
    queued → splitting → encoding(phase=probe) → encoding(phase=encode) → merging → done
    只轉音訊：queued → encoding(phase=audio) → done（worker 寫 done）

新的控制機開機也是跑這個迴圈，卡在 splitting、merging 的工作會被重做（輸出檔名固定，覆蓋就好），
所以「接手」不用另外寫。

執行：python -m app.control
"""

from __future__ import annotations

import json
import shutil
import tempfile
import time
import traceback
from pathlib import Path

from boto3.dynamodb.conditions import Attr

from . import common as c
from . import encode

ACTIVE = ["queued", "splitting", "encoding", "merging"]
POLL_SECONDS = 5
STALL_SECONDS = 900      # encoding 超過 15 分鐘沒有任何進度，就把缺的段重送一次
TASK_SUFFIX = {"transcode": "_enc", "subtitle": "_sub", "audio": "_aac"}


def log(job_id: str, msg: str) -> None:
    print(f"[{job_id}] {msg}", flush=True)


def scan_active():
    kw = {"FilterExpression": Attr("status").is_in(ACTIVE), "ConsistentRead": True}
    while True:
        page = c.table().scan(**kw)
        yield from page["Items"]
        if "LastEvaluatedKey" not in page:
            return
        kw["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def send_messages(messages: list[dict]) -> None:
    for i in range(0, len(messages), 10):
        batch = messages[i:i + 10]
        resp = c.sqs().send_message_batch(
            QueueUrl=c.queue_url(),
            Entries=[{"Id": str(n), "MessageBody": json.dumps(m)} for n, m in enumerate(batch)])
        if resp.get("Failed"):
            raise RuntimeError(f"SQS 送訊息失敗：{resp['Failed']}")


def segment_messages(job: dict, kind: str, indices: list[int]) -> list[dict]:
    starts = [float(x) for x in job["seg_starts"]]
    bitrates = c.plain(job.get("bitrates") or {})
    return [{
        "job_id": job["job_id"], "kind": kind, "index": i, "start": starts[i], "task": job["task"],
        "bitrate_kbps": bitrates.get(c.idx(i)) if kind == "encode" else None,
        "subtitle": c.file_of(job, "subtitle"), "has_fonts": bool(c.font_names(job)),
        "skip_frames": int(job.get("seg0_skip_frames") or 0) if i == 0 else 0,
    } for i in indices]


def output_name(job: dict, has_video: bool = True) -> str:
    video = c.file_of(job, "video")
    stem = Path(video).stem
    if job["task"] == "audio":
        return stem + TASK_SUFFIX["audio"] + encode.audio_output_suffix(video, has_video)
    return stem + TASK_SUFFIX[job["task"]] + ".mp4"


# ---------- 各步驟 ----------

def do_split(job: dict) -> None:
    job_id = job["job_id"]
    if job["status"] == "queued" and not c.set_fields(job_id, {"status": "splitting"}, expect_status="queued"):
        return
    if job["task"] == "audio":
        c.set_fields(job_id, {"status": "encoding", "phase": "audio", "segments_total": 1,
                              "seg_starts": [c.num(0)], "seg_durations": [c.num(0)]})
        send_messages([{"job_id": job_id, "kind": "audio", "index": 0, "start": 0, "task": "audio",
                        "bitrate_kbps": None, "subtitle": None, "has_fonts": False}])
        log(job_id, "只轉音訊，已送給 worker")
        return

    video = c.file_of(job, "video")
    seconds = float(job.get("segment_seconds") or encode.default_segment_seconds())
    t0 = time.time()
    work = Path(tempfile.mkdtemp(prefix=f"tc-split-{job_id}-"))
    try:
        src = work / video
        c.s3().download_file(c.in_bucket(), c.input_key(job_id, video, "video"), str(src))
        info = encode.probe(src)
        if not info.has_video:
            raise encode.EncodeError("影片裡沒有視訊，請改用「只轉音訊」")

        audio_bytes = 0
        if info.has_audio:
            audio = work / "audio.m4a"
            encode.extract_audio(src, audio)
            audio_bytes = audio.stat().st_size
            c.s3().upload_file(str(audio), c.in_bucket(), c.audio_key(job_id))

        segs = encode.split(src, work / "seg", seconds)
        for s in segs:
            c.s3().upload_file(str(s.path), c.in_bucket(), c.seg_key(job_id, s.index))

        fields = {
            "segments_total": len(segs),
            "seg_starts": [c.num(round(s.start, 6)) for s in segs],
            "seg_durations": [c.num(round(s.duration, 6)) for s in segs],
            "seg0_skip_frames": segs[0].skip_frames,
            "audio_bytes": audio_bytes, "has_audio": info.has_audio,
            "width": info.width, "height": info.height, "duration": c.num(round(info.duration, 3)),
            "probe_bytes": {}, "split_seconds": c.num(round(time.time() - t0, 2)),
        }
        method = job.get("method") or "complexity"
        durations = [s.duration for s in segs]
        budget = video_budget(job, durations, audio_bytes)
        if budget <= 0:
            raise encode.EncodeError("指定大小太小，連音訊都放不下")
        if method == "uniform":
            kbps = max(encode.MIN_KBPS, round(budget / sum(durations) / 1000))
            fields |= {"phase": "encode", "bitrates": {c.idx(i): kbps for i in range(len(segs))}}
        else:
            fields["phase"] = "probe"
        fields["status"] = "encoding"
        # 先改狀態再送訊息；中間掛掉的話，check_stall 會把沒送出去的補送
        if not c.set_fields(job_id, fields, expect_status="splitting"):
            return
        job = {**job, **fields}
        send_messages(segment_messages(job, fields["phase"], list(range(len(segs)))))
        log(job_id, f"切成 {len(segs)} 段，花 {time.time() - t0:.1f} 秒，phase={fields['phase']}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _overhead(job: dict) -> float:
    return float(job["overhead"]) if job.get("overhead") is not None else encode.default_overhead()


def video_budget(job: dict, durations: list[float], audio_bytes: int) -> float:
    """視訊可以用的總位元數：指定位元率就是 位元率 × 長度；指定大小就扣掉音訊和封裝的空間。"""
    if job.get("video_kbps") is not None:
        return encode.bitrate_bits(float(job["video_kbps"]), durations)
    return encode.video_bits(float(job["target_mb"]), audio_bytes, _overhead(job))


def do_allocate(job: dict) -> None:
    job_id = job["job_id"]
    n = int(job["segments_total"])
    probe = c.plain(job["probe_bytes"])
    sizes = [int(probe[c.idx(i)]) for i in range(n)]
    durations = [float(x) for x in job["seg_durations"]]
    alpha = float(job["alpha"]) if job.get("alpha") is not None else None
    budget = video_budget(job, durations, int(job.get("audio_bytes") or 0))
    kbps = encode.allocate_bits(sizes, durations, budget, alpha=alpha)
    bitrates = {c.idx(i): k for i, k in enumerate(kbps)}
    if not c.set_fields(job_id, {"phase": "encode", "bitrates": bitrates}, expect_status="encoding"):
        return
    send_messages(segment_messages({**job, "bitrates": bitrates}, "encode", list(range(n))))
    log(job_id, f"位元分配完成：{min(kbps)}–{max(kbps)} kbps")


def do_merge(job: dict) -> None:
    job_id = job["job_id"]
    if job["status"] == "encoding" and not c.set_fields(job_id, {"status": "merging"}, expect_status="encoding"):
        return
    n = int(job["segments_total"])
    t0 = time.time()
    work = Path(tempfile.mkdtemp(prefix=f"tc-merge-{job_id}-"))
    try:
        parts = []
        for i in range(n):
            p = work / f"{c.idx(i)}.mp4"
            c.s3().download_file(c.in_bucket(), c.enc_key(job_id, i), str(p))
            parts.append(p)
        audio = None
        if job.get("has_audio"):
            audio = work / "audio.m4a"
            c.s3().download_file(c.in_bucket(), c.audio_key(job_id), str(audio))
        name = output_name(job)
        out = work / "out" / name
        out.parent.mkdir()
        encode.merge(parts, audio, out)
        key = f"jobs/{job_id}/{name}"
        c.s3().upload_file(str(out), c.out_bucket(), key)
        size = out.stat().st_size
        c.set_fields(job_id, {"status": "done", "output_key": key, "output_bytes": size,
                              "merge_seconds": c.num(round(time.time() - t0, 2)), "finished_at": c.now()})
        target = float(job.get("target_mb") or 0)
        if target:
            note = f"，和目標差 {(size / 1e6 - target) / target * 100:+.2f}%"
        else:
            dur = float(job.get("duration") or 0)
            note = f"，整體平均 {size * 8 / dur / 1000:.0f} kbps（含音訊）" if dur else ""
        log(job_id, f"合併完成：{size / 1e6:.2f} MB{note}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def check_stall(job: dict) -> None:
    """encoding 很久沒進度：把還沒完成的段重送一次。worker 的輸出檔名固定，重送不會出錯。"""
    if time.time() - float(job.get("updated_at") or 0) < STALL_SECONDS:
        return
    n = int(job["segments_total"])
    phase = job.get("phase")
    if phase == "probe":
        done = set((job.get("probe_bytes") or {}).keys())
    elif phase == "encode":
        done = set(job.get("encoded") or set())
    else:  # audio
        done = set(job.get("encoded") or set())
    missing = [i for i in range(n) if c.idx(i) not in done]
    if not missing:
        return
    kind = "audio" if phase == "audio" else phase
    if kind == "audio":
        msgs = [{"job_id": job["job_id"], "kind": "audio", "index": 0, "start": 0, "task": "audio",
                 "bitrate_kbps": None, "subtitle": None, "has_fonts": False}]
    else:
        msgs = segment_messages(job, kind, missing)
    send_messages(msgs)
    c.set_fields(job["job_id"], {"resent": int(job.get("resent") or 0) + len(missing)})
    log(job["job_id"], f"{STALL_SECONDS} 秒沒進度，重送 {len(missing)} 段")


def step(job: dict) -> None:
    st, phase = job["status"], job.get("phase")
    if st in ("queued", "splitting"):
        do_split(job)
    elif st == "encoding" and phase == "probe":
        if len(job.get("probe_bytes") or {}) >= int(job["segments_total"]):
            do_allocate(job)
        else:
            check_stall(job)
    elif st == "encoding" and phase == "encode":
        if len(job.get("encoded") or set()) >= int(job["segments_total"]):
            do_merge(job)
        else:
            check_stall(job)
    elif st == "encoding" and phase == "audio":
        check_stall(job)
    elif st == "merging":
        do_merge(job)


def run_once() -> int:
    """掃一輪，回傳處理了幾個工作（測試用）。"""
    n = 0
    for job in scan_active():
        n += 1
        try:
            step(job)
        except Exception as e:  # noqa: BLE001 — 一個工作壞掉不能讓整個迴圈停掉
            traceback.print_exc()
            c.fail(job["job_id"], f"{type(e).__name__}: {e}")
    return n


def main() -> None:
    print("control 開始", flush=True)
    while True:
        try:
            run_once()
        except Exception:  # noqa: BLE001 — 例如暫時連不上 DynamoDB
            traceback.print_exc()
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()

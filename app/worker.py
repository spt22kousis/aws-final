"""worker：從 SQS 拿一則訊息（一段），轉好傳回 S3，更新 DynamoDB。

訊息種類（README 第二節「共用約定」）：
    probe   用最快的設定轉一次，記下大小（量複雜度）
    encode  用分到的位元率做兩階段編碼（燒字幕的話先把時間加回段落起點）
    audio   只轉音訊，整支一次做完，直接寫成品

重點：
    - 一次只拿一則：c5.large 只有 2 vCPU，x264 自己會用滿。
    - 轉檔期間每分鐘把訊息的隱藏時間延長到 3 分鐘；worker 死掉的話，3 分鐘內段落就回到佇列；
      一段處理超過 30 分鐘就不再延長（當成卡死），段落一樣會回到佇列。
    - 成功才刪訊息；輸出檔名固定、encoded 是 set，同一段轉兩次也不會出錯。

執行：python -m app.worker
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
import traceback
from pathlib import Path

from . import common as c
from . import encode

VISIBILITY_SECONDS = 180
HEARTBEAT_SECONDS = 60
MAX_SEGMENT_SECONDS = 1800  # 一段最多處理 30 分鐘，超過就當這台卡住了（見 heartbeat）
MAX_RECEIVES = 3          # 和 SQS 的 maxReceiveCount 一樣；第 3 次也失敗就把工作設成 failed
# 每個程式自己一份快取（同一台機器跑多個 worker 時才不會互搶同一個檔案）
CACHE = Path(tempfile.gettempdir()) / "tc-cache" / str(os.getpid())
CACHE_KEEP_SECONDS = 3600


def heartbeat(receipt: str, stop: threading.Event, limit: float | None = None) -> None:
    """處理中每分鐘延長隱藏時間。超過 limit 秒就不再延長：
    worker 卡死（ffmpeg 或下載停住）時，訊息會在 3 分鐘後回到佇列給別台做，
    不會一直「處理中」擋住縮回 0 台。"""
    deadline = time.time() + (MAX_SEGMENT_SECONDS if limit is None else limit)
    while not stop.wait(HEARTBEAT_SECONDS):
        if time.time() >= deadline:
            print("這段處理太久，不再延長隱藏時間，讓別台重做", flush=True)
            return
        try:
            c.sqs().change_message_visibility(QueueUrl=c.queue_url(), ReceiptHandle=receipt,
                                              VisibilityTimeout=VISIBILITY_SECONDS)
        except Exception:  # noqa: BLE001
            traceback.print_exc()


def subtitle_files(job_id: str, subtitle: str, has_fonts: bool) -> tuple[Path, Path | None]:
    """下載字幕和字型。同一個工作的每一段都用同一份，快取在本機。"""
    d = CACHE / job_id
    ass = d / subtitle
    fonts = d / "fonts"
    done = d / ".ok"
    if not done.exists():
        clean_cache()
        shutil.rmtree(d, ignore_errors=True)        # 上次下載到一半的殘骸
        d.mkdir(parents=True, exist_ok=True)
        c.s3().download_file(c.in_bucket(), c.input_key(job_id, subtitle, "subtitle"), str(ass))
        if has_fonts:
            fonts.mkdir(exist_ok=True)
            pages = c.s3().get_paginator("list_objects_v2").paginate(
                Bucket=c.in_bucket(), Prefix=c.fonts_prefix(job_id))
            for page in pages:
                for obj in page.get("Contents", []):
                    name = obj["Key"].rsplit("/", 1)[-1]
                    if name:
                        c.s3().download_file(c.in_bucket(), obj["Key"], str(fonts / name))
        done.touch()
    return ass, (fonts if has_fonts else None)


def clean_cache() -> None:
    """刪掉一小時沒用到的工作快取，避免硬碟被字型塞滿。"""
    if not CACHE.is_dir():
        return
    cutoff = time.time() - CACHE_KEEP_SECONDS
    for d in CACHE.iterdir():
        try:
            if d.stat().st_mtime < cutoff:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def put_metric(name: str, value: float, kind: str) -> None:
    try:
        c.cloudwatch().put_metric_data(Namespace="tc", MetricData=[{
            "MetricName": name, "Value": value, "Unit": "Seconds",
            "Dimensions": [{"Name": "Kind", "Value": kind}]}])
    except Exception:  # noqa: BLE001 — 送不出指標不影響轉檔
        pass


def handle(msg: dict, work: Path) -> None:
    job_id, i, kind = msg["job_id"], int(msg["index"]), msg["kind"]
    t0 = time.time()

    if kind == "audio":
        job = c.get_job(job_id)
        video = c.file_of(job, "video")
        src = work / video
        c.s3().download_file(c.in_bucket(), c.input_key(job_id, video, "video"), str(src))
        info = encode.probe(src)
        if not info.has_audio:
            raise encode.EncodeError("檔案裡沒有音訊")
        from .control import output_name  # 命名規則只寫在一個地方
        name = output_name(job, info.has_video)
        out = work / name
        encode.audio_only(src, out)
        key = f"jobs/{job_id}/{name}"
        c.s3().upload_file(str(out), c.out_bucket(), key)
        c.table().update_item(
            Key={"job_id": job_id},
            UpdateExpression="ADD encoded :s SET #st = :d, output_key = :k, output_bytes = :b, "
                             "finished_at = :t, updated_at = :t",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={":s": {c.idx(0)}, ":d": "done", ":k": key,
                                       ":b": out.stat().st_size, ":t": c.now()})
        put_metric("SegmentSeconds", time.time() - t0, kind)
        return

    seg = work / "seg.mp4"
    c.s3().download_file(c.in_bucket(), c.seg_key(job_id, i), str(seg))

    skip = int(msg.get("skip_frames") or 0)
    if kind == "probe":
        size = encode.probe_size(seg, work, skip_frames=skip)
        c.table().update_item(
            Key={"job_id": job_id},
            UpdateExpression="SET probe_bytes.#i = :v, updated_at = :t",
            ExpressionAttributeNames={"#i": c.idx(i)},
            ExpressionAttributeValues={":v": size, ":t": c.now()})
    elif kind == "encode":
        ass = fonts = None
        if msg.get("subtitle"):
            ass, fonts = subtitle_files(job_id, msg["subtitle"], bool(msg.get("has_fonts")))
        out = work / "enc.mp4"
        encode.encode_segment(seg, out, int(msg["bitrate_kbps"]), start=float(msg["start"]),
                              ass=ass, fonts_dir=fonts, skip_frames=skip)
        c.s3().upload_file(str(out), c.in_bucket(), c.enc_key(job_id, i))
        c.table().update_item(
            Key={"job_id": job_id},
            UpdateExpression="ADD encoded :s SET updated_at = :t",
            ExpressionAttributeValues={":s": {c.idx(i)}, ":t": c.now()})
    else:
        raise ValueError(f"不認得的訊息種類：{kind}")
    put_metric("SegmentSeconds", time.time() - t0, kind)


def process(m: dict) -> bool:
    """處理一則 SQS 訊息。成功回傳 True（訊息已刪）。"""
    msg = json.loads(m["Body"])
    stop = threading.Event()
    hb = threading.Thread(target=heartbeat, args=(m["ReceiptHandle"], stop), daemon=True)
    hb.start()
    work = Path(tempfile.mkdtemp(prefix="tc-work-"))
    t0 = time.time()
    try:
        job = c.get_job(msg["job_id"])
        if job is None or job.get("status") == "failed":
            print(f"[{msg['job_id']}] 工作不存在或已失敗，丟掉這則訊息", flush=True)
        else:
            handle(msg, work)
            print(f"[{msg['job_id']}] {msg['kind']} 第 {msg['index']} 段完成，{time.time() - t0:.1f} 秒", flush=True)
        c.sqs().delete_message(QueueUrl=c.queue_url(), ReceiptHandle=m["ReceiptHandle"])
        return True
    except Exception as e:  # noqa: BLE001 — 不刪訊息，隱藏時間到了 SQS 會重送
        traceback.print_exc()
        receives = int(m.get("Attributes", {}).get("ApproximateReceiveCount", "1"))
        if receives >= MAX_RECEIVES:
            c.fail(msg["job_id"], f"第 {msg.get('index')} 段（{msg.get('kind')}）試了 {receives} 次都失敗："
                                  f"{type(e).__name__}: {e}")
        return False
    finally:
        stop.set()
        shutil.rmtree(work, ignore_errors=True)


def poll_once(wait_seconds: int = 20) -> int:
    resp = c.sqs().receive_message(QueueUrl=c.queue_url(), MaxNumberOfMessages=1,
                                   WaitTimeSeconds=wait_seconds, AttributeNames=["ApproximateReceiveCount"])
    msgs = resp.get("Messages", [])
    for m in msgs:
        process(m)
    return len(msgs)


def main() -> None:
    print("worker 開始", flush=True)
    while True:
        try:
            poll_once()
        except Exception:  # noqa: BLE001 — 例如暫時連不上 SQS
            traceback.print_exc()
            time.sleep(5)


if __name__ == "__main__":
    main()

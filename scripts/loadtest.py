# /// script
# requires-python = ">=3.9"
# ///
"""壓測腳本：一次送出很多支轉檔工作，記下每支花多久。

只用 Python 標準函式庫，EC2 上的 python3 可以直接跑，筆電上用 `uv run`。
API 介面見 README 第二節「API」。

建議在控制機（Session Manager 進去）或 CloudShell 上跑，不要在筆電上跑：
影片上傳要很久，而且家裡網路上傳慢。

用法（實驗 1(a)：固定工作量，worker 固定 N 台）：

    python3 loadtest.py --api http://<ALB 網址> --video bbb_1080p_1min.mp4 \
        --jobs 20 --target-mb 20 --label workers=3 --out runs/w3

    每換一次 worker 台數跑一次，--label 改成對應的台數，
    runs/summary.csv 會一列一次，直接拿去畫加速比。

實驗 1(b)：工作持續進來、開 Auto Scaling：

    python3 loadtest.py --api ... --video a.mp4 --jobs 30 --interval 20 \
        --label autoscale --out runs/autoscale

實驗 3(a)：平均分配（對照組）：

    python3 loadtest.py --api ... --video a.mp4 --jobs 3 --target-mb 20 --method uniform \
        --label uniform --out runs/uniform

指定視訊位元率（不指定大小）：

    python3 loadtest.py --api ... --video a.mp4 --jobs 1 --video-kbps 2500 --out runs/kbps

實驗 3(d)：燒字幕：

    python3 loadtest.py --api ... --task subtitle --video a.mp4 --subtitle a.ass \
        --font a.ttf --jobs 10 --target-mb 30 --label sub-w3 --out runs/sub-w3

輸出（都是 UTF-8 with BOM，Excel 直接開不會亂碼）：
    <out>/jobs.csv       每支工作一列：開始、完成、花多久、大小誤差
    <out>/timeline.csv   每次輪詢一列：各狀態的工作數、已完成段數（畫進度曲線）
    <summary>            每次執行一列（預設 <out> 的上一層的 summary.csv）

中途按 Ctrl+C 會停止輪詢，已經拿到的資料照樣寫檔。已經送出的工作不會被取消。
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STATUSES = ["created", "queued", "splitting", "encoding", "merging", "done", "failed"]
FINISHED = {"done", "failed"}


# ---------- HTTP ----------

def request_json(method: str, url: str, body: dict | None = None, timeout: float = 30) -> dict:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"{method} {url} → HTTP {e.code}: {detail}") from None
    return json.loads(raw.decode("utf-8")) if raw else {}


def put_file(url: str, path: Path, timeout: float = 3600) -> None:
    size = path.stat().st_size
    with path.open("rb") as f:
        req = urllib.request.Request(url, data=f, method="PUT")
        # urllib 預設會加 form 的 Content-Type，明確改掉。預先簽名網址不能簽 ContentType（見 README）。
        req.add_header("Content-Type", "application/octet-stream")
        req.add_header("Content-Length", str(size))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"上傳 {path.name} → HTTP {e.code}: {detail}") from None


# ---------- 工作 ----------

class Job:
    def __init__(self, index: int, video: Path):
        self.index = index
        self.video = video
        self.job_id: str | None = None
        self.upload_s: float | None = None
        self.start_ts: float | None = None   # 本機送出 start 的時間
        self.seen_ts: dict[str, float] = {}  # 本機第一次看到各狀態的時間
        self.last: dict = {}
        self.error: str | None = None

    @property
    def status(self) -> str:
        if self.error:
            return "failed"
        return self.last.get("status") or "created"

    @property
    def done_ts(self) -> float | None:
        return self.seen_ts.get("done") or self.seen_ts.get("failed")


def create_and_upload(api: str, job: Job, args) -> None:
    files = [{"name": job.video.name, "role": "video"}]
    local = {job.video.name: job.video}
    if args.subtitle:
        files.append({"name": args.subtitle.name, "role": "subtitle"})
        local[args.subtitle.name] = args.subtitle
    for font in args.font:
        files.append({"name": font.name, "role": "font"})
        local[font.name] = font

    body = {"task": args.task, "method": args.method, "files": files}
    if args.target_mb is not None:
        body["target_mb"] = args.target_mb
    if args.video_kbps is not None:
        body["video_kbps"] = args.video_kbps
    if args.segment_seconds is not None:
        body["segment_seconds"] = args.segment_seconds
    if args.alpha is not None:
        body["alpha"] = args.alpha
    resp = request_json("POST", f"{api}/api/jobs", body)
    job.job_id = resp["job_id"]
    t0 = time.time()
    for up in resp.get("uploads", []):
        if up["name"] not in local:
            raise RuntimeError(f"API 要求上傳不認得的檔案：{up['name']}")
        put_file(up["url"], local[up["name"]])
    job.upload_s = time.time() - t0


def start(api: str, job: Job) -> None:
    job.start_ts = time.time()
    request_json("POST", f"{api}/api/jobs/{job.job_id}/start")


def poll(api: str, job: Job) -> None:
    resp = request_json("GET", f"{api}/api/jobs/{job.job_id}")
    now = time.time()
    job.last = resp
    st = resp.get("status")
    if st and st not in job.seen_ts:
        job.seen_ts[st] = now


# ---------- 輸出 ----------

def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def append_csv(path: Path, header: list[str], row: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerow(row)


def r(x: float | None, nd: int = 2):
    return "" if x is None else round(x, nd)


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def job_rows(jobs: list[Job], t0: float, target_mb: float | None) -> list[list]:
    rows = []
    for j in jobs:
        L = j.last
        server_s = None
        if L.get("started_at") and L.get("finished_at"):
            server_s = L["finished_at"] - L["started_at"]
        wall_s = (j.done_ts - j.start_ts) if (j.done_ts and j.start_ts) else None
        out_mb = L["output_bytes"] / 1e6 if L.get("output_bytes") else None
        err_pct = (out_mb - target_mb) / target_mb * 100 if (out_mb and target_mb) else None
        rows.append([
            j.index, j.job_id or "", j.video.name, j.status,
            r(j.upload_s), r(j.start_ts - t0 if j.start_ts else None),
            r(j.done_ts - t0 if j.done_ts else None), r(wall_s), r(server_s),
            L.get("segments_total", ""), L.get("segments_done", ""),
            r(out_mb, 3), r(err_pct), j.error or L.get("error") or "",
        ])
    return rows


JOB_HEADER = [
    "index", "job_id", "video", "status",
    "upload_s", "start_at_s", "done_at_s", "wall_s", "server_s",
    "segments_total", "segments_done", "output_mb", "size_error_pct", "error",
]
SUMMARY_HEADER = [
    "label", "task", "method", "alpha", "segment_seconds", "jobs", "done", "failed", "interval_s", "target_mb",
    "makespan_s", "mean_s", "median_s", "p95_s", "max_s", "jobs_per_min",
    "mean_size_error_pct", "started_at_unix", "video_kbps",
]


# ---------- 主程式 ----------

def main() -> int:
    ap = argparse.ArgumentParser(description="雲端轉檔壓測腳本（API 見 README 第二節）")
    ap.add_argument("--api", required=True, help="控制機的網址，例如 http://xxx.elb.amazonaws.com")
    ap.add_argument("--video", type=Path, action="append", required=True,
                    help="要上傳的影片；可以給多次，工作會輪流用")
    ap.add_argument("--task", choices=["transcode", "subtitle", "audio"], default="transcode")
    ap.add_argument("--target-mb", type=float, default=None, help="指定大小（MB）；audio 可以不給")
    ap.add_argument("--video-kbps", type=float, default=None,
                    help="改成指定視訊平均位元率（kbps），和 --target-mb 二選一")
    ap.add_argument("--method", choices=["complexity", "uniform"], default="complexity",
                    help="位元分配方法（實驗 3(a) 用，預設 complexity）")
    ap.add_argument("--alpha", type=float, help="依複雜度分配的指數（實驗 3(a)，預設用伺服器的 0.75）")
    ap.add_argument("--segment-seconds", type=float, help="段長秒數（實驗 3(b)，預設用伺服器的 10）")
    ap.add_argument("--subtitle", type=Path, help="task=subtitle 時的 .ass")
    ap.add_argument("--font", type=Path, action="append", default=[], help="字型檔，可以給多次")
    ap.add_argument("--jobs", type=int, default=10, help="總共送幾支工作（預設 10）")
    ap.add_argument("--interval", type=float, default=0,
                    help="每支工作間隔幾秒開始；0 = 全部同時開始（預設 0）")
    ap.add_argument("--upload-workers", type=int, default=4, help="同時上傳幾支（預設 4）")
    ap.add_argument("--poll", type=float, default=5, help="每幾秒查一次狀態（預設 5）")
    ap.add_argument("--timeout", type=float, default=3600, help="最多等幾秒（預設 3600）")
    ap.add_argument("--label", default="", help="這次執行的標籤，例如 workers=3")
    ap.add_argument("--out", type=Path, default=Path("runs/latest"), help="輸出資料夾")
    ap.add_argument("--summary", type=Path, help="彙總檔，預設是 <out>/../summary.csv")
    args = ap.parse_args()

    api = args.api.rstrip("/")
    for p in [*args.video, *([args.subtitle] if args.subtitle else []), *args.font]:
        if not p.is_file():
            ap.error(f"找不到檔案：{p}")
    if args.task == "subtitle" and not args.subtitle:
        ap.error("--task subtitle 要給 --subtitle")
    if args.task != "audio" and (args.target_mb is None) == (args.video_kbps is None):
        ap.error("轉影片要給 --target-mb 或 --video-kbps（二選一）")
    summary_path = args.summary or (args.out.parent / "summary.csv")

    jobs = [Job(i, args.video[i % len(args.video)]) for i in range(args.jobs)]

    # 1. 建立工作並上傳（不計入轉檔時間）
    print(f"[1/3] 建立 {len(jobs)} 支工作並上傳……", flush=True)
    t_up = time.time()
    with ThreadPoolExecutor(max_workers=max(1, args.upload_workers)) as pool:
        futures = {pool.submit(create_and_upload, api, j, args): j for j in jobs}
        for n, fut in enumerate(futures, 1):
            j = futures[fut]
            try:
                fut.result()
                print(f"  {n}/{len(jobs)} {j.job_id} 上傳 {j.upload_s:.1f} 秒", flush=True)
            except Exception as e:  # noqa: BLE001
                j.error = str(e)
                print(f"  {n}/{len(jobs)} 失敗：{e}", file=sys.stderr, flush=True)
    ready = [j for j in jobs if j.job_id and not j.error]
    print(f"  上傳完成，共 {time.time() - t_up:.1f} 秒，{len(ready)} 支可以開始", flush=True)
    if not ready:
        print("沒有工作可以開始，結束。", file=sys.stderr)
        return 1

    # 2. 開始（在背景依間隔送出）；3. 輪詢到全部完成
    print(f"[2/3] 開始轉檔（間隔 {args.interval} 秒）", flush=True)
    t0 = time.time()

    def starter() -> None:
        for i, j in enumerate(ready):
            wait = t0 + i * args.interval - time.time()
            if wait > 0:
                time.sleep(wait)
            try:
                start(api, j)
            except Exception as e:  # noqa: BLE001
                j.error = str(e)
                j.seen_ts.setdefault("failed", time.time())
                print(f"  {j.job_id} 開始失敗：{e}", file=sys.stderr, flush=True)

    th = threading.Thread(target=starter, daemon=True)
    th.start()

    print("[3/3] 等待完成（Ctrl+C 可以提早停止並寫檔）", flush=True)
    timeline: list[list] = []
    interrupted = False
    try:
        while True:
            active = [j for j in ready if j.start_ts and not j.done_ts and not j.error]
            for j in active:
                try:
                    poll(api, j)
                except Exception as e:  # noqa: BLE001 — 暫時連不上（例如控制機在換）就下一輪再查
                    print(f"  查詢 {j.job_id} 失敗：{e}", file=sys.stderr, flush=True)
            now = time.time() - t0
            counts = {s: 0 for s in STATUSES}
            for j in ready:
                st = j.status if j.start_ts else "created"
                counts[st if st in counts else "created"] += 1
            seg_done = sum(int(j.last.get("segments_done") or 0) for j in ready)
            timeline.append([round(now, 1), *(counts[s] for s in STATUSES), seg_done])
            print(f"  {now:7.0f}s  " + "  ".join(f"{s}={counts[s]}" for s in STATUSES if counts[s])
                  + f"  segments_done={seg_done}", flush=True)
            all_started = not th.is_alive()
            if all_started and all(j.done_ts or j.error for j in ready):
                break
            if now > args.timeout:
                print("超過 --timeout，停止等待。", file=sys.stderr)
                break
            time.sleep(args.poll)
    except KeyboardInterrupt:
        interrupted = True
        print("\n收到 Ctrl+C，寫出目前的資料。", file=sys.stderr)

    # 輸出
    write_csv(args.out / "jobs.csv", JOB_HEADER, job_rows(jobs, t0, args.target_mb))
    write_csv(args.out / "timeline.csv",
              ["t_s", *STATUSES, "segments_done"], timeline)

    done = [j for j in ready if j.status == "done" and j.done_ts and j.start_ts]
    failed = [j for j in jobs if j.status == "failed" or j.error]
    walls = [j.done_ts - j.start_ts for j in done]
    makespan = max(j.done_ts for j in done) - t0 if done else None
    errs = []
    for j in done:
        ob = j.last.get("output_bytes")
        if ob and args.target_mb:
            errs.append((ob / 1e6 - args.target_mb) / args.target_mb * 100)
    row = [
        args.label, args.task, args.method, "" if args.alpha is None else args.alpha,
        "" if args.segment_seconds is None else args.segment_seconds, len(jobs), len(done), len(failed), args.interval, args.target_mb or "",
        r(makespan), r(statistics.mean(walls) if walls else None),
        r(statistics.median(walls) if walls else None), r(percentile(walls, 0.95)),
        r(max(walls) if walls else None),
        r(len(done) / makespan * 60 if makespan else None),
        r(statistics.mean(errs) if errs else None), round(t0, 1), args.video_kbps or "",
    ]
    append_csv(summary_path, SUMMARY_HEADER, row)

    print()
    print(f"完成 {len(done)} 支、失敗 {len(failed)} 支")
    if makespan:
        print(f"總時間（第一支開始到最後一支完成）：{makespan:.1f} 秒")
        print(f"每支平均 {statistics.mean(walls):.1f} 秒、中位數 {statistics.median(walls):.1f} 秒、"
              f"p95 {percentile(walls, 0.95):.1f} 秒")
    if errs:
        print(f"大小誤差平均 {statistics.mean(errs):+.2f}%")
    print(f"寫出：{args.out / 'jobs.csv'}、{args.out / 'timeline.csv'}、{summary_path}")
    print("時間是腳本每次輪詢看到的時間，誤差最多一個 --poll 間隔；server_s 欄是控制機自己記的時間。")
    return 130 if interrupted else 0


if __name__ == "__main__":
    sys.exit(main())

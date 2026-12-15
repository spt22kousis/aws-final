# /// script
# requires-python = ">=3.9"
# ///
"""量畫質（實驗 3(a)、3(b)）：成品和原片比 VMAF，輸出平均和最差 5%（第 5 百分位）。

只用標準函式庫，EC2 上直接 python3 跑。ffmpeg 要有 libvmaf：
    ffmpeg -hide_banner -filters | grep vmaf
沒有的話用 BtbN 的 Linux 靜態版（GitHub BtbN/FFmpeg-Builds，linux64-gpl），用 --ffmpeg 指定路徑。

用法：
    python3 scripts/vmaf.py out.mp4 in.mp4 --target-mb 20 --label complexity-a1.0 --csv runs/vmaf.csv

燒字幕的成品不要拿來比（字幕會被當成失真）。
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def percentile(values: list[float], p: float) -> float:
    s = sorted(values)
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def vmaf_scores(ffmpeg: str, dist: Path, ref: Path, threads: int) -> list[float]:
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "vmaf.json"
        # 濾鏡參數裡的路徑要跳脫；放在暫存資料夾、用相對路徑最簡單
        graph = (f"[0:v]setpts=PTS-STARTPTS[d];[1:v]setpts=PTS-STARTPTS[r];"
                 f"[d][r]libvmaf=log_fmt=json:log_path=vmaf.json:n_threads={threads}")
        proc = subprocess.run([ffmpeg, "-hide_banner", "-nostdin", "-i", str(dist.resolve()),
                               "-i", str(ref.resolve()), "-lavfi", graph, "-f", "null", "-"],
                              cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0 or not log.exists():
            tail = "\n".join(proc.stderr.strip().splitlines()[-6:])
            sys.exit(f"VMAF 失敗（ffmpeg 有 libvmaf 嗎？）：\n{tail}")
        data = json.loads(log.read_text(encoding="utf-8"))
    return [f["metrics"]["vmaf"] for f in data["frames"]]


def main() -> int:
    ap = argparse.ArgumentParser(description="成品和原片比 VMAF")
    ap.add_argument("output", type=Path, help="轉好的成品")
    ap.add_argument("reference", type=Path, help="原片")
    ap.add_argument("--target-mb", type=float, help="指定大小，用來算大小誤差")
    ap.add_argument("--label", default="", help="這筆的標籤，例如 uniform、complexity-a0.75")
    ap.add_argument("--csv", type=Path, help="把結果加一列到這個 CSV")
    ap.add_argument("--ffmpeg", default=os.environ.get("FFMPEG", "ffmpeg"))
    ap.add_argument("--threads", type=int, default=os.cpu_count() or 2)
    args = ap.parse_args()

    scores = vmaf_scores(args.ffmpeg, args.output, args.reference, args.threads)
    size_mb = args.output.stat().st_size / 1e6
    row = {
        "label": args.label, "output": args.output.name, "reference": args.reference.name,
        "frames": len(scores), "vmaf_mean": round(sum(scores) / len(scores), 3),
        "vmaf_p5": round(percentile(scores, 0.05), 3), "vmaf_min": round(min(scores), 3),
        "size_mb": round(size_mb, 3), "target_mb": args.target_mb or "",
        "size_error_pct": round((size_mb - args.target_mb) / args.target_mb * 100, 2) if args.target_mb else "",
    }
    print(json.dumps(row, ensure_ascii=False))
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        new = not args.csv.exists() or args.csv.stat().st_size == 0
        with args.csv.open("a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(row))
            if new:
                w.writeheader()
            w.writerow(row)
    return 0


if __name__ == "__main__":
    sys.exit(main())

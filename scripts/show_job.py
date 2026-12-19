"""印出一個工作在 DynamoDB 裡的狀態：段落起點、每段位元率、量出來的複雜度、花了多久。
在控制機或 worker 上跑（sudo -i 之後環境變數就有了）：

    /opt/app/.venv/bin/python /opt/app/scripts/show_job.py <job_id>

加 --check：從 S3 抓每段轉好的檔案和成品（暫存，看完就刪），比較每段「分配的」和「實際的」視訊位元率，
再看成品長度和原片對不對得上。大小誤差太大時用這個找是哪一段出問題。轉好的段落 1 天後會被自動刪掉，要當天查。

    /opt/app/.venv/bin/python /opt/app/scripts/show_job.py <job_id> --check
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import common as c  # noqa: E402


def video_stats(path: Path) -> tuple[float, int, int]:
    """(視訊長度秒數, 影格數, 視訊位元組數)，只算視訊、不含音訊和封裝。"""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "packet=pts_time,duration_time,size", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    times, size, n = [], 0, 0
    for line in out.splitlines():
        parts = line.strip().split(",")
        try:
            pts, dur, sz = float(parts[0]), float(parts[1]), int(parts[2])
        except (ValueError, IndexError):
            continue
        times.append((pts, pts + dur))
        size += sz
        n += 1
    length = max(e for _, e in times) - min(s for s, _ in times) if times else 0.0
    return length, n, size


def check(j: dict) -> None:
    job_id, n = j["job_id"], int(j.get("segments_total") or 0)
    durs = [float(x) for x in j.get("seg_durations") or []]
    rates = j.get("bitrates") or {}
    print(f"\n逐段檢查（第一段開頭丟掉 {j.get('seg0_skip_frames') or 0} 格）")
    print(f"{'段':>4} {'分配長度':>8} {'實際長度':>8} {'影格':>6} {'分配kbps':>9} {'實際kbps':>9} {'差':>8}")
    want = got = 0.0
    with tempfile.TemporaryDirectory() as d:
        for i in range(n):
            p = Path(d) / f"{c.idx(i)}.mp4"
            try:
                c.s3().download_file(c.in_bucket(), c.enc_key(job_id, i), str(p))
            except Exception as e:  # noqa: BLE001
                print(f"{c.idx(i):>4} 抓不到轉好的檔案（超過 1 天會被刪掉）：{e}")
                continue
            length, frames, size = video_stats(p)
            k = float(rates.get(c.idx(i)) or 0)
            plan = k * 1000 * durs[i] / 8
            want += plan
            got += size
            diff = f"{(size / plan - 1) * 100:+7.1f}%" if plan else "      -"
            print(f"{c.idx(i):>4} {durs[i]:>8.3f} {length:>8.3f} {frames:>6} {k:>9.0f} "
                  f"{size * 8 / durs[i] / 1000:>9.0f} {diff}")
            p.unlink()
        if want:
            print(f"視訊合計：分配 {want / 1e6:.3f} MB，實際 {got / 1e6:.3f} MB（{(got / want - 1) * 100:+.1f}%）")
        print(f"音訊：{int(j.get('audio_bytes') or 0) / 1e6:.3f} MB")
        if j.get("output_key"):
            out = Path(d) / "out.mp4"
            c.s3().download_file(c.out_bucket(), j["output_key"], str(out))
            length, frames, size = video_stats(out)
            print(f"成品：{out.stat().st_size / 1e6:.3f} MB，其中視訊 {size / 1e6:.3f} MB；"
                  f"視訊長度 {length:.2f} 秒、{frames} 格；原片長度 {float(j.get('duration') or 0):.2f} 秒")
    print("看法：某幾段的「差」特別負 → x264 在那幾段用不完分到的位元；"
          "每段都差不多負 → 整體的問題；實際長度比分配長度短 → 段落長度算錯；成品長度和原片差很多 → 切段或合併有問題。")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if len(args) != 1:
        print(__doc__)
        return 2
    item = c.get_job(args[0])
    if not item:
        print("找不到這個工作")
        return 1
    j = c.plain(item)
    starts = j.get("seg_starts") or []
    rates = j.get("bitrates") or {}
    probe = j.get("probe_bytes") or {}
    print(f"狀態：{j.get('status')}　任務：{j.get('task')}　方法：{j.get('method')}　目標：{j.get('target_mb')} MB")
    if j.get("output_bytes") and j.get("target_mb"):
        err = (j["output_bytes"] / 1e6 - j["target_mb"]) / j["target_mb"] * 100
        print(f"成品：{j['output_bytes'] / 1e6:.3f} MB（和目標差 {err:+.2f}%）")
    for k in ("split_seconds", "merge_seconds", "resent", "error"):
        if j.get(k):
            print(f"{k}：{j[k]}")
    if starts:
        print(f"\n{'段':>4} {'起點(秒)':>10} {'長度(秒)':>9} {'複雜度(bytes)':>14} {'位元率(kbps)':>12}")
        for i, s in enumerate(starts):
            k = c.idx(i)
            d = (j.get("seg_durations") or [None] * len(starts))[i]
            print(f"{k:>4} {s:>10.3f} {d:>9.3f} {probe.get(k, ''):>14} {rates.get(k, ''):>12}")
    if "--check" in sys.argv:
        check(j)
    if "-v" in sys.argv:
        print(json.dumps(j, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

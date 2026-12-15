"""印出一個工作在 DynamoDB 裡的狀態：段落起點、每段位元率、量出來的複雜度、花了多久。
在控制機或 worker 上跑（sudo -i 之後環境變數就有了）：

    /opt/app/.venv/bin/python /opt/app/scripts/show_job.py <job_id>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import common as c  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    item = c.get_job(sys.argv[1])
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
    if "-v" in sys.argv:
        print(json.dumps(j, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

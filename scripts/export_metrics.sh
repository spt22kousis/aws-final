#!/bin/bash
# 匯出實驗 1 要畫的 CloudWatch 數據：佇列長度、轉檔中的段落、worker 台數。
# 在控制機上用 root 跑（Session Manager 進去後先 sudo -i）：
#
#   bash /opt/app/scripts/export_metrics.sh 90 ~/runs/autoscale
#
# 第一個參數：往回抓幾分鐘（預設 60）；第二個參數：輸出資料夾（預設 ~/runs/metrics）。
# 輸出 metrics.csv：每分鐘一列，時間是台灣時間（UTC+8）。
set -euo pipefail

MINUTES="${1:-60}"
OUT="${2:-$HOME/runs/metrics}"
mkdir -p "$OUT"

set -a
# shellcheck disable=SC1091
source /etc/transcode.env
set +a

QUEUE=$(basename "$SEG_QUEUE_URL")
ASG=$(aws autoscaling describe-auto-scaling-groups \
  --query "AutoScalingGroups[?contains(AutoScalingGroupName, 'WorkerGroup')].AutoScalingGroupName | [0]" \
  --output text)
START=$(date -u -d "-${MINUTES} min" +%Y-%m-%dT%H:%M:00Z)
END=$(date -u +%Y-%m-%dT%H:%M:00Z)

fetch() {  # namespace metric dim_name dim_value stat → 「時間<TAB>數值」每分鐘一列
  aws cloudwatch get-metric-statistics --namespace "$1" --metric-name "$2" \
    --dimensions "Name=$3,Value=$4" --start-time "$START" --end-time "$END" \
    --period 60 --statistics "$5" \
    --query "sort_by(Datapoints, &Timestamp)[].[Timestamp, $5]" --output text
}

fetch AWS/SQS ApproximateNumberOfMessagesVisible QueueName "$QUEUE" Maximum > "$OUT/queue.tsv"
fetch AWS/SQS ApproximateNumberOfMessagesNotVisible QueueName "$QUEUE" Maximum > "$OUT/inflight.tsv"
fetch AWS/AutoScaling GroupInServiceInstances AutoScalingGroupName "$ASG" Maximum > "$OUT/workers.tsv"

# 依時間合併成一張表，沒有數據的分鐘留空
python3 - "$OUT" <<'PY'
import csv, sys
from datetime import datetime, timedelta
from pathlib import Path

out = Path(sys.argv[1])
cols = ["queue", "inflight", "workers"]
data: dict[str, dict[str, str]] = {}
for c in cols:
    for line in (out / f"{c}.tsv").read_text(encoding="utf-8").splitlines():
        if line.strip():
            ts, val = line.split("\t")
            data.setdefault(ts, {})[c] = str(int(float(val)))
with (out / "metrics.csv").open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["time_taiwan", *cols])
    for ts in sorted(data):
        t = datetime.fromisoformat(ts.replace("Z", "+00:00")) + timedelta(hours=8)
        w.writerow([t.strftime("%Y-%m-%d %H:%M"), *(data[ts].get(c, "") for c in cols)])
print(f"寫出 {out / 'metrics.csv'}，共 {len(data)} 分鐘")
PY

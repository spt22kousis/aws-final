#!/usr/bin/env bash
# 量單機轉檔、切段、每段轉檔、合併各要多久。步驟見 docs/EC2實測步驟.md
# 用法：bash bench.sh 輸入檔 [preset] [位元率]
set -euo pipefail
IN=$(realpath "$1"); PRESET=${2:-medium}; BR=${3:-3000k}
W="work_$(basename "$IN" .mp4)_$PRESET"; rm -rf "$W"; mkdir "$W"; cd "$W"
ff() { ffmpeg -hide_banner -loglevel error -y "$@"; }
# 兩階段都要加 -fps_mode passthrough，不然第 2 階段輸出 mp4 時會補影格，影格數對不上，x264 會出錯
FM=(-fps_mode passthrough)
ms() { date +%s%N | cut -b1-13; }

# 1. 單機整支兩階段（對照組）
s=$(ms)
ff -i "$IN" -an -c:v libx264 -preset "$PRESET" -b:v "$BR" "${FM[@]}" -pass 1 -passlogfile whole -f null /dev/null
ff -i "$IN" -an -c:v libx264 -preset "$PRESET" -b:v "$BR" "${FM[@]}" -pass 2 -passlogfile whole whole.mp4
WHOLE=$(( $(ms) - s ))

# 2. 抽音訊、切段
s=$(ms)
ff -i "$IN" -vn -c:a aac -b:a 128k audio.m4a
ff -i "$IN" -an -c:v copy -f segment -segment_time 10 -reset_timestamps 1 seg_%03d.mp4
SPLIT=$(( $(ms) - s ))

# 3. 每段依序轉（模擬一台 worker）
: > seg_times.txt
for f in seg_*.mp4; do
  n=${f#seg_}; n=${n%.mp4}
  s=$(ms)
  ff -i "$f" -c:v libx264 -preset "$PRESET" -b:v "$BR" "${FM[@]}" -pass 1 -passlogfile "p$n" -f null /dev/null
  ff -i "$f" -c:v libx264 -preset "$PRESET" -b:v "$BR" "${FM[@]}" -pass 2 -passlogfile "p$n" "out_$n.mp4"
  echo "$n $(( $(ms) - s ))" >> seg_times.txt
done

# 4. 合併
s=$(ms)
for f in out_*.mp4; do echo "file '$f'"; done > list.txt
ff -f concat -safe 0 -i list.txt -i audio.m4a -map 0:v -map 1:a -c copy final.mp4
MERGE=$(( $(ms) - s ))

awk -v w=$WHOLE -v sp=$SPLIT -v m=$MERGE '
  {sum+=$2; if($2>max)max=$2; n++}
  END{printf "整支兩階段 %.1f 秒\n切段 %.1f 秒｜段數 %d｜每段平均 %.1f 秒｜最慢一段 %.1f 秒｜段落加總 %.1f 秒\n合併 %.1f 秒\n",
      w/1000, sp/1000, n, sum/n/1000, max/1000, sum/1000, m/1000}' seg_times.txt
ls -l whole.mp4 final.mp4

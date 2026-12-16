#!/usr/bin/env bash
# 下載測試影片（Blender 開放電影，CC 授權），放在 ~/videos/。
#
#   bash get_videos.sh         下載 Big Buck Bunny，剪出 clip1080.mp4（1 分鐘 1080p）。約 5 分鐘
#   bash get_videos.sh exp3    再下載 Sintel、Tears of Steel，量每一分鐘的複雜度，
#                              剪出 static.mp4、action.mp4、mixed.mp4（實驗 3 用）。約 30 到 40 分鐘
#
# 下載過的不會重抓，中斷了再跑一次就好。
# exp3 會另外寫出：
#   scan.csv   每部片每一分鐘用 ultrafast、crf 23 轉出來多大（越大越複雜）
#   clips.csv  挑了哪三段：最小的當 static、最大的當 action、中間的當 mixed
set -euo pipefail

DIR="${VIDEOS:-$HOME/videos}"
WINDOW="${WINDOW:-60}"   # 每段幾秒
SKIP="${SKIP:-30}"       # 跳過片頭幾秒
TAIL="${TAIL:-0.75}"     # 只量到片長的幾成（後面是片尾名單，畫面太簡單）
mkdir -p "$DIR"
cd "$DIR"

ff() { ffmpeg -hide_banner -loglevel error -nostdin -y "$@"; }

get() {  # 網址 存成的檔名：下載 zip、解壓縮、刪掉 zip
  local url=$1 file=$2
  [ -s "$file" ] && { echo "已經有 $file"; return; }
  echo "下載 $file ..."
  wget -q --show-progress -c -O "$file.zip" "$url"
  echo "解壓縮 $file ..."
  python3 - "$file.zip" "$file.part" <<'EOF'
import shutil, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    name = next(n for n in z.namelist() if n.endswith((".mov", ".mkv", ".mp4")))
    with z.open(name) as src, open(sys.argv[2], "wb") as dst:
        shutil.copyfileobj(src, dst)
EOF
  mv "$file.part" "$file"
  rm -f "$file.zip"
}

clip() {  # 來源 起點秒數 秒數 輸出：不重新編碼影像，音訊轉 AAC
  ff -ss "$2" -i "$1" -t "$3" -map 0:v:0 -map '0:a:0?' -sn -c:v copy -c:a aac -b:a 192k "$4"
}

BBB=${BBB_FILE:-bbb_1080p.mov}
[ -n "${BBB_FILE:-}" ] || get https://download.blender.org/peach/bigbuckbunny_movies/big_buck_bunny_1080p_h264.mov.zip "$BBB"
if [ ! -s clip1080.mp4 ]; then
  clip "$BBB" 60 60 clip1080.mp4
fi
echo "好了：$DIR/clip1080.mp4（$(du -h clip1080.mp4 | cut -f1)）"

[ "${1:-}" = exp3 ] || exit 0

FILMS=("$BBB")
if [ -z "${BBB_FILE:-}" ]; then
  get https://download.blender.org/durian/movies/Sintel.2010.1080p.mkv.zip sintel_1080p.mkv
  get https://download.blender.org/demo/movies/ToS/tears_of_steel_1080p.mov.zip tos_1080p.mov
  FILMS+=(sintel_1080p.mkv tos_1080p.mov)
fi

echo "量每一段的複雜度（每段約 15 到 30 秒，畫面會一直印）..."
echo "film,start_s,probe_bytes" > scan.csv
for f in "${FILMS[@]}"; do
  dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f")
  for s in $(python3 -c "import sys; d=float(sys.argv[1]); print(*range($SKIP, int(d*$TAIL) - $WINDOW + 1, $WINDOW))" "$dur"); do
    ff -ss "$s" -i "$f" -t "$WINDOW" -an -sn -c:v libx264 -preset ultrafast -crf 23 probe.mp4
    size=$(stat -c %s probe.mp4)
    echo "$f,$s,$size" | tee -a scan.csv
  done
done
rm -f probe.mp4

python3 - <<'EOF' > clips.csv
import csv
rows = sorted(csv.DictReader(open("scan.csv", encoding="utf-8")), key=lambda r: int(r["probe_bytes"]))
print("clip,film,start_s,probe_bytes")
for name, r in (("static", rows[0]), ("mixed", rows[len(rows) // 2]), ("action", rows[-1])):
    print(f"{name},{r['film']},{r['start_s']},{r['probe_bytes']}")
EOF

tail -n +2 clips.csv | while IFS=, read -r name film start _; do
  clip "$film" "$start" "$WINDOW" "$name.mp4"
done
echo "挑出來的三段："
cat clips.csv
ls -lh static.mp4 mixed.mp4 action.mp4

#!/usr/bin/env bash
# 下載測試影片（Blender 開放電影，CC 授權），放在 ~/videos/。
#
#   bash get_videos.sh         下載 Big Buck Bunny，剪出 clip1080.mp4（1 分鐘 1080p）。約 3 到 5 分鐘
#   bash get_videos.sh exp3    再下載 Sintel、Tears of Steel，量每一分鐘的複雜度，
#                              剪出 static.mp4、action.mp4、mixed.mp4（實驗 3 用）。約 30 到 40 分鐘
#   BBB_FILE=~/uploads/x.mp4 bash get_videos.sh
#                              不下載，改從自己的影片剪 clip1080.mp4（影片要 2 分鐘以上）
#
# download.blender.org 前面有 Cloudflare，會擋 AWS 機房的 IP（回 403），
# 所以先從大學的鏡像站抓，一個站失敗就換下一個，官網放最後。
# 下載過的不會重抓，中斷了再跑一次就好。
# exp3 會另外寫出：
#   scan.csv   每部片每一分鐘用 ultrafast、crf 23 轉出來多大（越大越複雜）
#   clips.csv  挑了哪三段：最小的當 static、最大的當 action、中間的當 mixed
set -euo pipefail

DIR="${VIDEOS:-$HOME/videos}"
WINDOW="${WINDOW:-60}"   # 每段幾秒
SKIP="${SKIP:-30}"       # 跳過片頭幾秒
TAIL="${TAIL:-0.75}"     # 只量到片長的幾成（後面是片尾名單，畫面太簡單）
MIRRORS=(
  https://mirror.clarkson.edu/blender         # 美東，離 us-east-1 最近
  https://mirrors.ocf.berkeley.edu/blender    # 美西
  https://ftp.nluug.nl/pub/graphics/blender   # 荷蘭
  https://ftp.halifax.rwth-aachen.de/blender  # 德國
  https://mirrors.dotsrc.org/blender          # 丹麥
  https://download.blender.org                # 官網，AWS 上通常是 403
)
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
if [ -n "${BBB_FILE:-}" ]; then
  BBB_FILE=$(realpath -m "$BBB_FILE")   # 下面會 cd，相對路徑要先換成完整路徑
  [ -s "$BBB_FILE" ] || { echo "找不到 $BBB_FILE" >&2; exit 1; }
fi
mkdir -p "$DIR"
cd "$DIR"

ff() { ffmpeg -hide_banner -loglevel error -nostdin -y "$@"; }

unzip_video() {  # zip 輸出：把 zip 裡的影片解出來，壞掉的 zip 會失敗
  python3 - "$1" "$2" <<'EOF'
import shutil, sys, zipfile
try:
    with zipfile.ZipFile(sys.argv[1]) as z:
        name = next(n for n in z.namelist()
                    if n.lower().endswith((".mov", ".mkv", ".mp4"))
                    and "__MACOSX" not in n and not n.rsplit("/", 1)[-1].startswith("._"))
        with z.open(name) as src, open(sys.argv[2], "wb") as dst:
            shutil.copyfileobj(src, dst)
except Exception as e:
    sys.exit(f"  解壓縮失敗：{e!r}")
EOF
}

get() {  # 路徑 存成的檔名：輪流試各個站，下載 zip、解壓縮、刪掉 zip
  local path=$1 file=$2 m
  [ -s "$file" ] && { echo "已經有 $file"; return 0; }
  for m in "${MIRRORS[@]}"; do
    echo "下載 $file（$m）..."
    # 用瀏覽器的 user agent：官網（Cloudflare）擋 wget 預設的，A 在 12/19 實測這樣可以下載；鏡像站不影響
    if ! wget -q --show-progress -c --tries=2 --timeout=30 -U "$UA" -O "$file.zip" "$m/$path"; then
      echo "  這個站抓不到，換下一個（抓到一半的會接著抓）"
      continue
    fi
    echo "解壓縮 $file ..."
    if unzip_video "$file.zip" "$file.part"; then
      mv "$file.part" "$file"
      rm -f "$file.zip"
      return 0
    fi
    echo "  zip 是壞的，刪掉，換下一個站重抓"
    rm -f "$file.zip" "$file.part"
  done
  cat >&2 <<EOF

每個站都抓不到 $file。可以改用自己的影片（1080p、2 分鐘以上）：
  1. 照 docs/AWS主控台操作.md 的任務 9，把影片傳到控制機的 ~/uploads/
  2. BBB_FILE=~/uploads/影片檔名 bash $0
上面的錯誤訊息請貼到群組。
EOF
  exit 1
}

clip() {  # 來源 起點秒數 秒數 輸出：不重新編碼影像，音訊轉雙聲道 AAC
  ff -ss "$2" -i "$1" -t "$3" -map 0:v:0 -map '0:a:0?' -sn -c:v copy -c:a aac -ac 2 -b:a 192k "$4"
}

BBB=${BBB_FILE:-bbb_1080p.mp4}
[ -n "${BBB_FILE:-}" ] || get demo/movies/BBB/bbb_sunflower_1080p_30fps_normal.mp4.zip "$BBB"
if [ ! -s clip1080.mp4 ]; then
  clip "$BBB" 60 60 clip1080.mp4
fi
echo "好了：$DIR/clip1080.mp4（$(du -h clip1080.mp4 | cut -f1)）"

[ "${1:-}" = exp3 ] || exit 0

FILMS=("$BBB")
if [ -z "${BBB_FILE:-}" ]; then
  get demo/movies/Sintel.2010.1080p.mkv.zip sintel_1080p.mkv
  get demo/movies/ToS/tears_of_steel_1080p.mov.zip tos_1080p.mov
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
  clip "$film" "$start" "$WINDOW" "$name.mp4" < /dev/null   # 不讓 ffmpeg 讀走迴圈的輸入
done
echo "挑出來的三段："
cat clips.csv
ls -lh static.mp4 mixed.mp4 action.mp4

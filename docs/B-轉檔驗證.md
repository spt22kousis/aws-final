# B 的手冊：轉檔驗證

> 你負責：在 EC2 上量單機時間、決定 preset 和段長；在雲端上檢查轉出來的東西對不對（段落交界、字幕、大小誤差、音畫同步）；實驗 3 和 VMAF；調 alpha 和 overhead；簡報講演算法；最後把影片接起來。
>
> 對 AWS 主控台不熟的話，看[詳細版](B-轉檔驗證-詳細.md)：每一步都寫了點哪裡、會看到什麼，實驗的指令也都寫好了。
>
> **用你自己的 Learner Lab 帳號**：實驗 3 要把 worker 固定台數，和 A、C 的實驗放在同一套環境會互相干擾，各用各的帳號才能同時跑。錯誤直接貼群組給負責和 AI 對話的人。A 說「環境通了」之後，照 [AWS 主控台操作](AWS主控台操作.md)的任務 1–4 在自己的帳號建 `tc-storage` 和 `tc-compute`，每天收工照任務 11 刪 `tc-compute`。
>
> 程式是 AI 寫的。你不用寫程式，但要看得懂它在做什麼，簡報和報告要講得出來。第 1 節是整理。

## 目錄

1. [程式在做什麼](#1-程式在做什麼)
2. [12/16–12/17：量單機時間](#2-12161217量單機時間)
3. [在雲端上要檢查什麼](#3-在雲端上要檢查什麼)
4. [可以調的參數](#4-可以調的參數)
5. [實驗 3](#5-實驗-3)
6. [VMAF](#6-vmaf)
7. [最後把影片接起來](#7-最後把影片接起來)
8. [看到奇怪結果時](#8-看到奇怪結果時)
9. [報告和簡報](#9-報告和簡報)

## 1. 程式在做什麼

| 檔案 | 在哪台跑 | 做什麼 |
| --- | --- | --- |
| [app/api.py](../app/api.py) | 控制機 | 網頁和 API：建立工作、給預先簽名的上傳網址、開始、查進度、檢查字型 |
| [app/control.py](../app/control.py) | 控制機 | 每 5 秒掃一次 DynamoDB，把每個工作往下推一步：切段 → 送量複雜度的訊息 → 全部量完就分配位元 → 送正式轉檔的訊息 → 全部轉完就合併 |
| [app/worker.py](../app/worker.py) | worker | 從 SQS 拿一段：量複雜度（記下大小）、正式轉檔（兩階段）、或只轉音訊。轉檔時每分鐘延長訊息的隱藏時間，成功才刪訊息 |
| [app/encode.py](../app/encode.py) | 兩邊都用 | 所有 ffmpeg 指令和位元分配的算式 |
| [app/common.py](../app/common.py) | 兩邊都用 | 環境變數、AWS 連線、S3 路徑規則 |

**一支影片的流程**（對應 README 第二、三節）：

1. **切段**（控制機，`encode.split`）：音訊抽出來轉一次 AAC；影片依關鍵影格切成約 10 秒一段，不重新編碼。`segs.csv` 記下每段在原片的起點。
2. **量複雜度**（worker，`encode.probe_size`）：每段用 `ultrafast`、`crf 23` 轉一次，記下大小。燒字幕的工作這一步不燒字幕（太慢）。
3. **分配位元**（控制機，`encode.allocate_bits`）：可用位元 = 目標大小 × 8 × (1 − overhead) − 音訊位元；使用者改指定視訊位元率時，可用位元 = 位元率 × 片長。每段分到的位元和「量出來的大小的 alpha 次方」成正比，再除以段長得到位元率。每段最少 50 kbps，被拉到下限的段先扣掉，剩下的再依比例分給其他段，總數才不會超過。
4. **正式轉檔**（worker，`encode.encode_segment`）：每段用分到的位元率做兩階段編碼。每段的 profile、level、pix_fmt 都一樣，合併時才能直接複製。燒字幕的話，先 `setpts=PTS+起點/TB` 把時間加回原片的時間、燒字幕、再 `setpts=PTS-STARTPTS` 改回從 0 開始。
5. **合併**（控制機，`encode.merge`）：concat 直接複製，放回音訊，上傳成品。

**從 fftoolbox 拿的**：字幕不是 UTF-8 時轉成 UTF-8（`subtitle_for_ffmpeg`）、`subtitles` 濾鏡的路徑跳脫（`subtitles_filter`）、字型檢查（`check_fonts`）。沒拿 `build_command`，因為它是 CRF 品質模式，壓不到指定大小。

**本機測試**（[tests/](../tests/)）有測：複雜的段分到比較多位元、合併後長度對、大小在目標附近、字幕在原片 2.5–3.5 秒的位置燒對（切成 2 秒一段時，沒加回起點的話字幕會不見）、同一段被送兩次結果一樣、控制機切到一半掛掉新控制機能接手。

## 2. 12/16–12/17：量單機時間

照 [docs/EC2實測步驟.md](EC2實測步驟.md) 開一台 c5.large，跑 [scripts/bench.sh](../scripts/bench.sh)。要得到：

| 要知道的 | 給誰用 |
| --- | --- |
| 單機整支兩階段轉 1 分鐘 1080p 要多久（medium、veryfast 各一次） | 決定 preset；實驗 3(a) 的單機基準 |
| 一段 10 秒轉多久 | 估實驗 1 的時間，給 C 決定工作量 |
| 切段、合併各多久 | 報告講 Amdahl 定律時用 |

量完在群組講：用哪個 preset、單台轉 10 支 1 分鐘要多久。preset 是建 `tc-compute` 時的參數（`Preset`），A 建 stack 時填。

## 3. 在雲端上要檢查什麼

在自己的帳號建好環境之後，用網頁或壓測腳本轉幾支，**下載成品回筆電**檢查。

**① 段落交界有沒有跳格或花屏**：交界在每段的起點。在控制機上用 [scripts/show_job.py](../scripts/show_job.py) 查：

```bash
sudo -i
/opt/app/.venv/bin/python /opt/app/scripts/show_job.py <job_id>
```

會印出每段的起點、長度、量出來的複雜度、分到的位元率，以及成品大小和誤差。

在筆電上，交界前後各截幾格看（這是解碼，不會吃很多 CPU）：

```powershell
ffmpeg -ss 39.5 -i out.mp4 -frames:v 30 -q:v 2 frame_%02d.jpg
```

**② 燒字幕的交界**：用自己做的或授權沒問題的 karaoke 字幕，**不能用 snooze 或 Project DIVA**。找一句歌詞剛好跨過段落交界的地方，截圖看字幕有沒有閃一下、跳一下或錯開。

**③ 大小誤差**：壓測腳本的 `jobs.csv` 有 `size_error_pct`，控制機 log 也會印「和目標差 x%」。正常應該在 ±3% 內。超過的話當天跑 `show_job.py <job_id> --check`，看是哪幾段用不完分到的位元（[詳細版](B-轉檔驗證-詳細.md#③-大小誤差)）。

**④ 音畫同步**：拿有明顯聲音和畫面對應的片段（拍手、敲擊），播成品看最後一段有沒有慢慢跑掉。

有問題就截圖加上 job_id 貼到群組。

## 4. 可以調的參數

| 參數 | 預設 | 怎麼改 | 影響 |
| --- | --- | --- | --- |
| `Preset` | medium | 建 `tc-compute` 時的參數；或改控制機和 worker 的 `/etc/transcode.env` 裡的 `PRESET` 再重啟 | 速度和畫質 |
| 段長 | 10 秒 | 每支工作可以指定：壓測腳本 `--segment-seconds 5`；全部預設在 `/etc/transcode.env` 加 `SEGMENT_SECONDS=5` 再重啟 `control` | 實驗 3(b) |
| alpha | 0.75 | 每支工作可以指定：壓測腳本 `--alpha 1.0`；全部預設在控制機 `/etc/transcode.env` 加 `ALPHA=1.0` | 實驗 3(a)。越大越偏向複雜的段；0.75 是實驗 3(a) 的結果。0 是每段一樣多位元（段長不同時和 `--method uniform` 不一樣，對照組要用 uniform） |
| overhead | 0.015 | 控制機 `/etc/transcode.env` 加 `OVERHEAD=0.02` 再 `systemctl restart control` | 成品一直超過目標就調大，一直不到就調小 |
| 分配方法 | complexity | 壓測腳本 `--method uniform` | 實驗 3(a) 的平均分配對照組 |
| 音訊位元率 | 128k | `/etc/transcode.env` 加 `AUDIO_KBPS=160` | |

改 `/etc/transcode.env` 只影響那一台機器，而且新開的 worker 不會有（它們用範本裡的設定）。所以 **alpha、段長、方法盡量用壓測腳本的參數指定**，不要改機器上的檔案。

## 5. 實驗 3

素材：Blender 開放電影（Big Buck Bunny、Sintel、Tears of Steel，CC 授權）各挑 1 分鐘 1080p：**靜態多的**、**動作多的**、**混合的**。在控制機跑 `bash /opt/app/scripts/get_videos.sh exp3`（約 30 到 40 分鐘）：它會下載三部片，每一分鐘用 ultrafast 轉一次量大小（`~/videos/scan.csv`），挑最小的當 `static.mp4`、最大的當 `action.mp4`、中間的當 `mixed.mp4`（`clips.csv`）。片頭 30 秒和最後 1/4（片尾名單）不算。

所有實驗都在控制機跑壓測腳本（`sudo -i; cd /opt/app` 之後）。**worker 台數固定**（例如 4 台，Min=Max=Desired=4，方法見 [C 的手冊](C-文件與實驗.md)第 6 節），結果才能比。

**(a) 三種位元分配方法**

```bash
for v in static action mixed; do
  python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/$v.mp4 --jobs 1 --target-mb 20 \
    --method uniform --label "uniform-$v" --out ~/runs/3a/uniform-$v
  for a in 0.5 0.75 1.0; do
    python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/$v.mp4 --jobs 1 --target-mb 20 \
      --alpha $a --label "complexity-a$a-$v" --out ~/runs/3a/c$a-$v
  done
done
```

單機整支兩階段（基準）：12 支跑完、worker 改回 0 台之後，直接在控制機跑（和 worker 同機型，這時 CPU 是空的），位元率 = (20 × 8,000,000 × 0.985 − 音訊位元) ÷ 片長秒數。指令見[詳細版任務 B4](B-轉檔驗證-詳細.md#任務-b4-實驗-3a位元分配方法)步驟 6。

每一支成品都下載下來跑 VMAF（第 6 節）。成品在 `OUT_BUCKET` 的 `jobs/<job_id>/`，`job_id` 在 `jobs.csv`：

```bash
set -a; . /etc/transcode.env; set +a
aws s3 cp "s3://$OUT_BUCKET/jobs/<job_id>/" ~/outputs/<label>/ --recursive
```

表格：影片 × 方法 → 大小誤差、VMAF 平均、VMAF 最差 5%、時間。圖：並排長條圖、VMAF 對時間的散佈圖；同一個動作場景三種方法的截圖並排（讓看不懂 VMAF 的人也看得出差別）。

**(b) 段長**：同一支影片、同樣台數，`--segment-seconds` 用 5、10、30、60 各跑一次。量總時間和 VMAF。注意：切段只能在關鍵影格切，原片關鍵影格間隔比段長還長的話，段會比指定的長。所以先把影片重新編碼一次，關鍵影格固定每 2 秒一個（`-force_key_frames "expr:gte(t,n_forced*2)"`），VMAF 的參考片也用這支。指令見[詳細版任務 B5](B-轉檔驗證-詳細.md#任務-b5-實驗-3b段長)。

**(d) 燒字幕的加速比**：worker 固定 1、3、5 台，每個台數各跑一次燒字幕（`--task subtitle --subtitle x.ass --font x.ttf`，4 支）和一次一般轉檔（同一支影片、4 支），兩條加速比畫在同一張圖上。兩種都在自己的帳號、同一天跑；不拿 C 實驗 1 的數字比，不同帳號、不同時間的誤差會混進去。指令見[詳細版任務 B6](B-轉檔驗證-詳細.md#任務-b6-實驗-3d燒字幕的加速比)。

**(c) 機型比較**是選配，時間不夠就砍。

## 6. VMAF

用 [scripts/vmaf.py](../scripts/vmaf.py)。先確認 ffmpeg 有 libvmaf：`ffmpeg -hide_banner -filters | grep vmaf`。Ubuntu 的 ffmpeg 沒有的話，下載 BtbN 的靜態版（GitHub `BtbN/FFmpeg-Builds` 的 release，`ffmpeg-master-latest-linux64-gpl.tar.xz`），解壓縮後用 `--ffmpeg` 指定路徑。

```bash
python3 scripts/vmaf.py ~/outputs/uniform-action/action_enc.mp4 ~/videos/action.mp4 \
  --target-mb 20 --label uniform-action --csv ~/runs/vmaf.csv
```

- VMAF 很吃 CPU。在控制機跑，但要等實驗都跑完、worker 改回 0 台、沒有工作在轉的時候。
- 輸出 `vmaf_mean`（平均）和 `vmaf_p5`（最差 5%）。依複雜度分配要贏的是最差 5%：動作場景不會糊掉。
- 燒字幕的成品不要拿來比（字幕會被當成失真），3(d) 只比速度。

## 7. 最後把影片接起來

簡報是每個人各自錄的（C 頭尾兩段、A、B 各一段），加上 A 錄的 demo，一共五段：`1-C.mp4`、`2-A.mp4`、`3-B.mp4`、`4-C.mp4`、`5-demo.mp4`。12/22 中午定稿後在筆電上接（用 QSV，不會吃滿 CPU）：

1. 每段先統一成 1920×1080、30 fps、48 kHz 雙聲道，順便用 `-ss`、`-to` 切掉按錄影、停錄影的那幾秒，輸出到 `norm\`。
2. 用 concat demuxer 照檔名順序直接複製接起來。

```powershell
New-Item -ItemType Directory -Force norm | Out-Null
$vf = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=nv12"
ffmpeg -y -ss 3 -to 150 -i 1-C.mp4 -vf $vf -c:v h264_qsv -global_quality 22 -c:a aac -ar 48000 -ac 2 -b:a 192k norm\1-C.mp4
# 其他四段照樣各一行
Get-ChildItem norm\*.mp4 | Sort-Object Name | ForEach-Object { "file 'norm/$($_.Name)'" } | Set-Content -Encoding ascii list.txt
ffmpeg -y -f concat -safe 0 -i list.txt -c copy final.mp4
```

每段都要有聲音，不然接起來會出錯。哪段重錄了只要重跑那一行再接一次。完整步驟見[詳細版任務 B8](B-轉檔驗證-詳細.md#任務-b8-把影片接起來)。接好後檢查總長度（`ffprobe -v error -show_entries format=duration -of csv=p=0 final.mp4`），大約 900 秒，交給 C 上傳。

## 8. 看到奇怪結果時

| 狀況 | 可能的原因 |
| --- | --- |
| 成品比目標小很多（例如 −30%） | 素材太簡單、分到的位元率太高，畫面已經用不完（x264 的量化參數到底了）。在筆電用 320x240 的小測試片就會這樣；1080p 實片應該不會。真的遇到就記下來，報告可以討論 |
| 成品一直比目標大 | overhead 太小，調大 |
| 某一段特別糊 | 看 `bitrates`，那段是不是被分到很少。alpha 太大的話，簡單的段會被分得太少 |
| 交界處跳格、花屏 | 截圖和 job_id 貼回來 |
| 字幕在交界處閃一下 | 截圖和 job_id 貼回來 |
| 工作 `failed`，錯誤說「指定大小太小」 | 目標大小連音訊都放不下，換大一點的目標 |

## 9. 報告和簡報

- **12/17–12/18**：等 bench 或等機器的空檔，先寫報告第 3 章的演算法那一節（英文，第 1 節的中文整理可以照著改寫）和自己的投影片。設計已經定了，不用等數據。
- **12/21**：補實驗 3 的數字、表格和圖；幫 C 檢查 Related Work 的技術描述。
- **12/21 晚上**：錄自己那段簡報（做法見 [C 的手冊](C-文件與實驗.md#12-錄影和交件)第 12 節），檔名 `3-B.mp4`。
- **12/22**：上午一起看第一版、重錄有問題的段落；下午照第 7 節接影片。

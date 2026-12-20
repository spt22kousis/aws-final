# B 的手冊（詳細版）：轉檔驗證

> 這是一步一步的版本。熟了之後看[一般版](B-轉檔驗證.md)就好，一般版第 1 節有「程式在做什麼」的整理，簡報前要看懂。
>
> 你負責：量單機時間、決定 preset；在雲端檢查轉出來的東西對不對；實驗 3 和 VMAF；最後把影片接起來。
>
> 很多步驟寫「照[共用任務 N](AWS主控台操作.md)」，意思是打開 [AWS 主控台操作](AWS主控台操作.md)，做那個任務，做完再回來。
>
> **你用自己的 Learner Lab 帳號**。實驗 3 要把 worker 固定台數，和 A、C 的實驗放在同一套環境會互相干擾；各用各的帳號，三個人的實驗才能同時跑。
>
> 遇到錯誤就照[共用任務 12](AWS主控台操作.md#任務-12-出錯時抓錯誤訊息)抓錯誤訊息貼到群組，負責和 AI 對話的人會拿去修，不用先經過 A。

## 目錄

| 任務 | 什麼時候 | 大約多久 |
| --- | --- | --- |
| [任務 B1 量單機時間](#任務-b1-量單機時間) | 12/16–12/17 | 1 到 2 小時 |
| [任務 B2 建自己的環境、準備影片](#任務-b2-建自己的環境準備影片) | A 說「環境通了」之後 | 1 小時（大多在等） |
| [任務 B3 在雲端檢查成品](#任務-b3-在雲端檢查成品) | 12/18 | 1 小時 |
| [任務 B4 實驗 3(a)：位元分配方法](#任務-b4-實驗-3a位元分配方法) | 12/19 | 2 到 3 小時 |
| [任務 B5 實驗 3(b)：段長](#任務-b5-實驗-3b段長) | 12/20 | 1 小時 |
| [任務 B6 實驗 3(d)：燒字幕的加速比](#任務-b6-實驗-3d燒字幕的加速比) | 12/20 | 2 小時（大多在等） |
| [任務 B7 報告和簡報](#任務-b7-報告和簡報) | 12/17 起 | |
| [任務 B8 把影片接起來](#任務-b8-把影片接起來) | 12/22 下午 | 30 分鐘 |
| [每天收工](#每天收工) | **每天** | 10 分鐘 |

---

## 任務 B1 量單機時間

在一台單獨的 c5.large 上，量「一台機器轉一支影片要多久」。這個數字決定 preset，也是實驗的基準。

1. 照[共用任務 1](AWS主控台操作.md#任務-1-開-learner-lab-進主控台)進主控台。
2. 照[共用任務 10](AWS主控台操作.md#任務-10-開一台單獨的-ec2)開一台 `ffmpeg-bench`，並連進去。
3. 安裝 ffmpeg，下載程式（貼上，大約 2 分鐘）：

   ```bash
   apt-get update -q && apt-get install -y -q ffmpeg && cd ~ && git clone --depth 1 https://github.com/spt22kousis/aws-final.git && nproc
   ```

   最後一行是 `2`（c5.large 有 2 個 vCPU）。
4. 下載測試影片，剪出 1 分鐘 1080p（大約 5 分鐘）：

   ```bash
   bash ~/aws-final/scripts/get_videos.sh
   ```

   最後一行看到 `好了：/root/videos/clip1080.mp4` 就好了。
5. 做一支 4K 版（用 1080p 放大，測負載用），大約 5 分鐘：

   ```bash
   cd ~/videos && ffmpeg -hide_banner -loglevel error -i clip1080.mp4 -vf scale=3840:2160 -c:v libx264 -preset veryfast -crf 18 -c:a copy clip4k.mp4 && ls -lh clip4k.mp4
   ```

6. 跑計時腳本，一行一行貼，每行跑完再貼下一行。每行會跑幾分鐘到十幾分鐘，最後印出一段結果：

   ```bash
   cd ~/videos && bash ~/aws-final/scripts/bench.sh clip1080.mp4 medium 3000k
   ```

   ```bash
   cd ~/videos && bash ~/aws-final/scripts/bench.sh clip1080.mp4 veryfast 3000k
   ```

   ```bash
   cd ~/videos && bash ~/aws-final/scripts/bench.sh clip1080.mp4 slow 3000k
   ```

   ```bash
   cd ~/videos && bash ~/aws-final/scripts/bench.sh clip4k.mp4 medium 12000k
   ```

   3000k 大約等於「1 分鐘壓到 25 MB」。每次印出來的結果像這樣，**整段抄到下面的表**：

   ```
   整支兩階段 95.3 秒
   切段 1.2 秒｜段數 6｜每段平均 16.8 秒｜最慢一段 18.1 秒｜段落加總 100.9 秒
   合併 0.4 秒
   ```

   | 影片 | preset | 整支兩階段 | 切段 | 每段平均 | 最慢一段 | 段落加總 | 合併 | 檔案大小 |
   | --- | --- | --- | --- | --- | --- | --- | --- | --- |
   | 1080p | veryfast | | | | | | | |
   | 1080p | medium | | | | | | | |
   | 1080p | slow | | | | | | | |
   | 4K | medium | | | | | | | |

   檔案大小是最後 `ls -l` 印出來的 `final.mp4` 那一列的數字（位元組）。
7. 量畫質（有沒有 libvmaf）：

   ```bash
   ffmpeg -hide_banner -filters | grep -c vmaf
   ```

   - 印出 `1` 或更多：有。貼下面這行量 medium 的成品（2 vCPU 要跑好幾分鐘）：

     ```bash
     cd ~/videos && ffmpeg -hide_banner -i work_clip1080_medium/final.mp4 -i clip1080.mp4 -lavfi "[0:v][1:v]libvmaf" -f null - 2>&1 | grep "VMAF score"
     ```

   - 印出 `0`：沒有。記下來，在群組講（實驗 3 會用另外下載的 ffmpeg，見[任務 B4](#任務-b4-實驗-3a位元分配方法)步驟 9）。
8. 決定 preset：選「單台轉 1 分鐘 1080p，**整支兩階段**要 1 到 2 分鐘以上」的那個。太快的話，自動擴展還沒加上機器，工作就做完了。
9. 在群組講：
   - 用哪個 preset。
   - 單台轉 10 支 1 分鐘要多久（整支兩階段 × 10）。C 要用這個估實驗 1 的時間。
   - 「最慢一段」的秒數。
10. 照[共用任務 10](AWS主控台操作.md#任務-10-開一台單獨的-ec2)最後的方法 **Terminate** `ffmpeg-bench`。
11. 回 Learner Lab 按 **End Lab**。

---

## 任務 B2 建自己的環境、準備影片

**等 A 在群組說「環境通了」再做。**

1. 照[共用任務 1](AWS主控台操作.md#任務-1-開-learner-lab-進主控台)到[共用任務 4](AWS主控台操作.md#任務-4-建-tc-compute-並打開網頁)，在**你自己的帳號**建 `tc-storage` 和 `tc-compute`。`Preset` 填群組裡講好的值。
2. 照[共用任務 5](AWS主控台操作.md#任務-5-連進機器的終端機)連進 `tc-control`。
3. 下載實驗 3 的影片（貼上，大約 30 到 40 分鐘，可以去做別的事）：

   ```bash
   bash /opt/app/scripts/get_videos.sh exp3
   ```

   它會做這些事：
   - 下載三部 Blender 開放電影（Big Buck Bunny、Sintel、Tears of Steel，都是 CC 授權）。
   - 每部片每一分鐘用最快的設定轉一次，記下轉出來多大（越大越複雜），寫到 `~/videos/scan.csv`。
   - 挑出最簡單的一分鐘（`static.mp4`）、最複雜的一分鐘（`action.mp4`）、中間的一分鐘（`mixed.mp4`）。
   - 片頭 30 秒和最後 1/4（片尾名單）不算。
4. 跑完會印出挑了哪三段，像這樣：

   ```
   clip,film,start_s,probe_bytes
   static,bbb_1080p.mp4,30,5123456
   mixed,tos_1080p.mov,270,18234567
   action,sintel_1080p.mkv,450,40123456
   ```

   截圖貼到群組（報告要寫素材怎麼挑的）。
5. 中途斷線的話，重新連進去（[共用任務 5](AWS主控台操作.md#任務-5-連進機器的終端機)），tmux 裡的程式還在跑。真的停掉了，再貼一次步驟 3 的指令，下載過的不會重抓。

---

## 任務 B3 在雲端檢查成品

用網頁轉幾支，**下載回筆電**檢查。有問題就截圖加上工作編號貼到群組。

### ① 段落交界有沒有跳格或花屏

1. 照[共用任務 8](AWS主控台操作.md#任務-8-把控制機上的檔案拿回筆電)把 `~/videos/action.mp4` 拿回筆電（步驟 1 的指令換成下面這行）：

   ```bash
   aws s3 cp ~/videos/action.mp4 "s3://$OUT_BUCKET/results/action.mp4"
   ```

2. 瀏覽器開 `ApiUrl` → **一般轉檔** → 選 `action.mp4` → **指定大小** `20` → **上傳並開始**。
3. 網頁上的「工作編號」抄下來。等出現**下載** → 下載，存成 `out.mp4`。
4. 在控制機的終端機查每段的起點（`<job_id>` 換成工作編號）：

   ```bash
   /opt/app/.venv/bin/python /opt/app/scripts/show_job.py <job_id>
   ```

   會印出每段的起點、長度、複雜度、分到的位元率，以及成品大小和誤差。**截圖存起來**，簡報講演算法時可以用。
5. 在筆電上，挑一個交界（例如起點 `40.0` 秒那段），截交界前後的畫面。在 `out.mp4` 所在的資料夾開 PowerShell，貼上（`39.5` 換成交界前 0.5 秒）：

   ```powershell
   ffmpeg -ss 39.5 -i out.mp4 -frames:v 30 -q:v 2 frame_%02d.jpg
   ```

   這只是解碼，不會吃很多 CPU。打開這 30 張圖，看有沒有突然變糊、色塊、跳格。
6. 用播放器播交界前後幾秒，看有沒有卡一下。

### ② 燒字幕的交界

1. 準備一個 `.ass` 字幕和它用的字型檔。用自己做的或授權沒問題的，**不能用 snooze 或 Project DIVA**。
2. 網頁 → **燒錄字幕** → 選影片、字幕、字型 → 上傳並開始 → 下載。
3. 找一句字幕剛好跨過段落交界的地方（交界時間用 ①步驟 4 的方法查），截圖看字幕有沒有閃一下、跳一下或錯開。

### ③ 大小誤差

`show_job.py` 印出的「和目標差」正常應該在 **±3%** 內。超過的話，**當天**（轉好的段落 1 天後會被刪掉）在控制機加 `--check` 再跑一次：

```bash
/opt/app/.venv/bin/python /opt/app/scripts/show_job.py <job_id> --check
```

它會列出每段「分配的」和「實際的」視訊位元率、每段長度，以及成品長度和原片長度。整段輸出貼到群組。

- 只有某幾段的「差」特別負：x264 在那幾段用不完分到的位元（通常是畫面幾乎不動的段落）。
- 成品長度和原片差超過 0.2 秒：切段或合併有問題。

如果是 overhead 估錯（每段都準、只有總大小差一點），看[一般版第 4 節](B-轉檔驗證.md#4-可以調的參數)調 overhead。

### ④ 音畫同步

拿有明顯聲音和畫面對應的片段（拍手、敲擊），轉完播成品，看**最後一段**的聲音有沒有慢慢跑掉。

---

## 任務 B4 實驗 3(a)：位元分配方法

比四種做法：平均分配（uniform）、依複雜度分配（alpha 0.5、0.75、1.0），再加上「單機整支兩階段」當基準。

1. 照[共用任務 6](AWS主控台操作.md#任務-6-改-worker-台數)把 worker **固定 4 台**，等機器好。
2. 在控制機的終端機貼上（12 支工作一支一支跑，大約 30 到 60 分鐘）：

   ```bash
   cd /opt/app && for v in static action mixed; do
     python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/$v.mp4 --jobs 1 --target-mb 20 \
       --method uniform --label "uniform-$v" --out ~/runs/3a/uniform-$v
     for a in 0.5 0.75 1.0; do
       python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/$v.mp4 --jobs 1 --target-mb 20 \
         --alpha $a --label "c$a-$v" --out ~/runs/3a/c$a-$v
     done
   done; echo 全部跑完
   ```

3. 看到 `全部跑完` 後，照[共用任務 6](AWS主控台操作.md#任務-6-改-worker-台數)把 worker 改回 **Desired 0、Min 0、Max 5**（接下來的步驟不用 worker，省錢）。
4. 確認 12 支都成功：

   ```bash
   cut -d, -f1,7,8,11,17 ~/runs/3a/summary.csv
   ```

   每一列的 `done` 是 `1`、`failed` 是 `0`。
5. 把 12 支成品從 S3 抓到控制機：

   ```bash
   for d in ~/runs/3a/*/; do
     label=$(basename "$d"); id=$(awk -F, 'NR==2{print $2}' "$d/jobs.csv")
     aws s3 cp "s3://$OUT_BUCKET/jobs/$id/" ~/outputs/$label/ --recursive --quiet && echo "$label 好了"
   done
   ```

6. 跑單機整支兩階段（基準）。這時沒有工作在跑，控制機的 CPU 是空的，可以直接用控制機（和 worker 同機型）。大約 10 到 20 分鐘：

   ```bash
   echo "video,preset,kbps,seconds" > ~/runs/3a/single.csv; cd /tmp
   for v in static action mixed; do
     dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 ~/videos/$v.mp4)
     kbps=$(python3 -c "print(round((20*8e6*0.985 - 128000*$dur) / $dur / 1000))")
     mkdir -p ~/outputs/single-$v; t0=$(date +%s)
     ffmpeg -y -loglevel error -i ~/videos/$v.mp4 -an -c:v libx264 -preset $PRESET -b:v ${kbps}k -pix_fmt yuv420p -fps_mode passthrough -pass 1 -passlogfile /tmp/p -f null /dev/null
     ffmpeg -y -loglevel error -i ~/videos/$v.mp4 -c:v libx264 -preset $PRESET -b:v ${kbps}k -pix_fmt yuv420p -fps_mode passthrough -pass 2 -passlogfile /tmp/p -c:a aac -b:a 128k ~/outputs/single-$v/single.mp4
     echo "$v,$PRESET,$kbps,$(( $(date +%s) - t0 ))" | tee -a ~/runs/3a/single.csv
   done
   ```

   位元率的算法：(20 MB × 8,000,000 × 0.985 − 音訊 128 kbps × 片長) ÷ 片長，和雲端版用一樣的目標。

   `-fps_mode passthrough` 不能拿掉：沒有它的話，第 2 階段輸出 mp4 時會補影格，兩個階段的影格數對不上，x264 會出錯（`Incomplete MB-tree stats file`）。
7. 檢查有沒有 libvmaf：

   ```bash
   ffmpeg -hide_banner -filters | grep -c vmaf
   ```

   - 印出 `1` 或更多：有，跳到步驟 9。
   - 印出 `0`：做步驟 8。
8. 下載有 libvmaf 的 ffmpeg（BtbN 的靜態版，大約 1 分鐘）：

   ```bash
   cd /opt && wget -q https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz && tar xf ffmpeg-master-latest-linux64-gpl.tar.xz && export FFMPEG=/opt/ffmpeg-master-latest-linux64-gpl/bin/ffmpeg && $FFMPEG -hide_banner -filters | grep -c vmaf
   ```

   最後印出 `1` 或更多就好了。斷線重連後要再貼一次 `export FFMPEG=/opt/ffmpeg-master-latest-linux64-gpl/bin/ffmpeg`。
9. 量 15 支成品的 VMAF（每支幾分鐘，總共大約 30 到 60 分鐘）：

   ```bash
   for d in ~/outputs/*/; do
     label=$(basename "$d"); v=${label##*-}
     python3 /opt/app/scripts/vmaf.py "$d"*.mp4 ~/videos/$v.mp4 --target-mb 20 --label "$label" --csv ~/runs/3a/vmaf.csv
   done; echo VMAF 全部跑完
   ```

   12/20 以前量的 VMAF 要重量：舊版 `vmaf.py` 照時間戳配對影格，原片來自 mkv（Sintel）的話，大約每 3 格就配錯一格，分數會偏低很多（最低分會出現 0）。新版照影格順序配對；成品和原片格數不同時會印「注意」，那筆分數不能用。

10. 截同一個畫面的對照圖（讓看不懂 VMAF 的人也看得出差別）。`30` 是第幾秒，可以先看過 `action.mp4` 挑一個動作最多的時間再改：

    ```bash
    T=30; mkdir -p ~/runs/3a/frames
    ffmpeg -loglevel error -y -ss $T -i ~/videos/action.mp4 -frames:v 1 ~/runs/3a/frames/original.png
    for d in ~/outputs/*-action/; do ffmpeg -loglevel error -y -ss $T -i "$d"*.mp4 -frames:v 1 ~/runs/3a/frames/$(basename "$d").png; done
    ls ~/runs/3a/frames
    ```

11. 照[共用任務 8](AWS主控台操作.md#任務-8-把控制機上的檔案拿回筆電)把 `runs` 拿回筆電。
12. 在 Google 試算表整理：

    - 匯入 `3a/vmaf.csv`、`3a/summary.csv`、`3a/single.csv`。
    - 表格：影片 × 方法 → 大小誤差、VMAF 平均（`vmaf_mean`）、VMAF 最差 5%（`vmaf_p5`）、時間。
    - 圖：三支影片各方法的 VMAF 並排長條圖；VMAF 對時間的散佈圖。
    - 依複雜度分配要贏的是**最差 5%**：動作場景不會糊掉。

---

## 任務 B5 實驗 3(b)：段長

同一支影片、同樣 4 台 worker，段長用 5、10、30、60 秒各跑一次。

1. 先把 `mixed.mp4` 重新編碼一次，讓關鍵影格固定每 2 秒一個。切段只能在關鍵影格切，原片的關鍵影格間隔太長的話，段長會不準。大約 3 分鐘：

   ```bash
   cd ~/videos && ffmpeg -y -loglevel error -i mixed.mp4 -c:v libx264 -preset veryfast -crf 16 -force_key_frames "expr:gte(t,n_forced*2)" -c:a copy mixed_k2.mp4 && ls -lh mixed_k2.mp4
   ```

2. 照[共用任務 6](AWS主控台操作.md#任務-6-改-worker-台數)把 worker **固定 4 台**，等機器好。
3. 貼上（大約 20 分鐘）：

   ```bash
   cd /opt/app && for s in 5 10 30 60; do
     python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/mixed_k2.mp4 --jobs 1 --target-mb 20 \
       --segment-seconds $s --label "seg$s" --out ~/runs/3b/seg$s
   done; echo 全部跑完
   ```

4. worker 改回 **Desired 0、Min 0、Max 5**。
5. 抓成品、量 VMAF（參考片是 `mixed_k2.mp4`）。沒有 libvmaf 的話先照[任務 B4](#任務-b4-實驗-3a位元分配方法)步驟 8 設定 `FFMPEG`：

   ```bash
   for d in ~/runs/3b/*/; do
     label=$(basename "$d"); id=$(awk -F, 'NR==2{print $2}' "$d/jobs.csv")
     aws s3 cp "s3://$OUT_BUCKET/jobs/$id/" ~/outputs3b/$label/ --recursive --quiet
     python3 /opt/app/scripts/vmaf.py ~/outputs3b/$label/*.mp4 ~/videos/mixed_k2.mp4 --target-mb 20 --label "$label" --csv ~/runs/3b/vmaf.csv
   done; echo VMAF 全部跑完
   ```

6. 照[共用任務 8](AWS主控台操作.md#任務-8-把控制機上的檔案拿回筆電)把 `runs` 拿回筆電。畫「段長 → 總時間」和「段長 → VMAF」兩張圖。段太短：每段的固定成本（開機、上傳下載）佔比變高；段太長：平行度不夠。

---

## 任務 B6 實驗 3(d)：燒字幕的加速比

燒字幕和一般轉檔，worker 固定 **1、3、5 台**，每個台數兩種各跑一次，畫兩條加速比比較。兩種都在你的帳號、同一天跑，數字才能直接比（不拿 C 實驗 1 的數字：不同帳號、不同時間，誤差會混進去）。

1. 準備 `.ass` 字幕和字型檔（[任務 B3](#任務-b3-在雲端檢查成品) ② 用的那組）。**檔名先改成英文、不要有空白**，例如 `sub.ass`、`font.ttf`。
2. 照[共用任務 9](AWS主控台操作.md#任務-9-把筆電的檔案傳到控制機)傳到控制機的 `~/uploads/`，確認檔名：

   ```bash
   ls ~/uploads/
   ```

3. **每一輪**（N 依序是 5、3、1）：
   1. 照[共用任務 6](AWS主控台操作.md#任務-6-改-worker-台數)把 worker 固定 **N 台**，等機器好。
   2. 貼上。先把**四個 `N`** 改成這一輪的台數，`sub.ass`、`font.ttf` 改成你的檔名。先跑燒字幕 4 支，再跑一般轉檔 4 支：

      ```bash
      cd /opt/app && python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 \
        --task subtitle --subtitle ~/uploads/sub.ass --font ~/uploads/font.ttf \
        --jobs 4 --target-mb 20 --label sub-workers=N --out ~/runs/3d/sub-wN \
      && python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 \
        --jobs 4 --target-mb 20 --label enc-workers=N --out ~/runs/3d/enc-wN
      ```

   3. 跑完記下兩次的「總時間」。1 台的那一輪最久，大約 40 分鐘到 1 小時。
4. 全部做完，worker 改回 **Desired 0、Min 0、Max 5**。
5. 照[共用任務 8](AWS主控台操作.md#任務-8-把控制機上的檔案拿回筆電)把 `runs` 拿回筆電。`3d/summary.csv` 的 `makespan_s` 是每一輪的總時間。
6. 畫圖：X 軸是台數（1、3、5），兩條線分別是燒字幕和一般轉檔的加速比（1 台的總時間 ÷ N 台的總時間），再加一條理想的直線。

燒字幕的成品不要拿來量 VMAF（字幕會被當成失真），這個實驗只比速度。

**3(c) 機型比較**是選配，時間不夠就不做。

---

## 任務 B7 報告和簡報

不要等到 12/21 才寫。演算法的設計已經定了，不需要實驗數據。

1. **12/17–12/18**（等 bench 或等機器的空檔）：
   - 寫報告第 3 章的演算法那一節（英文）：切段、量複雜度、分配位元、兩階段編碼、合併、燒字幕加回段落起點。[一般版第 1 節](B-轉檔驗證.md#1-程式在做什麼)是中文整理，可以照著改寫。
   - 做自己那幾頁投影片，講稿照 [期末簡報草稿](期末簡報草稿.md)。
2. **12/21**：補實驗 3 的數字、表格和圖；幫 C 檢查 Related Work 的技術描述。
3. **12/21 晚上**：錄自己那段簡報，做法見 [C 的手冊](C-文件與實驗.md#12-錄影和交件)第 12 節。檔名 `3-B.mp4`，放到群組的共用資料夾。
4. **12/22 上午**：三個人一起看第一版，自己的段落有問題就重錄，用同樣的檔名蓋掉。

---

## 任務 B8 把影片接起來

12/22 中午各段定稿之後，在筆電上做（用 Intel 內顯 QSV，不會吃滿 CPU）。各段是不同人、不同工具錄的，解析度、幀率、音訊取樣率多半不同，先統一規格再接。

1. 從共用資料夾把五個檔案下載到同一個資料夾：

   | 檔名 | 內容 |
   | --- | --- |
   | `1-C.mp4` | C：動機、相關研究 |
   | `2-A.mp4` | A：架構、雲端技術、容錯 |
   | `3-B.mp4` | B：演算法、實驗 3 |
   | `4-C.mp4` | C：實驗 1、成本、結論 |
   | `5-demo.mp4` | A 錄的 demo |

2. 每個檔案播一下，記下**要從第幾秒開始、到第幾秒結束**（切掉按錄影、停錄影的那幾秒）。
3. 在那個資料夾開 PowerShell，先貼這兩行：

   ```powershell
   New-Item -ItemType Directory -Force norm | Out-Null
   $vf = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=nv12"
   ```

4. 每個檔案貼一行，統一成 1920×1080、30 fps、48 kHz 雙聲道。`-ss 3` 是從第 3 秒開始、`-to 150` 是到第 150 秒結束，改成步驟 2 記下的數字；不用切的話，把 `-ss 3 -to 150` 整段拿掉：

   ```powershell
   ffmpeg -y -ss 3 -to 150 -i 1-C.mp4 -vf $vf -c:v h264_qsv -global_quality 22 -c:a aac -ar 48000 -ac 2 -b:a 192k norm\1-C.mp4
   ```

   ```powershell
   ffmpeg -y -ss 3 -to 210 -i 2-A.mp4 -vf $vf -c:v h264_qsv -global_quality 22 -c:a aac -ar 48000 -ac 2 -b:a 192k norm\2-A.mp4
   ```

   ```powershell
   ffmpeg -y -ss 3 -to 140 -i 3-B.mp4 -vf $vf -c:v h264_qsv -global_quality 22 -c:a aac -ar 48000 -ac 2 -b:a 192k norm\3-B.mp4
   ```

   ```powershell
   ffmpeg -y -ss 3 -to 120 -i 4-C.mp4 -vf $vf -c:v h264_qsv -global_quality 22 -c:a aac -ar 48000 -ac 2 -b:a 192k norm\4-C.mp4
   ```

   ```powershell
   ffmpeg -y -i 5-demo.mp4 -vf $vf -c:v h264_qsv -global_quality 22 -c:a aac -ar 48000 -ac 2 -b:a 192k norm\5-demo.mp4
   ```

   - 每個檔案都要**有聲音**（demo 沒錄到聲音的話，在群組講，要另外處理）。
   - 哪一段重錄了，只要重跑那一行，再做步驟 5。
5. 照檔名順序接起來（不重新編碼，幾秒就好）：

   ```powershell
   Get-ChildItem norm\*.mp4 | Sort-Object Name | ForEach-Object { "file 'norm/$($_.Name)'" } | Set-Content -Encoding ascii list.txt
   ffmpeg -y -f concat -safe 0 -i list.txt -c copy final.mp4
   ```

6. 檢查總長度：

   ```powershell
   ffprobe -v error -show_entries format=duration -of csv=p=0 final.mp4
   ```

   大約 `900`（15 分鐘）。
7. 從頭播一次，看每個接縫有沒有黑畫面太久、聲音有沒有斷掉或突然變大聲。
8. 交給 C 上傳。

---

## 每天收工

照[共用任務 11](AWS主控台操作.md#任務-11-每天收工)做。**每天最後一定要做。**

看到奇怪的結果，先看[一般版第 8 節](B-轉檔驗證.md#8-看到奇怪結果時)。

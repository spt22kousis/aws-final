# A 的手冊（詳細版）：雲端部署

> 這是一步一步的版本。熟了之後看[一般版](A-雲端部署.md)就好，兩份的內容一樣。
>
> 你負責：在自己的 Learner Lab 帳號建環境、確認每一段有通、把錯誤貼回來修；確認自動擴展；實驗 2（故障恢復）；畫架構圖；每天收工刪 `tc-compute`。
>
> 很多步驟寫「照[共用任務 N](AWS主控台操作.md)」，意思是打開 [AWS 主控台操作](AWS主控台操作.md)，做那個任務，做完再回來。

## 目錄

| 任務 | 什麼時候 |
| --- | --- |
| [任務 A1 第一次部署](#任務-a1-第一次部署) | 12/16–12/17 |
| [任務 A2 確認每一段有通](#任務-a2-確認每一段有通) | 部署完馬上做 |
| [任務 A3 出錯時：回報和更新程式](#任務-a3-出錯時回報和更新程式) | 遇到就做 |
| [任務 A4 確認自動擴展](#任務-a4-確認自動擴展) | 12/18 |
| [任務 A5 實驗 2：故障恢復](#任務-a5-實驗-2故障恢復) | 12/19–12/20 |
| [任務 A6 畫架構圖](#任務-a6-畫架構圖) | 12/21 |
| [任務 A7 報告和簡報](#任務-a7-報告和簡報) | 12/17 起 |
| [每天收工](#每天收工) | **每天** |

---

## 任務 A1 第一次部署

程式和範本都寫好了，本機用模擬的 AWS 測過，但**還沒在真的 Learner Lab 跑過**。第一次一定會遇到問題，這是正常的，照[任務 A3](#任務-a3-出錯時回報和更新程式)貼回來就好。

1. 開一場 Google Meet，分享整個瀏覽器畫面。**負責和 AI 對話的人一定要在**，出錯時當場把錯誤訊息貼給 AI，不用在群組來回轉。B、C 有空就一起看，之後他們在自己的帳號建環境時就不會怕。
2. 照[共用任務 1](AWS主控台操作.md#任務-1-開-learner-lab-進主控台)開 Learner Lab、進主控台。
3. 照[共用任務 2](AWS主控台操作.md#任務-2-下載範本)下載範本。
4. 照[共用任務 3](AWS主控台操作.md#任務-3-建-tc-storage)建 `tc-storage`。
5. 照[共用任務 4](AWS主控台操作.md#任務-4-建-tc-compute-並打開網頁)建 `tc-compute`，一直做到看見上傳網頁。
   - `Preset` 用預設的 medium。B 量完單機時間後，如果要改，之後重建時再改。
6. 把 `ApiUrl` 貼到群組，讓大家看得到網頁。

---

## 任務 A2 確認每一段有通

照順序做。**哪一步不對就停下來**，照[任務 A3](#任務-a3-出錯時回報和更新程式)回報。

### ① 控制機裝好了嗎

1. 照[共用任務 5](AWS主控台操作.md#任務-5-連進機器的終端機)連進 `tc-control`。
2. 貼上：

   ```bash
   tail -3 /var/log/cloud-init-output.log; systemctl is-active api control
   ```

3. 應該看到：
   - 前幾行裡有 `bootstrap control 完成`。
   - 最後兩行是 `active`、`active`。

### ② 負載平衡器（ALB）看得到控制機嗎

1. 主控台 → **EC2** → 左邊選單 **Load Balancing** 底下的 **Target Groups**。
2. 點名稱是 `tc-co` 開頭的那個。
3. 下方 **Targets** 分頁，**Health status** 要是 **healthy**（綠色）。
   - **initial**：還在檢查，等 1 分鐘重新整理。
   - **unhealthy**：控制機的網頁沒起來。照[任務 A3](#任務-a3-出錯時回報和更新程式)抓 `api` 的 log。

### ③ 用壓測腳本送一支工作

1. 回到控制機的終端機（tmux 裡）。
2. 下載測試影片（Big Buck Bunny，CC 授權），大約 5 分鐘：

   ```bash
   bash /opt/app/scripts/get_videos.sh
   ```

   最後一行看到 `好了：/root/videos/clip1080.mp4（…M）` 就好了。
3. 送一支工作，指定 20 MB：

   ```bash
   cd /opt/app && python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 --jobs 1 --target-mb 20 --out ~/runs/try
   ```

4. 畫面每 5 秒印一行進度。會依序看到 `splitting` → `encoding` → `merging` → `done`。
   - 一開始 worker 是 **0 台**，會停在 `encoding` 一陣子：佇列有東西後，擴展警報大約 1 到 3 分鐘才觸發，worker 開機加安裝還要 3 到 5 分鐘。**第一次大約要等 8 分鐘**，這是正常的。
5. 等的時候，另開一個分頁看 **EC2** → **Instances**，搜尋 `tc-worker`，會看到新的機器出現。
6. 最後看到「完成 1 支、失敗 0 支」和大小誤差（應該在 ±3% 內）→ 成功。

### ④ 用網頁試一次

1. 在筆電上準備一支 1 分鐘左右的影片（手機拍的就可以）。
2. 瀏覽器開 `ApiUrl`。
3. 任務選**一般轉檔** → 選影片 → **指定大小**填 `10` → 按**上傳並開始**。
4. 等到畫面出現**下載**連結（worker 還開著的話大約 1 到 3 分鐘）。
5. 下載下來，用播放器打開，確認能播、有聲音。

### ⑤ worker 有沒有自己關掉

1. 工作都做完後，等 **10 分鐘**。
2. **EC2** → **Instances** → 搜尋 `tc-worker`：全部變成 **Terminated**。
3. 沒有關掉的話：**EC2** → 左邊最下面 **Auto Scaling Groups** → 點 **WorkerGroup** → **Activity** 分頁，截圖貼到群組。

**全部通了**：在群組說「環境通了」。B 和 C 就可以在自己的帳號照做了。

---

## 任務 A3 出錯時：回報和更新程式

### 回報

1. 照[共用任務 12](AWS主控台操作.md#任務-12-出錯時抓錯誤訊息)抓錯誤訊息。
2. 貼到群組，寫清楚：
   - 你在做哪一步（例如「任務 A2 ③，停在 splitting」）。
   - 錯誤訊息（整段貼，不要只貼最後一行）。
3. 等程式修好、推上 GitHub。

### 修好後更新

依群組裡說「改了什麼」，做對應的那一種：

**改了程式（`app/`、`scripts/`）**

1. 連進 `tc-control`，貼上：

   ```bash
   cd /opt/app && git pull && systemctl restart api control && systemctl is-active api control
   ```

   最後兩行是 `active` 就好了。
2. worker 不用連進去更新。照下面「worker 換新」做，新開的機器會下載最新的程式：
   1. **EC2** → **Instances** → 搜尋 `tc-worker`，勾**所有 Running 的**。
   2. **Instance state** → **Terminate (delete) instance** → **Terminate (delete)**。
   3. 有工作在等的話，Auto Scaling 會自己開新的；沒有就等下次有工作再開。

**改了範本（`infra/compute.yaml`）或 `deploy/`**

1. 照[共用任務 11](AWS主控台操作.md#任務-11-每天收工)的步驟 1–5 刪掉 `tc-compute`。
2. 照[共用任務 2](AWS主控台操作.md#任務-2-下載範本)重新下載範本。
3. 照[共用任務 4](AWS主控台操作.md#任務-4-建-tc-compute-並打開網頁)重建。

**改了 `infra/storage.yaml`**：會在群組特別講怎麼做（通常要刪掉 `tc-storage` 重建）。

---

## 任務 A4 確認自動擴展

**規則**（寫在 `compute.yaml`）：

- 佇列裡有段落在等：加 worker。等的段落越多加越多（1–10 段加 1 台，11–30 段加 2 台，更多加 4 台），最多 7 台。
- 佇列空了，而且沒有段落在轉，**連續 5 分鐘**：worker 設成 0 台。

**步驟**

1. 確認 worker 群組是自動擴展（Desired 0、Min 0、Max 7）。不是的話照[共用任務 6](AWS主控台操作.md#任務-6-改-worker-台數)改回來。
2. 照[共用任務 7](AWS主控台操作.md#任務-7-看-cloudwatch-儀表板)打開儀表板。
3. 在控制機的終端機貼上（送 10 支）：

   ```bash
   cd /opt/app && python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 --jobs 10 --target-mb 20 --label autoscale-check --out ~/runs/autoscale-check
   ```

4. 跑的時候每幾分鐘看一次儀表板，對這張表：

   | 圖 | 應該看到 |
   | --- | --- |
   | Queue | 一開始衝高，worker 加上去後下降 |
   | Workers in service | 一台台加上去，做完幾分鐘後回到 0 |
   | Worker CPU % | 接近 100% |
   | Seconds per segment | probe 很短、encode 比較長 |
   | Failed segments | 一直是 0 |
   | API: healthy control machines | 一直是 1 |

5. 壓測跑完，再等 10 分鐘，確認 Workers in service 回到 0。
6. 截一張整個儀表板的圖貼到群組。哪一張圖跟表上說的不一樣，一起講。

---

## 任務 A5 實驗 2：故障恢復

三個情境，每個都要：**先跑一次沒故障的**（對照組），再跑一次有故障的，比多花多少時間。

**時間不夠的話，(a) 和 (b) 一定要做**：老師舉的 Failover 範例就是關掉一個 AZ。(c) 可以砍。

**準備（每天做實驗前）**

1. 照[共用任務 6](AWS主控台操作.md#任務-6-改-worker-台數)把 worker **固定 4 台**，等機器好。
2. 照[共用任務 7](AWS主控台操作.md#任務-7-看-cloudwatch-儀表板)打開儀表板。
3. 準備一個記錄表（Google 試算表或紙），每個情境記：

   | 情境 | 故障時間 | 偵測到的時間 | 恢復的時間 | 工作全部完成的時間 | 總時間（秒） |
   | --- | --- | --- | --- | --- | --- |

   時間都用**筆電右下角的時鐘**（台灣時間）。

**對照組（只要做一次）**

1. 在控制機的終端機貼上：

   ```bash
   cd /opt/app && python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 --jobs 6 --target-mb 20 --label exp2-base --out ~/runs/exp2-base
   ```

2. 跑完記下最後印的「總時間」。

### (a) 砍一台 worker

1. 貼上（和對照組一樣，只有 label 不同）：

   ```bash
   cd /opt/app && python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 --jobs 6 --target-mb 20 --label exp2-kill-worker --out ~/runs/exp2-kill-worker
   ```

2. 看終端機的進度，等到有工作是 `encoding`，而且 `segments_done` 開始增加。
3. 另一個分頁：**EC2** → **Instances** → 搜尋 `tc-worker` → 勾**一台** Running 的。
4. **Instance state** → **Terminate (delete) instance** → **Terminate (delete)**。**記下時間（故障時間）**。
5. 觀察並記時間：
   - **偵測到**：**Auto Scaling Groups** → **WorkerGroup** → **Activity** 分頁，出現新的一列 `Launching a new EC2 instance`（因為少了一台，會補一台）。
   - **恢復**：新的那台 worker 變成 **2/2 checks passed**。
   - 那台轉到一半的段落，最多 3 分鐘後會回到佇列，被別台接走。
6. 壓測跑完，確認沒有失敗：

   ```bash
   cut -d, -f2,4,10,11,14 ~/runs/exp2-kill-worker/jobs.csv
   ```

   每一列的 status 都是 `done`，而且兩個段數一樣（`segments_total` = `segments_done`）。
7. 記下總時間。

### (b) 拿掉一個 AZ

AWS 不能真的關掉一個資料中心，用「把 worker 群組的一個 AZ 拿掉」來模擬。

1. 確認 worker 是固定 4 台（兩個 AZ 各 2 台）。
2. 貼上壓測（label 改成 `exp2-az`）：

   ```bash
   cd /opt/app && python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 --jobs 6 --target-mb 20 --label exp2-az --out ~/runs/exp2-az
   ```

3. 等到 `segments_done` 開始增加。
4. **EC2** → **Auto Scaling Groups** → 點 **WorkerGroup** → **Details** 分頁 → 往下找 **Network** 區塊 → 按它的 **Edit**。
5. **Availability Zones and subnets** 裡有 `tc-private-a` 和 `tc-private-b` 兩個。按 `tc-private-a` 旁邊的 **X** 移除。
6. 按 **Update**。**記下時間（故障時間）**。
7. 觀察 **Activity** 分頁：Auto Scaling 會把 AZ-a 的 worker 終止、在 AZ-b 開新的。記下第一台被終止、最後一台新的開好的時間。
8. 壓測跑完，照 (a) 的步驟 6 確認沒有失敗，記下總時間。
9. **改回來**：同一個 **Network** → **Edit** → **Availability Zones and subnets** 下拉選單把 `tc-private-a` 加回去 → **Update**。

### (c) 砍控制機

壓測腳本在控制機上跑的話，砍控制機時它也會死掉。所以這個情境用**網頁**送工作，用**筆電**量 API 停了多久。

1. 準備一支筆電上的影片：用[共用任務 8](AWS主控台操作.md#任務-8-把控制機上的檔案拿回筆電)的方法，把 `~/videos/clip1080.mp4` 拿回筆電。步驟 1 的指令換成這行：

   ```bash
   aws s3 cp ~/videos/clip1080.mp4 "s3://$OUT_BUCKET/results/clip1080.mp4"
   ```

2. 在筆電開 **PowerShell**，`cd` 到要存記錄的資料夾，貼上下面這段。先把 `<ApiUrl>` 換成你的網址（`http://` 開頭，結尾不要有 `/`）：

   ```powershell
   $u = "<ApiUrl>/api/health"; while ($true) { $c = try { (Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 2).StatusCode } catch { if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { "timeout" } }; "$(Get-Date -Format HH:mm:ss) $c" | Tee-Object -FilePath health.log -Append; Start-Sleep 1 }
   ```

   每秒印一行，例如 `14:03:21 200`。不要關這個視窗。
3. 瀏覽器開 `ApiUrl`，選 `clip1080.mp4`、指定大小 `20` → **上傳並開始**。
4. 網頁上會顯示「工作編號：xxxx」，**先抄下來**。看狀態變成 `encoding` 的時候：
   1. **EC2** → **Instances** → 搜尋 `tc-control` → 勾 Running 的那台。
   2. **Instance state** → **Terminate (delete) instance** → **Terminate (delete)**。**記下時間**。
5. PowerShell 的輸出會從 `200` 變成 `502`、`503` 或 `timeout`，大約 5 到 8 分鐘後變回 `200`（新的控制機開機加安裝）。
6. 控制機掛掉的時候，網頁會顯示「暫時連不上伺服器，繼續重試……」，**不要關掉也不要重新整理**（重新整理後網頁就不知道是哪個工作了）。變回 `200` 後，網頁會自己接著顯示進度，最後出現**下載**。
   - 不小心關掉或重新整理了，就連進**新的** `tc-control` 查，貼上（`<job_id>` 換成步驟 4 抄下來的工作編號）：

     ```bash
     /opt/app/.venv/bin/python /opt/app/scripts/show_job.py <job_id>
     ```

7. 在 PowerShell 按 **Ctrl+C** 停掉。`health.log` 裡第一個不是 200 到最後一個不是 200 的時間差，就是 **API 停機時間**。
8. 也可以挑工作在 `splitting` 或 `merging` 的時候砍，各做一次更好（新的控制機會自己重做卡住的工作）。

### 做完

1. 照[共用任務 6](AWS主控台操作.md#任務-6-改-worker-台數)把 worker 改回 **Desired 0、Min 0、Max 7**。
2. 照[共用任務 8](AWS主控台操作.md#任務-8-把控制機上的檔案拿回筆電)把 `runs` 拿回筆電。（砍過控制機的話，舊控制機的 `~/runs` 已經不見了，所以 (c) 要放最後做，或做 (c) 之前先拿一次。）
3. 把記錄表和 `health.log` 放到群組的共用資料夾。

---

## 任務 A6 畫架構圖

1. 開 https://app.diagrams.net/ → **Create New Diagram** → **Blank Diagram** → **Create**。
2. 左下角 **+ More Shapes** → 勾 **AWS 19**（在 Networking 那一區） → **Apply**。左邊會多出 AWS 的圖示。
3. 照 [infra/compute.yaml](../infra/compute.yaml) 和 README 第二節的流程圖畫，要有：
   - VPC 和兩個 AZ，每個 AZ 一個 public、一個 private subnet。
   - ALB 和 NAT Gateway 在 public subnet；控制機和 worker 在 private subnet。
   - S3、DynamoDB 的 gateway endpoint（標註「不經過 NAT」）；SQS 和 dead-letter queue。
   - 使用者 → ALB → 控制機；使用者直接上傳到 S3（預先簽名網址）。
   - 兩個 Auto Scaling Group 和擴展依據（佇列長度）、CloudWatch。
   - 箭頭上標資料流：上傳、切段、段落訊息、轉好的段、合併、下載。
4. **File** → **Export as** → **PNG** → **Zoom** 選 200% → **Export**。
5. 存到群組的共用資料夾，給 C 放進報告和投影片。
6. 也存一份 `.drawio` 原始檔（**File** → **Save as**），之後才能改。

---

## 任務 A7 報告和簡報

不要等到 12/21 才寫。架構已經定了，不需要實驗數據。

1. **12/17–12/18**（等 stack 建好、等 worker 開機的空檔）：
   - 寫報告第 3 章的架構和雲端技術（英文）：VPC、兩個 AZ、NAT Gateway、gateway endpoint、ALB、兩個 Auto Scaling Group、SQS 和 dead-letter queue、DynamoDB、CloudWatch。[一般版第 1 節](A-雲端部署.md#1-架構長什麼樣子)和 README 第二、五節是中文整理，可以照著改寫。
   - 做自己那幾頁投影片，講稿照 [期末簡報草稿](期末簡報草稿.md)。
2. **12/21**：畫架構圖（[任務 A6](#任務-a6-畫架構圖)）；補實驗 2 的時間軸和結果。
3. **12/21 晚上**：錄自己那段簡報，做法見 [C 的手冊](C-文件與實驗.md#12-錄影和交件)第 12 節。檔名 `2-A.mp4`；demo 是 `5-demo.mp4`。都放到群組的共用資料夾。
4. **12/22 上午**：三個人一起看第一版，自己的段落有問題就重錄，用同樣的檔名蓋掉。**中午前**定稿，B 下午要接。

---

## 每天收工

照[共用任務 11](AWS主控台操作.md#任務-11-每天收工)做。**每天最後一定要做**，不然 NAT Gateway 和 ALB 整晚都在扣預算。

常見問題看[一般版第 10 節](A-雲端部署.md#10-常見問題)。

# C 的手冊：文件與實驗

> 你負責：實驗 1（加速比、自動擴展）和實驗 4（成本），報告大部分章節和全文整合，投影片排版，網站的使用說明，開會拍照，交件。**不用寫程式，也不用剪片。** 要打指令的地方都寫好了，整段複製、貼上就能跑。
>
> 對 AWS 主控台不熟的話，實驗 1 照[詳細版](C-文件與實驗-詳細.md)做：每一步都寫了點哪裡、會看到什麼。
>
> 卡住就在群組問：AWS 主控台和網站問 A，轉檔和演算法問 B。不要自己悶著。錯誤訊息直接貼群組，負責和 AI 對話的人會拿去修，不用先經過 A。

## 目錄

1. [你這兩週要做什麼](#1-你這兩週要做什麼)
2. [Learner Lab 的開和關](#2-learner-lab-的開和關)
3. [實驗 4：成本表（不用開 AWS）](#3-實驗-4成本表不用開-aws)
4. [在自己的帳號建環境](#4-在自己的帳號建環境)
5. [進控制機的終端機](#5-進控制機的終端機)
6. [實驗 1(a)：worker 1 到 5 台的加速比](#6-實驗-1aworker-1-到-5-台的加速比)
7. [實驗 1(b)：自動擴展](#7-實驗-1b自動擴展)
8. [把結果拿回筆電](#8-把結果拿回筆電)
9. [用試算表畫圖](#9-用試算表畫圖)
10. [報告](#10-報告)
11. [使用說明、Mind Map、照片](#11-使用說明mind-map照片)
12. [錄影和交件](#12-錄影和交件)

## 1. 你這兩週要做什麼

| 日期 | 做什麼 | 這一天結束要有 |
| --- | --- | --- |
| 12/15–12/16 | 寫 Motivation；查 Related Work 的工具和論文、開始做比較表；查實驗 4 要用的價格 | Motivation 初稿、比較表的欄位和列 |
| 12/17–12/18 | 實驗 4 成本表；Mind Map；網站一上線就去用，問題貼群組；用壓測腳本試跑一次（第 6 節的步驟 1–4）；寫使用說明 | 成本表、Mind Map、試跑成功 |
| 12/19–12/20 | 實驗 1(a)、1(b)，畫圖；A 錄 demo 時在旁邊對腳本 | 加速比圖、自動擴展圖 |
| 12/21 | Related Work 定稿；寫應用介紹、實驗 1 和 4；整合「最花時間的部分」；整合報告和投影片（A、B 不用數據的章節 12/18 前就會先給你）；**晚上錄自己的兩段簡報**（第 12 節） | 英文報告和投影片初稿；三個人的簡報第一版 |
| 12/22 | 上午一起看簡報第一版、重錄有問題的段落；報告轉 PDF、檢查格式；寫個人報告 | 簡報各段定稿交給 B、報告 PDF 定稿 |
| 12/23 | **中午前**上傳 YouTube、填表單、交 zip；確認自己帳號的資源都刪了 | 全部交出去 |
| 12/24–12/28 | 互評 5 組 | |

## 2. Learner Lab 的開和關

- **開**：AWS Academy → 課程 → Modules → Launch AWS Academy Learner Lab → **Start Lab**。左上角的圓點變綠色後，按 **AWS**，會開新分頁進到 AWS 主控台。
- **Region**：主控台右上角要是 **N. Virginia（us-east-1）**，不是的話點它切換。
- **預算**：Learner Lab 頁面上方有「Used $x of $y」。這個數字 8 到 12 小時才更新一次，不是即時的。
- **關**：用完按 **End Lab**。但 End Lab 不會刪東西，NAT Gateway 和 ALB 會繼續扣錢，所以如果你建了環境，要先照第 4 節最後的步驟刪掉。

## 3. 實驗 4：成本表（不用開 AWS）

目標：算出「雲端轉 1 分鐘影片要花多少錢」，並和其他做法比較。

**先查價格**。全部用 **us-east-1、On-Demand**，記下查的日期：

| 項目 | 去哪查 | 記下什麼 |
| --- | --- | --- |
| EC2 c5.large、m5.large、t3.large | https://aws.amazon.com/ec2/pricing/on-demand/ | 每小時多少 |
| NAT Gateway | https://aws.amazon.com/vpc/pricing/ | 每小時多少、每 GB 處理費 |
| ALB | https://aws.amazon.com/elasticloadbalancing/pricing/ | 每小時多少（LCU 很少，可以忽略並註明） |
| S3 | https://aws.amazon.com/s3/pricing/ | 每 GB 每月儲存、每 1000 次 PUT／GET |
| 資料傳出網路 | 同 EC2 價格頁的 Data Transfer | 每 GB（使用者下載成品） |
| SQS、DynamoDB | https://aws.amazon.com/sqs/pricing/ 、https://aws.amazon.com/dynamodb/pricing/ | 很便宜，算出來接近 0 也照寫 |
| MediaConvert | https://aws.amazon.com/mediaconvert/pricing/ | 每分鐘輸出多少錢（1080p、Basic tier） |
| Lambda | https://aws.amazon.com/lambda/pricing/ | 每 GB-秒（選配） |

也可以用 AWS Pricing Calculator（https://calculator.aws/）驗算。

**成本表**（Google 試算表開一個分頁）：

| 欄位 | 怎麼算 |
| --- | --- |
| 方案 | 例：worker 1 台、worker 3 台、worker 5 台、MediaConvert |
| 轉完一批要多久（小時） | 實驗 1 量到的總時間 ÷ 3600（12/20 前先空著） |
| worker 費用 | 台數 × 每小時價格 × 時間 |
| 固定費用 | （2 × NAT 每小時 + ALB 每小時 + 控制機 1 台）× 時間 |
| 總費用 | worker 費用 + 固定費用 |
| 每分鐘影片成本 | 總費用 ÷ 這批影片的總分鐘數 |

再加兩個小表：

1. **gateway endpoint 省多少**：一支 1 分鐘 1080p 在 S3 上下傳的總量，大約是「原檔 + 段落 + 轉好的段落 + 成品」，請 B 給你實際的 MB 數。省下的錢 = 總 GB × NAT 每 GB 處理費。這是我們架構最能講的省錢設計。
2. **每月估計**：假設社團每月轉 10 小時影片，各方案一個月要多少錢；再和 MediaConvert 比。

報告要註明：Learner Lab 不能用 MediaConvert，那一列是照價目表算的。

## 4. 在自己的帳號建環境

每個人的 Learner Lab 是不同的帳號。實驗 1 在**你自己的帳號**跑：實驗 1(a) 要把 worker 固定台數，和 A、B 的實驗放在同一套環境會互相干擾，各用各的帳號，三個人的實驗才能同時跑。A 在自己的帳號確認整套能跑之後（大約 12/17），照這樣建：

1. 下載範本：GitHub repo 首頁 → 綠色 **Code** → **Download ZIP**，解壓縮，範本在 `infra/` 資料夾。
2. AWS 主控台上方搜尋 **CloudFormation** → **Create stack** → **With new resources (standard)**。
3. **Upload a template file** → 選 `infra/storage.yaml` → Next。
4. Stack name 填 `tc-storage` → Next → Next → 最後一頁按 **Submit**。等狀態變成 `CREATE_COMPLETE`（1 到 2 分鐘）。
5. 再建一次，這次選 `infra/compute.yaml`，Stack name 填 `tc-compute`。這個比較久，大約 5 到 10 分鐘。
6. 建好後點 `tc-compute` → **Outputs** 分頁，記下 `ApiUrl`。用瀏覽器開這個網址，看得到上傳網頁就成功了。

**用完要刪**（每天結束都要做）：CloudFormation → 勾 `tc-compute` → **Delete**。等它消失，再到 EC2 → Instances 確認沒有 Running 的機器。`tc-storage` 不用刪，不用不收錢。

## 5. 進控制機的終端機

壓測要在控制機上跑：在 AWS 裡面上傳影片很快，在家裡用筆電傳會很慢。

1. 主控台搜尋 **EC2** → 左邊 **Instances**。
2. 勾 Name 是 `tc-control` 的那台 → 右上 **Connect** → 選 **Session Manager** 分頁 → **Connect**。會開一個黑色的終端機分頁。
3. 先貼這兩行（每次連進去都要）：

   ```bash
   sudo -i
   tmux new -A -s lt
   ```

   `tmux` 的好處：瀏覽器分頁不小心關掉，壓測也不會停。重新連進來時，再貼一次上面兩行，就會回到原本的畫面。

4. **第一次**連進去時，下載測試影片（大約 5 分鐘）：

   ```bash
   bash /opt/app/scripts/get_videos.sh
   ```

   最後一行看到 `好了：/root/videos/clip1080.mp4（…M）` 就好了。

**貼上的方法**：Session Manager 的終端機裡，Windows 用 **Ctrl+Shift+V** 或按右鍵貼上。

## 6. 實驗 1(a)：worker 1 到 5 台的加速比

**要量什麼**：同樣的工作量，worker 1、2、3、4、5 台各跑一次，看總時間怎麼變。理想情況是 2 台快 2 倍、5 台快 5 倍，實際上會差一點（切段和合併只能單機做）。

**工作量**：先用 10 支 1 分鐘 1080p、每支指定 20 MB。B 量完單機時間後可能會改，以群組裡講的為準。

**每一輪的步驟**（N 從 5 開始往下做，因為 5 台最快跑完，可以先確認流程沒問題）：

1. **改 worker 台數**：主控台 → EC2 → 左邊最下面 **Auto Scaling Groups** → 點名稱裡有 `WorkerGroup` 的那個 → **Group details** 旁邊的 **Edit**。
   - **Desired capacity**、**Min desired capacity**、**Max desired capacity** 三個都填 N → **Update**。
   - 三個都填一樣，自動擴展就不會去改它。
2. **等機器好**：EC2 → Instances，搜尋 `tc-worker`。等到剛好 N 台是 **Running**、而且 Status check 是 **2/2 checks passed**，**再多等 2 分鐘**（機器開機後還要安裝 ffmpeg）。台數變少時，多的會自己變成 Terminated，不用管。
3. **跑壓測**：回到控制機的終端機，貼上（把兩個 `N` 改成這一輪的台數）：

   ```bash
   cd /opt/app
   python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 \
     --jobs 10 --target-mb 20 --label workers=N --out ~/runs/wN
   ```

   畫面會每 5 秒印一行進度。跑完最後會印出「總時間」。
4. **記下來**：每輪跑完，總時間會自動加進 `~/runs/summary.csv`。也在自己的筆記抄一份：N、總時間、開始時間。
5. 換下一個 N，回到步驟 1。

**全部做完**：worker 群組改回 **Desired 0、Min 0、Max 5**。

**第一次（12/18）先試跑**：`--jobs 2`、N 用目前的台數，確認會跑完、`summary.csv` 有東西，再跟群組回報每支大概多久，大家一起決定正式的工作量。1 台跑 10 支可能要將近 1 小時，要先估好時間和預算。

**出問題時**

| 畫面 | 怎麼辦 |
| --- | --- |
| `失敗：... Connection refused` | 控制機的 API 沒在跑。照 [AWS 主控台操作](AWS主控台操作.md#任務-12-出錯時抓錯誤訊息)任務 12 抓錯誤訊息，貼到群組 |
| 進度一直停在 `queued` 或 `splitting` | 控制機的切段有問題，同上抓錯誤訊息貼到群組 |
| 進度一直停在 `encoding`，`segments_done` 不動 | worker 沒在跑或還沒裝好（從 0 台開始要等約 8 分鐘）；還是不動就截 EC2 Instances 的畫面貼到群組 |
| 有工作是 `failed` | 把 `~/runs/wN/jobs.csv` 最後一欄的錯誤訊息貼到群組 |

## 7. 實驗 1(b)：自動擴展

**要量什麼**：工作一支一支持續進來時，worker 會不會自己加上去、做完會不會自己關掉。

1. worker 群組設成 **Desired 0、Min 0、Max 5**（第 6 節步驟 1 的方法），等 worker 都關掉。
2. 記下開始時間，然後貼上：

   ```bash
   cd /opt/app
   python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 \
     --jobs 20 --interval 30 --target-mb 20 --label autoscale --out ~/runs/autoscale
   ```

   `--interval 30` 是每 30 秒送一支新的。
3. 跑的時候開 CloudWatch → **Dashboards** → `tc`，看佇列長度和 worker 台數。**每 5 分鐘截一次圖**，報告和簡報要用。
4. 壓測跑完，**再等 10 分鐘**，看 worker 自動關回 0 台。
5. 匯出這段時間的數據（`120` 是往回抓幾分鐘，抓得比整個實驗長一點）：

   ```bash
   bash /opt/app/scripts/export_metrics.sh 120 ~/runs/autoscale
   ```

   會產生 `~/runs/autoscale/metrics.csv`：每分鐘一列，有佇列長度、轉檔中的段落、worker 台數，時間已經換成台灣時間。

## 8. 把結果拿回筆電

**少的話直接複製**：在控制機的終端機貼

```bash
cat ~/runs/summary.csv
```

用滑鼠選起來複製，貼到試算表。貼上後如果全擠在同一欄，選那一欄 → 資料 → 將文字分隔成不同欄 → 分隔符號選逗號。

**檔案多的話上傳到 S3 再下載**：

```bash
set -a; source /etc/transcode.env; set +a
aws s3 cp ~/runs "s3://$OUT_BUCKET/results/" --recursive
```

然後主控台 → **S3** → 名稱有 `outbucket` 的那個 → `results/` → 勾檔案 → **Download**。這個 bucket 7 天後會自動刪檔，下載完自己留一份到 Google 雲端硬碟。

## 9. 用試算表畫圖

用 Google 試算表（檔案 → 匯入 → 上傳 CSV），三個人都看得到。

**加速比**（實驗 1(a)）：

| | A 欄 | B 欄 | C 欄 | D 欄 | E 欄 |
| --- | --- | --- | --- | --- | --- |
| 第 1 列 | worker 台數 | 總時間（秒） | 加速比 | 理想 | 平行效率 |
| 第 2 列 | 1 | （1 台的總時間） | `=$B$2/B2` | `=A2` | `=C2/A2` |
| 第 3 列 | 2 | … | `=$B$2/B3` | `=A3` | `=C3/A3` |

一直填到 5 台。然後：

1. 選 A、C、D 三欄 → **插入 → 圖表** → 圖表類型選**折線圖**。
2. X 軸是 worker 台數，兩條線是「加速比」和「理想」。理想線是一條斜直線，實際的會在它下面。
3. 平行效率另外畫一張長條圖：1 台是 100%，台數越多會越低。

**報告要解釋**：為什麼沒有到理想值（切段和合併只能單機做；上傳下載的時間；SQS 數據延遲），最多到 5 台是 Learner Lab 的限制（SCP 不准 Auto Scaling 群組的 Max 超過 5）。

**自動擴展**（實驗 1(b)）：把 `metrics.csv` 匯入，選 time_taiwan、queue、workers 三欄 → 折線圖。worker 台數最好用右邊的第二個 Y 軸（圖表編輯器 → 自訂 → 數列 → 選 workers → 軸：右軸）。在圖上標出：第一支工作進來的時間、worker 開始增加的時間（中間的延遲要寫進報告）、最後一支做完的時間、worker 關回 0 的時間。

## 10. 報告

範本：[`docs/course/Group Final Proejct Report_StudentID.docx`](<course/Group Final Proejct Report_StudentID.docx>)。**英文**，A4、12 號字、單行間距，主報告**至少 5 頁**。小組報告**不放**個人心得和貢獻比例（那是每個人自己交的個人報告）。

可以先用中文寫好，再翻成英文。翻譯可以用工具，但數字、專有名詞（Auto Scaling Group、SQS、NAT Gateway、VMAF）要和 README 一致。

| 章節 | 誰寫 | 你要寫什麼 |
| --- | --- | --- |
| 1 Motivation and Objectives | **你** | 動機：社員在筆電上燒 karaoke 特效字幕很慢，轉檔時 CPU 吃滿，電腦沒辦法做別的事。目標：網頁上傳 → 指定大小 → 雲端平行轉檔 → 下載；指定大小在平行時也要準。半頁到一頁 |
| 2 Related Work／Market Survey | **你**，技術細節問 B | 比較表，見下面。每個工具一段：它怎麼做、限制是什麼。引用的東西都要自己點進去確認過 |
| 3 Solution Overview | A 寫架構和雲端技術，**你**寫應用介紹 | 應用介紹從使用說明改：使用者看到什麼畫面、三種任務、流程。放網頁截圖 |
| 4 Outcomes／Performance Evaluation | 誰做的實驗誰寫 | **你**寫實驗 1 和 4：設定（台數、工作量、機型）、量了什麼、圖、結果、為什麼是這樣。再放功能截圖 |
| 5 Mind Map | **你** | 見第 11 節 |
| 6 The most time-consuming part | 每人一段，**你**整合 | 收三個人的段落，統一語氣：遇到什麼問題、怎麼解決、以後可以怎麼改進 |
| 7 Team Interaction Photos | **你** | 每次開會的照片，加日期說明 |

**第 6 章「以後可以怎麼改進」可以寫的點**（已經知道的限制；做完實驗找到別的瓶頸再補）：

- **從 Google 雲端硬碟匯入、匯出**：社員的影片常常已經在雲端硬碟裡。完整版要 Google 登入（OAuth），登入又一定要 HTTPS，時間不夠沒做。
- **HTTPS**：ALB 現在只收 HTTP。正式上線要在前面加 CloudFront，或用自己的網域申請憑證。
- **最多 5 台 worker**：Learner Lab 的 SCP 不准 Auto Scaling 群組的 Max 超過 5（12/19 部署時實測）。用實驗 1 量到的平行效率，推估台數更多時的加速比。
- **切段和合併只在一台機器上做**：這是加速比的上限（Amdahl 定律），實驗 1 可以量出它佔總時間多少。可以改成 worker 直接讀原片的某一段，不用先切好。
- **擴展慢半拍**：SQS 的數據每分鐘才更新，新機器開機加安裝 ffmpeg 還要幾分鐘。可以先做好裝好軟體的 AMI，或平常保留一台 worker 待命（但要多花錢）。
- **權限**：Learner Lab 不能自己建 IAM role，所有機器都用 `LabInstanceProfile`。正式環境會給控制機和 worker 各一個最小權限的 role，例如 worker 只能讀寫 `jobs/` 底下的檔案。

**Related Work 比較表**（欄可以再加）：

| | 類型 | 平行／分散 | 指定大小 | 燒 ASS 特效字幕 | 自動擴展 | 費用 |
| --- | --- | --- | --- | --- | --- | --- |
| 小丸工具箱 | 單機軟體 | | | | | |
| HandBrake | 單機軟體 | | | | | |
| AWS Elemental MediaConvert | 雲端服務 | | | | | |
| Netflix 依鏡頭切段編碼 | 業界做法 | | | | | |
| ExCamera（NSDI 2017） | 論文 | | | | | |
| fftoolbox（我們之前的工具） | 單機軟體 | | | | | |
| **本專案** | 雲端 | ✓ | ✓ | ✓ | ✓ | |

每一格都要有根據，查不到就寫「未提供」，不要猜。

**12/21 整合時檢查**

- [ ] 七個章節都有，標題和範本一致
- [ ] 每張圖都有編號、標題，內文有提到（「如 Figure 3 所示」）
- [ ] 數字和投影片、影片裡講的一樣
- [ ] 12 號字、單行間距、主報告至少 5 頁
- [ ] 沒有個人心得和貢獻比例
- [ ] Solution Overview 或 Project Outcomes 有一句寫清楚程式是 AI（Claude）寫的、組員負責什麼（見 README 第七節）
- [ ] 另存成 PDF，打開檢查一遍排版

**投影片**：每個人做自己講的那幾頁，你統一字型、顏色、頁碼。內容順序照 README 第零節：Motivation and Objectives → Related Work → Solution Overview → Project Outcomes。投影片也要英文。

## 11. 使用說明、Mind Map、照片

**使用說明**（給社團同仁看的，中文就好）。網站一上線就照著用一遍，邊用邊寫：

1. 網址和打開後的畫面（截圖）
2. 三種任務各適合什麼情況：一般轉檔、燒錄字幕、只轉音訊
3. 燒字幕要準備什麼：`.ass` 檔、字型檔；網頁提醒缺字型時怎麼辦
4. 指定大小怎麼填（例如 Discord 上傳上限）
5. 要等多久、怎麼看進度
6. 下載連結 1 小時內有效：轉好就下載。網頁關掉或過期後，網頁上沒辦法再拿到，要重新轉
7. 常見問題：你自己用的時候卡住的地方

用的時候覺得怪的地方（按鈕看不懂、錯誤訊息看不懂、等很久沒反應），都記下來貼到群組。這也是測試。

**Mind Map**：我們換過題目，所以**一定要畫**，不能照抄提案。用 draw.io、XMind 或 Miro 都可以。

- 中心：Cloud Parallel Video Transcoding Toolbox
- 主分支：Motivation、Architecture（VPC、ALB、Auto Scaling、SQS、S3、DynamoDB）、Algorithm（target size、bit allocation）、Features（三種任務）、Experiments（1–4）、Changes from proposal（原本是社團網站，為什麼換）
- 匯出成 PNG 放進報告和投影片。

**照片**：每次開會（包含線上）都拍一張或截圖，存到共用的雲端資料夾，檔名寫日期。

## 12. 錄影和交件

**12/19–12/20 錄 demo**：A 操作、錄螢幕，你照 README 第六節的表格對：每一段畫面都有錄到嗎？時間有沒有超過 5 分鐘？有沒有出現不能公開的東西（AWS 帳號資訊、Learner Lab 的金鑰）？

**12/21 晚上各自錄簡報**（你負責提醒和收檔案）

每個人錄自己那幾頁，錄不好自己重錄，不用等別人。

1. **誰錄哪段**（順序照 [期末簡報草稿](期末簡報草稿.md)）：

   | 檔名 | 誰 | 內容 |
   | --- | --- | --- |
   | `1-C.mp4` | 你 | 動機、相關研究 |
   | `2-A.mp4` | A | 架構、雲端技術、容錯 |
   | `3-B.mp4` | B | 演算法、實驗 3 |
   | `4-C.mp4` | 你 | 實驗 1、成本、結論 |
   | `5-demo.mp4` | A | demo（12/19–12/20 錄好的） |

2. **怎麼錄**：自己開一場 Google Meet（只有自己），分享投影片的視窗，按**錄影**；或用 OBS。三個人開不開鏡頭要一致。**不能用 AI 配音**。
3. **錄之前**：關掉電腦和手機的通知；用耳機麥克風，在安靜的地方；投影片切到全螢幕。
4. **錄的時候**：按下錄影後**等 3 秒**再開始講，講完**停 3 秒**再停止錄影。B 接的時候會把頭尾切掉。講錯了不用停，回到那一頁開頭重講一次，最後再整段重錄，或請 B 切掉。
5. 錄好後自己從頭看一次，再照上面的檔名放到群組的共用資料夾。

**12/22 上午一起看第一版**

1. 三個人開 Google Meet，依檔名順序播一次。
2. 有問題的段落（講錯、聲音太小、投影片沒切到）由那個人重錄，**用同樣的檔名蓋掉**。
3. **中午前**定稿，在群組跟 B 說可以接了。B 下午接成 15 分鐘的影片。

**12/23 交件**（越早越好，**中午前**上傳 YouTube）

1. **YouTube**：上傳 B 接好的影片。標題例如 `Cloud Computing Final Project - Cloud Parallel Video Transcoding Toolbox`。公開或不公開照助教的回覆（README 第一節「日期」有寫要問）。
2. 用**沒有登入**的瀏覽器（無痕視窗）開影片連結，確認看得到、有聲音、長度大約 15 分鐘。
3. **Google 表單**：https://forms.gle/dRLepf1UMhwYW93PA ，填 YouTube 連結。
4. **zip**：英文投影片 + 報告 PDF 壓成一個 zip，上傳到 eeclass 的「Final Project Upload」。
5. 在群組提醒大家：**每個人**要自己交個人報告（eeclass「Individual Report」，檔名「學號_姓名」）。
6. 全部 **23:30 截止，不能遲交**。

**12/24–12/28 互評**：助教 12/24 會在小組討論區貼出要評的 5 組。每個人都要評，沒評的人扣 10 分。

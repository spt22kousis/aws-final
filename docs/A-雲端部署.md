# A 的手冊：雲端部署

> 你負責：在 Learner Lab 建環境、確認每一段有通、把錯誤貼回來修；確認自動擴展和儀表板；實驗 2（故障恢復）；畫正式架構圖；每天收工刪 compute stack。
>
> 對 AWS 主控台不熟的話，看[詳細版](A-雲端部署-詳細.md)：每一步都寫了點哪裡、會看到什麼。
>
> **程式和範本都寫好了**（`app/`、`infra/`、`deploy/`），本機用模擬的 AWS 測過整條流程。但還沒在真的 Learner Lab 上跑過，第一次部署一定會遇到本機測不到的問題。遇到就照第 5 節把錯誤貼回來，修好再繼續。

## 目錄

1. [架構長什麼樣子](#1-架構長什麼樣子)
2. [先知道的 Learner Lab 限制](#2-先知道的-learner-lab-限制)
3. [建環境](#3-建環境)
4. [確認每一段有通](#4-確認每一段有通)
5. [出錯時怎麼回報、怎麼更新程式](#5-出錯時怎麼回報怎麼更新程式)
6. [自動擴展和儀表板](#6-自動擴展和儀表板)
7. [實驗 2：故障恢復](#7-實驗-2故障恢復)
8. [每天收工](#8-每天收工)
9. [正式架構圖](#9-正式架構圖)
10. [常見問題](#10-常見問題)
11. [報告和簡報](#11-報告和簡報)

## 1. 架構長什麼樣子

兩個 stack，範本在 [infra/](../infra/)：

| stack | 範本 | 內容 | 多久刪一次 |
| --- | --- | --- | --- |
| `tc-storage` | `storage.yaml` | 原檔和成品兩個 S3 bucket、DynamoDB 表格、SQS 佇列和 dead-letter queue | 幾乎不刪。不用不收錢，刪了資料也會不見 |
| `tc-compute` | `compute.yaml` | VPC（兩個 AZ、public／private subnet）、兩個 NAT Gateway、S3 和 DynamoDB 的 gateway endpoint、三個 security group、ALB、控制機和 worker 兩個 Auto Scaling Group、擴展規則和警報、CloudWatch 儀表板 `tc` | **每天收工刪**，隔天再建 |

機器開機時，user data 會把 repo clone 到 `/opt/app`，再跑 [deploy/bootstrap.sh](../deploy/bootstrap.sh)：裝 ffmpeg、uv、Python 3.13、fftoolbox，然後用 systemd 啟動程式。

| 機器 | 跑什麼 | systemd 服務名稱 |
| --- | --- | --- |
| 控制機 `tc-control`（固定 1 台） | API 和網頁（port 8000，ALB 後面）、控制迴圈（切段、分配、合併） | `api`、`control` |
| worker `tc-worker`（0 到 5 台） | 從 SQS 拿段落轉檔 | `worker` |

## 2. 先知道的 Learner Lab 限制

- **不能自己建 IAM role**。範本裡的機器都掛 `LabInstanceProfile`，它有 S3、SQS、DynamoDB、CloudWatch、Session Manager 的權限。
- **Region 用 us-east-1**（主控台右上角 N. Virginia）。
- **EC2 同時最多 9 台**，超過 20 台帳號會被停用。範本裡 worker 最多 5 台、控制機 1 台。worker 群組的 Max 設超過 5 會被 Learner Lab 的 SCP 擋（建 stack 時出現 `explicit deny in a service control policy`），**不要改大**。
- 機器在 private subnet，不開 SSH。要進去就用 EC2 主控台的 **Connect → Session Manager**。
- NAT Gateway 和 ALB **不用也照時數算錢**，每天收工要刪 `tc-compute`（第 8 節）。

## 3. 建環境

**第一次建的時候開 Google Meet 分享畫面**。負責和 AI 對話的人一定要在，錯誤當場貼給 AI，不用來回轉；B、C 有空就一起看，之後他們在自己的帳號建環境時才看過一次。

1. 下載範本：GitHub repo 首頁 → 綠色 **Code** → **Download ZIP**，解壓縮。
2. AWS 主控台 → **CloudFormation** → **Create stack** → **With new resources (standard)** → **Upload a template file** → 選 `infra/storage.yaml` → Next。
3. Stack name 填 **`tc-storage`** → Next → Next → **Submit**。等 `CREATE_COMPLETE`（1 到 2 分鐘）。
4. 再建一次，選 `infra/compute.yaml`，Stack name 填 **`tc-compute`**。參數頁全部用預設值：

   | 參數 | 預設 | 什麼時候改 |
   | --- | --- | --- |
   | `InstanceType` | c5.large | c5 開不了才改 m5.large，並在群組講（實驗數據要註明機型） |
   | `Preset` | medium | B 量完單機時間後決定 |
   | `GitRef` | main | 不用改 |
   | `UbuntuAmi` | Ubuntu 24.04 的公開參數 | 建立失敗、說讀不到這個參數才改（見第 10 節） |

5. `tc-compute` 大約 5 到 10 分鐘。`CREATE_COMPLETE` 之後，**Outputs** 分頁有：
   - `ApiUrl`：網頁網址，也是壓測腳本的 `--api`。
   - `DashboardUrl`：CloudWatch 儀表板。
6. 機器開好之後還要 **3 到 5 分鐘**安裝（ffmpeg、Python），網頁才會通。

## 4. 確認每一段有通

照順序做，哪一步不對就停下來，照第 5 節回報。

**① 控制機裝好了嗎**

EC2 → Instances → 勾 `tc-control` → **Connect** → **Session Manager** → **Connect**，貼上：

```bash
sudo -i
tail -5 /var/log/cloud-init-output.log
systemctl is-active api control
```

- 第一行最後要看到 `bootstrap control 完成`。
- 第二行要是兩個 `active`。

**② ALB 通了嗎**

EC2 → **Target Groups** → 點 tc-compute 開頭的那個 → **Targets** 分頁，控制機要是 **healthy**。然後瀏覽器開 `ApiUrl`，看得到上傳網頁。

**③ 送一支工作**（在控制機的終端機）

```bash
bash /opt/app/scripts/get_videos.sh      # 下載 Big Buck Bunny，剪出 ~/videos/clip1080.mp4，約 5 分鐘
cd /opt/app
python3 scripts/loadtest.py --api http://localhost:8000 --video ~/videos/clip1080.mp4 --jobs 1 --target-mb 20 --out ~/runs/try
```

- 一開始 worker 是 0 台，會停在 `encoding` 一陣子：佇列有東西後，擴展警報大約 1 到 3 分鐘才會觸發，worker 開機加安裝還要 3 到 5 分鐘。**第一次大約要等 8 分鐘**，這是正常的。
- 等的時候到 EC2 → Instances 看，會出現 `tc-worker`。
- 最後看到「完成 1 支、失敗 0 支」和大小誤差就成功了。

**④ 用網頁試一次**

瀏覽器開 `ApiUrl`，選一支小影片、指定大小 → 上傳並開始 → 等到出現「下載」→ 下載下來能播。

**⑤ worker 有沒有自己關掉**

工作都做完後，大約 5 到 10 分鐘，EC2 裡的 `tc-worker` 會自己變成 terminated。

全部通了就在群組說一聲，B 和 C 就可以在自己的帳號照做。

## 5. 出錯時怎麼回報、怎麼更新程式

**貼到群組的東西**（越完整越快修好）：

1. 你在做哪一步（例如「第 4 節 ③，停在 splitting」）。
2. 錯誤訊息，用下面的指令抓：

   ```bash
   sudo tail -40 /var/log/cloud-init-output.log     # 開機安裝失敗時
   sudo journalctl -u control -n 60 --no-pager      # 控制機：切段、分配、合併
   sudo journalctl -u api -n 60 --no-pager          # 控制機：網頁和 API
   sudo journalctl -u worker -n 60 --no-pager       # worker：轉檔（要連進 worker）
   ```

3. CloudFormation 建立失敗的話：stack → **Events** 分頁，第一個紅色的 `CREATE_FAILED` 那一列的 Status reason。

**錯誤訊息裡不要有**：Learner Lab 的 AWS Details 金鑰（`aws_access_key_id` 那些）。上面這些 log 不會有金鑰，可以直接貼。

**修好之後怎麼更新**（程式推上 GitHub 之後）：

- 控制機：`cd /opt/app && sudo git pull && sudo systemctl restart api control`
- worker：最簡單是直接 Terminate，Auto Scaling 會開新的（新機器會 clone 最新的程式）。
- 範本改了：CloudFormation → `tc-compute` → **Update** → Replace current template → 上傳新的 `compute.yaml`。或者直接刪掉重建。

## 6. 自動擴展和儀表板

**規則**（寫在 `compute.yaml`）：

- 佇列裡有段落在等（`ApproximateNumberOfMessagesVisible ≥ 1`）：加 worker。等的段落越多加越多：1–10 段加 1 台，11–30 段加 2 台，更多加 4 台。最多 5 台。
- 佇列空了，而且沒有段落在轉（等待 + 轉檔中 = 0）**連續 5 分鐘**：worker 設成 0 台。這樣不會砍到正在轉的 worker。
- SQS 的數據每分鐘才更新一次，還會延遲 1 到幾分鐘，所以加機器一定慢半拍。報告照實寫，這也是實驗 1(b) 要觀察的。

**確認方法**：在控制機跑 `python3 scripts/loadtest.py ... --jobs 10`，開儀表板（Outputs 的 `DashboardUrl`）看：

| 圖 | 應該看到 |
| --- | --- |
| Queue | 一開始衝高，worker 加上去後下降 |
| Workers in service | 一台台加上去，做完幾分鐘後回到 0 |
| Worker CPU % | 接近 100%（轉檔本來就吃滿 CPU） |
| Seconds per segment | probe 很短、encode 比較長 |
| Failed segments | 一直是 0 |
| API: healthy control machines | 一直是 1 |

**實驗 1(a) 要固定台數**：C 會在主控台把 worker 群組的 Min、Max、Desired 都設成 N，擴展規則就動不到它。做完要改回 Min 0、Max 5、Desired 0。

## 7. 實驗 2：故障恢復

**時間不夠的話，(a) 和 (b) 一定要做**：老師舉的 Failover 範例就是關掉一個 AZ。(c) 可以砍。

每個情境都先開壓測（例如 `--jobs 6`），轉到一半再製造故障。壓測腳本的 `jobs.csv` 會記下每支工作有沒有完成、花多久；跟同樣工作量、沒有故障的那一次比，就知道多花多少時間。每個情境都要記下時間軸：故障時間、偵測到的時間、恢復的時間、工作完成的時間。

**(a) 砍一台 worker**

1. 壓測開始後，等儀表板上「in flight」（轉檔中的段落）大於 0。
2. EC2 → Instances → 勾一台 `tc-worker` → Instance state → **Terminate**。記下時間。
3. 預期：那台轉到一半的段落，最多 3 分鐘後回到佇列，被別台接走；Auto Scaling 會補一台新的。
4. 確認：全部工作完成、`segments_done == segments_total`、成品能播。

**(b) 拿掉一個 AZ**

AWS 不能真的關掉一個 AZ，用「把那個 AZ 拿掉」來模擬：

1. Auto Scaling Groups → worker 群組 → **Edit** → Network，把 `tc-private-a` 移除 → Update。
2. Auto Scaling 會把 AZ-a 的 worker 終止，在 AZ-b 開新的。控制機的群組也可以照做一次。
3. 記下時間軸，做完把 subnet 加回去。

**(c) 砍控制機**

1. 在筆電開 Git Bash，每秒打一次健康檢查，記下 API 停了多久：

   ```bash
   while true; do printf '%s ' "$(date +%T)"; curl -s -o /dev/null -w '%{http_code}\n' --max-time 2 <ApiUrl>/api/health; sleep 1; done | tee health.log
   ```

2. 用網頁或另一台機器送工作。挑工作正在 `splitting` 或 `merging` 的時候，Terminate `tc-control`。
3. `health.log` 裡從 200 變成 502／503、再變回 200 的時間，就是 API 停機的時間。新控制機開機加安裝大約 5 分鐘。
4. 確認卡住的工作在新控制機上線後有被接手完成（控制迴圈開機後會自己重做卡在 `splitting`、`merging` 的工作）。

注意：壓測腳本如果在控制機上跑，砍控制機時它也會死掉。(c) 要在筆電上用網頁送工作，或在一台 worker 上跑壓測（`--api` 用 ALB 網址）。

## 8. 每天收工

1. CloudFormation → `tc-compute` → **Delete**。NAT、ALB、EC2 會一起刪掉。
2. 等它消失（約 5 分鐘），EC2 → Instances 確認沒有 Running 的機器；VPC → NAT gateways 確認都是 Deleted。
3. `tc-storage` 留著。
4. Learner Lab 按 **End Lab**。

刪除失敗的話，看 Events 分頁的錯誤訊息。多半是有手動建的東西還掛在 VPC 上，把它刪掉再刪一次。

## 9. 正式架構圖

12/21 用 draw.io（https://app.diagrams.net/）畫，圖示用 AWS 官方的（draw.io 左下角 More Shapes → 勾 AWS 19）。照 [infra/compute.yaml](../infra/compute.yaml) 和 README 第二節的流程圖畫，要有：

- VPC 和兩個 AZ，每個 AZ 一個 public、一個 private subnet。
- ALB 和 NAT Gateway 在 public subnet；控制機和 worker 在 private subnet。
- S3、DynamoDB 的 gateway endpoint（標註「不經過 NAT」）；SQS 和 dead-letter queue。
- 使用者 → ALB → 控制機；使用者直接上傳到 S3（預先簽名網址）。
- 兩個 Auto Scaling Group 和擴展依據（佇列長度）、CloudWatch。
- 箭頭上標資料流：上傳、切段、段落訊息、轉好的段、合併、下載。

匯出 PNG 放進報告和投影片。

## 10. 常見問題

| 狀況 | 原因和處理 |
| --- | --- |
| `tc-compute` 建立失敗，說找不到 export `tc-in-bucket` | 還沒建 `tc-storage`，或名字打錯 |
| 建立失敗，說讀不到 `/aws/service/canonical/...` | Learner Lab 不讓讀這個參數。把範本裡 `UbuntuAmi` 的 Type 改成 `AWS::EC2::Image::Id`、Default 刪掉，建立時貼上 EC2 → Launch instance 頁面上 Ubuntu 24.04 的 AMI ID |
| 建立失敗，跟 IAM 或 `LabInstanceProfile` 有關 | 把 Events 的錯誤訊息貼回來 |
| 控制機一直被換掉 | ALB 健康檢查一直失敗。看 `cloud-init-output.log` 有沒有裝完、`journalctl -u api` |
| 網頁上傳時出現「上傳失敗（HTTP 403）」 | 把瀏覽器 F12 → Console 的錯誤和 `journalctl -u api` 貼回來 |
| 工作一直停在 `encoding`，沒有 worker | 等 8 分鐘。還是沒有的話：CloudWatch → Alarms，看 `tc-compute-backlog` 有沒有變成 In alarm；Auto Scaling Groups → worker → Activity 分頁看有沒有錯誤 |
| 工作變成 `failed` | 網頁或 `jobs.csv` 有錯誤訊息；再抓那台 worker 的 `journalctl -u worker` 一起貼 |

## 11. 報告和簡報

- **12/17–12/18**：等 stack 建好、等 worker 開機的空檔，先寫報告第 3 章的架構和雲端技術（英文）和自己的投影片。架構已經定了，不用等數據。
- **12/21**：畫架構圖（第 9 節）；補實驗 2 的時間軸和結果。
- **12/21 晚上**：錄自己那段簡報（做法見 [C 的手冊](C-文件與實驗.md#12-錄影和交件)第 12 節），檔名 `2-A.mp4`；demo 是 `5-demo.mp4`。都放到群組的共用資料夾。
- **12/22 上午**：三個人一起看第一版，有問題的段落重錄，**中午前**把最後的檔案給 B。

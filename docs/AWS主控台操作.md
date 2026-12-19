# AWS 主控台操作：一步一步

A、B、C 三本詳細版手冊共用的操作都寫在這裡：開 Learner Lab、建環境、連進機器、改台數、拿檔案、收工。手冊裡寫「照[任務 5](#任務-5-連進機器的終端機)」，就是回來這裡照著做，做完再回手冊。

**看這份之前先知道**

- 每一步都寫了「要點哪裡」和「應該看到什麼」。看到的跟寫的不一樣，就停下來，照[任務 12](#任務-12-出錯時抓錯誤訊息)把畫面截圖貼到群組。
- 用 `這種格式` 寫的值要**一字不差**照打（大小寫也要一樣）。
- 灰底的指令區塊，整段複製、貼上就好，不用看懂。
- AWS 的畫面偶爾會改版，按鈕位置可能差一點，但名稱通常一樣。找不到就用 **Ctrl+F** 搜尋按鈕名稱。

## 目錄

| 任務 | 什麼時候做 | 大約多久 |
| --- | --- | --- |
| [任務 1 開 Learner Lab 進主控台](#任務-1-開-learner-lab-進主控台) | 每次 | 2 分鐘 |
| [任務 2 下載範本](#任務-2-下載範本) | 第一次；程式更新後 | 1 分鐘 |
| [任務 3 建 tc-storage](#任務-3-建-tc-storage) | 每個帳號只要一次 | 3 分鐘 |
| [任務 4 建 tc-compute 並打開網頁](#任務-4-建-tc-compute-並打開網頁) | 每天開工 | 15 分鐘（大多在等） |
| [任務 5 連進機器的終端機](#任務-5-連進機器的終端機) | 要打指令時 | 1 分鐘 |
| [任務 6 改 worker 台數](#任務-6-改-worker-台數) | 實驗 | 1 分鐘＋等 5 分鐘 |
| [任務 7 看 CloudWatch 儀表板](#任務-7-看-cloudwatch-儀表板) | 實驗 | 1 分鐘 |
| [任務 8 把控制機上的檔案拿回筆電](#任務-8-把控制機上的檔案拿回筆電) | 實驗做完 | 3 分鐘 |
| [任務 9 把筆電的檔案傳到控制機](#任務-9-把筆電的檔案傳到控制機) | 要用自己的字幕、影片時 | 3 分鐘 |
| [任務 10 開一台單獨的 EC2](#任務-10-開一台單獨的-ec2) | B 量單機時間 | 5 分鐘 |
| [任務 11 每天收工](#任務-11-每天收工) | **每天最後一定要做** | 10 分鐘（大多在等） |
| [任務 12 出錯時抓錯誤訊息](#任務-12-出錯時抓錯誤訊息) | 出錯時 | |

---

## 任務 1 開 Learner Lab 進主控台

1. 用瀏覽器登入 AWS Academy → 進課程 → 左邊 **Modules** → 點 **Launch AWS Academy Learner Lab**。
2. 按上方的 **Start Lab**。
   - 第一次大約要等 1 到 5 分鐘。
   - 上方會出現計時器，從 **4:00** 開始倒數。
3. 等左上角 **AWS** 旁邊的圓點從紅色、黃色變成**綠色**。
4. 點左上角的 **AWS**。會開一個新分頁，進到 **AWS 管理主控台**。
   - 沒有開新分頁的話，看瀏覽器網址列右邊有沒有「已封鎖彈出式視窗」的圖示，點它 → 選「一律允許」→ 再點一次 **AWS**。
5. 看主控台**右上角**的區域，要是 **N. Virginia**（或 **us-east-1**）。不是的話點它，選 **US East (N. Virginia) us-east-1**。
6. （第一次做就好）主控台如果是中文介面，建議改成英文，才能和手冊的按鈕名稱對上：右上角**齒輪圖示** → **Language** → **English (US)**。

**提示**

- **計時器**：歸零時 Learner Lab 會把機器停掉，實驗會壞掉。開始一個長的實驗前，先看剩多少時間；不夠的話再按一次 **Start Lab**，計時器會重設回 4 小時。
- **預算**：Learner Lab 頁面上方有 **Used $x of $y**。這個數字 8 到 12 小時才更新一次，不是即時的。
- **不要**點 **AWS Details**，也不要把裡面的東西（金鑰）貼到任何地方。我們的做法都用不到它。

---

## 任務 2 下載範本

1. 用瀏覽器開 https://github.com/spt22kousis/aws-final 。
2. 按綠色的 **Code** → 最下面 **Download ZIP**。
3. 打開下載的 `aws-final-main.zip`，**解壓縮**到桌面（右鍵 → 全部解壓縮）。
4. 打開解壓縮出來的資料夾，裡面的 `infra` 資料夾有兩個檔案：`storage.yaml`、`compute.yaml`。等一下會用到。

群組裡說「程式或範本更新了」，就重新做一次這個任務，下載新的。

---

## 任務 3 建 tc-storage

`tc-storage` 是放檔案和工作狀態的地方（S3、DynamoDB、SQS）。**每個人的帳號只要建一次**，之後都不用刪，不用不收錢。

1. 在主控台最上面的搜尋框打 `CloudFormation`，點搜尋結果裡的 **CloudFormation**。
2. 點左邊的 **Stacks**。
   - 清單裡**已經有** `tc-storage`，而且 Status 是 **CREATE_COMPLETE** → 這個任務已經做過了，直接跳到[任務 4](#任務-4-建-tc-compute-並打開網頁)。
3. 按右上角的 **Create stack** → 選 **With new resources (standard)**。
4. 在 **Create stack** 頁面：
   - **Prepare template**：選 **Choose an existing template**。
   - **Specify template**：選 **Upload a template file**。
   - 按 **Choose file** → 選[任務 2](#任務-2-下載範本) 的 `infra\storage.yaml`。
   - 按右下角 **Next**。
5. 在 **Specify stack details** 頁面：
   - **Stack name**：`tc-storage`
   - 按 **Next**。
6. 在 **Configure stack options** 頁面：什麼都不用改，拉到最下面按 **Next**。
7. 在 **Review and create** 頁面：拉到最下面按 **Submit**。
8. 等 1 到 2 分鐘，按右上的**重新整理圖示**（圓形箭頭），直到 Status 變成 **CREATE_COMPLETE**（綠色）。

看到 **ROLLBACK** 或紅色的 **FAILED** → 照[任務 12](#任務-12-出錯時抓錯誤訊息)。

---

## 任務 4 建 tc-compute 並打開網頁

`tc-compute` 是網路、負載平衡器、控制機和 worker。**它不用也會扣錢**，所以每天開工建、收工刪（[任務 11](#任務-11-每天收工)）。

**先檢查**：CloudFormation → **Stacks** 清單裡要有 `tc-storage`（CREATE_COMPLETE），而且**沒有** `tc-compute`。如果已經有 `tc-compute`：

- Status 是 **CREATE_COMPLETE** → 今天已經建好了，直接跳到步驟 8。
- Status 是 **ROLLBACK_COMPLETE** 或有 **FAILED** → 先照[任務 12](#任務-12-出錯時抓錯誤訊息)抓錯誤訊息，再照[任務 11](#任務-11-每天收工)的步驟 1–4 刪掉，才能重建。

1. CloudFormation → **Stacks** → 右上角 **Create stack** → **With new resources (standard)**。
2. **Choose an existing template** → **Upload a template file** → **Choose file** → 選 `infra\compute.yaml` → **Next**。
3. 在 **Specify stack details** 頁面：
   - **Stack name**：`tc-compute`
   - **Parameters** 區塊**全部用預設值**，除非群組裡講好要改：

     | 參數 | 預設 | 什麼時候改 |
     | --- | --- | --- |
     | `InstanceType` | c5.large | c5.large 開不起來（見[任務 12](#任務-12-出錯時抓錯誤訊息)）才改 m5.large，並在群組講 |
     | `Preset` | medium | B 量完單機時間後，群組裡講好的值 |
     | `GitRef`、`RepoUrl`、`UbuntuAmi` | | 不要改 |

   - 按 **Next**。
4. **Configure stack options**：不用改，拉到最下面 **Next**。
5. **Review and create**：拉到最下面 **Submit**。
6. 等 **5 到 10 分鐘**。中間可以按重新整理看進度，Status 會一直是 **CREATE_IN_PROGRESS**。
7. Status 變成 **CREATE_COMPLETE**。
8. 點 `tc-compute` 的名稱 → 上方的 **Outputs** 分頁。會看到幾列：

   | Key | 是什麼 | 要做什麼 |
   | --- | --- | --- |
   | `ApiUrl` | 網頁網址，像 `http://tc-com-Alb-xxxx.us-east-1.elb.amazonaws.com` | **複製下來存到自己的筆記** |
   | `DashboardUrl` | CloudWatch 儀表板 | [任務 7](#任務-7-看-cloudwatch-儀表板)用 |
   | `WorkerGroupName` | worker 的 Auto Scaling 群組名稱 | [任務 6](#任務-6-改-worker-台數)用 |

9. 開一個新分頁，貼上 `ApiUrl`，按 Enter。
   - 機器開好之後還要 **3 到 5 分鐘**安裝 ffmpeg 和 Python。這段時間會看到 **502 Bad Gateway** 或 **503**，是正常的。每分鐘重新整理一次。
   - 看到標題是「雲端轉檔工具箱」的上傳網頁 → **完成**。
   - 網址要是 `http://` 開頭，**不是** `https://`。瀏覽器自動改成 https 的話會打不開，手動改回 http。
   - 等超過 15 分鐘還是 502 → 照[任務 12](#任務-12-出錯時抓錯誤訊息)。

---

## 任務 5 連進機器的終端機

用 **Session Manager** 從瀏覽器連進 EC2，不用 SSH、不用金鑰。

1. 主控台最上面的搜尋框打 `EC2`，點 **EC2**。
2. 點左邊的 **Instances**。
3. 在清單上面的搜尋框打機器名稱：控制機是 `tc-control`，worker 是 `tc-worker`。
   - 可能會看到好幾台同名的。**Instance state** 要是 **Running**（綠色）的那台；**Terminated** 的是舊的，不要選。
4. 勾那一列最左邊的方框。
5. 按右上角的 **Connect**。
6. 上方分頁選 **Session Manager** → 按右下角橘色的 **Connect**。
   - **Connect** 是灰色的，或寫 **SSM Agent is not online**：機器剛開好，還沒準備好。等 2 分鐘，按瀏覽器重新整理，再試一次。
7. 會開一個新分頁，黑底的終端機，最後一行是 `$`。
8. 貼上下面這行，按 Enter：

   ```bash
   sudo -i
   ```

   最後一行變成 `root@ip-10-0-…:~#`（結尾是 `#`）。
9. 再貼這行，按 Enter：

   ```bash
   tmux new -A -s main
   ```

   畫面最下面會出現一條綠色的狀態列。**之後的指令都在這裡打。**

**在這個終端機裡複製、貼上**

- **貼上**：**Ctrl+Shift+V**，或按**滑鼠右鍵** → 貼上。
- **複製**：用滑鼠選起來，按**滑鼠右鍵** → 複製。**不要按 Ctrl+C**：在終端機裡 Ctrl+C 是「中斷正在跑的程式」。
- **往上捲**看之前的輸出：先按 **Ctrl+B**，放開，再按 **[**，就可以用方向鍵或 PageUp 捲；按 **q** 回來。

**斷線了怎麼辦**

- 閒置約 20 分鐘，或不小心關掉分頁，就會斷線。**tmux 裡面正在跑的程式不會停。**
- 重新做步驟 1–9，就會回到原本的畫面，看得到斷線期間的輸出。
- 不要在同一台機器開兩個分頁同時打指令，會看到兩邊畫面一起動。

---

## 任務 6 改 worker 台數

平常 worker 是自動擴展（0 到 5 台）。實驗 1(a)、實驗 3 要**固定台數**，結果才能比。

1. 主控台 → **EC2** → 左邊選單拉到**最下面**，**Auto Scaling** 底下的 **Auto Scaling Groups**。
2. 清單裡有兩個群組，名稱像 `tc-compute-WorkerGroup-xxxx` 和 `tc-compute-ControlGroup-xxxx`。點 **WorkerGroup** 那個的名稱（藍字）。**不要動 ControlGroup。**
3. 在 **Details** 分頁，找到 **Group details** 區塊，按它右上角的 **Edit**。
4. 改三個數字：

   | 要做什麼 | Desired capacity | Min desired capacity | Max desired capacity |
   | --- | --- | --- | --- |
   | 固定 N 台 | N | N | N |
   | **改回自動擴展**（實驗做完一定要） | `0` | `0` | `5` |

   - **Max 不能超過 5**：Learner Lab 的 SCP 會擋，按 Update 會出現 not authorized 的錯誤。
5. 按右下 **Update**。
6. 確認機器開好了（固定 N 台的時候）：
   1. 左邊 **Instances**，搜尋框打 `tc-worker`。
   2. 等到剛好 **N 台**是 **Running**，而且 **Status check** 那一欄是 **2/2 checks passed**。按右上的重新整理看進度，大約 2 到 4 分鐘。
   3. **再多等 2 分鐘**（機器開好之後還要安裝 ffmpeg）。
   - 台數變少時，多的機器會自己變成 **Shutting-down** → **Terminated**，不用管。

---

## 任務 7 看 CloudWatch 儀表板

1. 主控台搜尋框打 `CloudWatch`，點 **CloudWatch**。（或直接開 `tc-compute` Outputs 裡的 `DashboardUrl`。）
2. 左邊 **Dashboards** → 點 `tc`。
3. 右上角時間範圍選 **1h**（看比較久的實驗選 **3h**）。
4. 重新整理按鈕旁邊的小三角形 → 選 **1 Minute**，畫面每分鐘自動更新。
5. 要截圖時按 **Win+Shift+S**，框起整個儀表板。

| 圖 | 是什麼 |
| --- | --- |
| Queue | 等著被轉的段落（visible）和正在轉的段落（in flight） |
| Workers in service | 現在有幾台 worker、想要幾台 |
| Worker CPU % | worker 的 CPU，轉檔時接近 100% |
| Seconds per segment | 每段轉多久 |
| Failed segments | 失敗太多次的段落，應該一直是 0 |
| API: healthy control machines | 控制機健不健康，應該一直是 1 |

SQS 的數字每分鐘才更新一次，還會延遲 1 到幾分鐘，所以圖會比實際慢一點。

---

## 任務 8 把控制機上的檔案拿回筆電

做法是：在控制機把資料夾壓成一個 zip，放到 S3，再從主控台下載。

1. 在控制機的終端機（[任務 5](#任務-5-連進機器的終端機)）貼上。`runs` 是要拿的資料夾，在家目錄底下：

   ```bash
   cd ~ && NAME=runs-$(date +%m%d-%H%M).zip && python3 -m zipfile -c /tmp/$NAME runs && aws s3 cp /tmp/$NAME "s3://$OUT_BUCKET/results/$NAME" && echo "上傳好了：results/$NAME"
   ```

   最後一行看到 `上傳好了：results/runs-1219-1530.zip` 這樣的字就好了。要拿別的資料夾（例如 `outputs`），把指令裡的 `runs` 都改掉。
2. 主控台搜尋框打 `S3`，點 **S3**。
3. 在 **General purpose buckets** 清單裡，點名稱有 `outbucket` 的那個（像 `tc-storage-outbucket-xxxx`）。
4. 點 `results/` 資料夾。
5. 勾剛剛那個 zip → 按上方 **Download**。
6. 在筆電上解壓縮。

這個 bucket 的檔案 **7 天後會自動刪掉**。下載後自己存一份到 Google 雲端硬碟。

---

## 任務 9 把筆電的檔案傳到控制機

1. 主控台 → **S3** → 點名稱有 `outbucket` 的那個。
2. 按 **Create folder** → Folder name 打 `uploads` → **Create folder**。（已經有就跳過。）
3. 點 `uploads/` 進去 → 按 **Upload** → **Add files** → 選筆電上的檔案 → 拉到最下面按 **Upload**。
4. 看到 **Upload succeeded** → 右上角 **Close**。
5. 在控制機的終端機貼上，檔案會放到 `~/uploads/`：

   ```bash
   aws s3 cp "s3://$OUT_BUCKET/uploads/" ~/uploads/ --recursive && ls -l ~/uploads/
   ```

---

## 任務 10 開一台單獨的 EC2

給 B 量單機轉檔時間用。這台和 `tc-compute` 無關，要**自己記得刪**。

1. 主控台 → **EC2** → 左邊 **Instances** → 右上角橘色的 **Launch instances**。
2. **Name and tags** → **Name**：`ffmpeg-bench`
3. **Application and OS Images (Amazon Machine Image)**：
   - **Quick Start** 下面點 **Ubuntu**。
   - 下面的 **Amazon Machine Image (AMI)** 下拉選單選 **Ubuntu Server 24.04 LTS (HVM), SSD Volume Type**。（要選 24.04，和我們的 worker 一樣。）
4. **Instance type**：下拉選單打 `c5.large` 選它。
5. **Key pair (login)**：選 **vockey**。
6. **Network settings**（不用按 Edit）：
   - **Firewall (security groups)** 選 **Create security group**。
   - **取消勾選** **Allow SSH traffic from**。我們用 Session Manager，不用開任何 port。
7. **Configure storage**：把 **8** 改成 `30`，後面的類型維持 **gp3**。
8. 點最下面的 **Advanced details** 展開 → **IAM instance profile** 選 **LabInstanceProfile**。
   - 這一步一定要做，沒選的話等一下連不進去。
9. 右邊 **Summary** 最下面按 **Launch instance**。
10. 看到綠色的 **Success** → 按 **View all instances**。
11. 等 `ffmpeg-bench` 變成 **Running**、**Status check** 變成 **2/2 checks passed**（2 到 4 分鐘）。
12. 照[任務 5](#任務-5-連進機器的終端機)的步驟 4–9 連進去（步驟 3 搜尋 `ffmpeg-bench`）。

**用完要刪**：Instances → 勾 `ffmpeg-bench` → 上方 **Instance state** → **Terminate (delete) instance** → 跳出的視窗按 **Terminate (delete)**。

---

## 任務 11 每天收工

**每天最後一定要做。** End Lab 不會刪東西，`tc-compute` 的 NAT Gateway、ALB、控制機會一直扣預算。

1. 主控台 → **CloudFormation** → **Stacks**。
2. 點 `tc-compute` 那一列最左邊的**圓點**選起來。（**不要選 `tc-storage`**。）
3. 按上方的 **Delete**。
4. 跳出的視窗按 **Delete**。
5. Status 變成 **DELETE_IN_PROGRESS**。等 5 到 10 分鐘，按重新整理，直到 `tc-compute` 從清單**消失**。
   - 變成 **DELETE_FAILED** → 照[任務 12](#任務-12-出錯時抓錯誤訊息)抓錯誤訊息貼到群組，然後再按一次 **Delete**。
6. 檢查 EC2：**EC2** → **Instances**，清單裡**沒有 Running** 的機器（Terminated 的沒關係，過一陣子會自己消失）。
   - 有 `ffmpeg-bench` 還在 Running → 照[任務 10](#任務-10-開一台單獨的-ec2)最後的方法刪掉。
7. 檢查 NAT：搜尋框打 `VPC` → 點 **VPC** → 左邊 **NAT gateways**，每一個的 **State** 都是 **Deleted**（或清單是空的）。
8. 回到 Learner Lab 的分頁，按上方 **End Lab** → **Yes**。

`tc-storage` **不要刪**。它不用不收錢，刪了 DynamoDB 裡的工作紀錄和 S3 裡的成品也會一起不見。

---

## 任務 12 出錯時抓錯誤訊息

**貼到群組的東西**：你在做哪一份手冊的哪一步、下面抓到的錯誤訊息、畫面截圖。

**CloudFormation 建立或刪除失敗**

1. CloudFormation → **Stacks** → 點失敗的那個 stack 名稱 → 上方 **Events** 分頁。
2. 事件是**新的在上面**。往下捲，找**最早**出現的紅色 **CREATE_FAILED**（或 **DELETE_FAILED**）。
   - **Status reason** 寫 `Resource creation cancelled` 的不是原因，是被別的錯誤拖累的，要再往下找。
   - 寫 `explicit deny in a service control policy` 的，是設定超過 Learner Lab 的限制（12/19 遇過：worker 群組 Max 設 7）。確認範本是最新版再建一次。
3. 把那一列的 **Logical ID** 和 **Status reason** 截圖，或用滑鼠選起來複製。

**網頁打不開、工作卡住或失敗**

連進控制機（[任務 5](#任務-5-連進機器的終端機)），貼上：

```bash
tail -40 /var/log/cloud-init-output.log; journalctl -u api -u control -n 60 --no-pager
```

是 worker 的問題（例如段落一直轉不完），連進一台 `tc-worker`，貼上：

```bash
tail -40 /var/log/cloud-init-output.log; journalctl -u worker -n 60 --no-pager
```

輸出用滑鼠選起來 → 右鍵複製 → 貼到群組。這些 log 裡面沒有金鑰，可以直接貼。

**c5.large 開不起來**

Events 裡出現 `not supported`、`InsufficientInstanceCapacity` 或 `not authorized` 這類字，而且 Logical ID 是 `ControlGroup` 或 `WorkerGroup` → 刪掉 `tc-compute`，重建時 `InstanceType` 改選 **m5.large**，並在群組講（實驗數據要註明機型）。

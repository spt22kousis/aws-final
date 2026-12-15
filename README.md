# 雲端運算期末專案規劃：雲端平行轉檔工具箱

> 這份規劃依課程投影片上的期末專案要求，以及 11/10 的提案簡報說明整理。實際以老師的說明為準。

> **換題說明**：11/18 提案用的是「NCUACG 社團網站上 AWS」。之後教授回覆「500 人 10 分鐘簽到負載太小，要找持續性高負載的工作」，11/25 動畫社也投票決定不寫社團網站，所以改成這個題目。改題目不用另外告知教授。

**repo 裡的檔案**

| 檔案 | 內容 |
| --- | --- |
| [docs/EC2實測步驟.md](docs/EC2實測步驟.md) | 在 c5.large 上量單機轉檔和切段時間 |
| [scripts/bench.sh](scripts/bench.sh) | 上面用的計時腳本 |
| [docs/提案簡報草稿.md](docs/提案簡報草稿.md) | 轉檔題目的提案簡報草稿（中文；期末投影片要用英文另外做） |
| [docs/TODO.md](docs/TODO.md) | 待辦想法 |
| [docs/course/](docs/course/) | 老師給的期末報告說明和 Word 範本 |

## 零、課程要求

- **組員**：3 人。
- **平台**：林教授開好的 AWS Academy **Learner Lab**。
- **題目**：什麼題目都可以，但一定要用到雲端技術（例如 EC2、AWS 的資料庫服務、SageMaker）。
- **使用 AI 工具**：
  - 要用 ChatGPT、Claude、Gemini 這類工具，請另開一個新的對話。
  - 上傳跟 AI 的討論紀錄，加分 1%（這次的期末作業說明沒寫要傳到哪裡，要問助教）。
- **截止：2026/12/23（三）23:30，不能遲交。** 小組和個人作業同一個時間。
- **小組要交**（eeclass 分組作業「Final Project Upload」）：
  1. 15 分鐘影片上傳 YouTube，連結填進 Google 表單：https://forms.gle/dRLepf1UMhwYW93PA
  2. 英文投影片。
  3. 期末報告 PDF，**不含**個人心得和貢獻比例。
  4. 投影片和報告壓成一個 zip 上傳。
- **個人要交**（eeclass 個人作業「Individual Report」）：個人心得和貢獻比例，檔名「學號_姓名」，中文或英文都可以。用 [`Indivisual Report.docx`](<docs/course/Indivisual Report.docx>) 範本；範本標題寫成「Machine Learning Final Paper」，要改成 Cloud Computing。
- **影片**：共 15 分鐘，10 分鐘英文簡報加 5 分鐘 demo（展示怎麼執行、執行結果）。**不能用 AI 配音**，要自己講。
- **投影片**：英文。內容：
  1. Motivation and Objectives
  2. Related Work／Market Survey
  3. Solution Overview：應用介紹、系統架構圖、用了哪些雲端技術和怎麼用
  4. Project Outcomes
- **報告**：英文 PDF，A4、12 號字、單行間距，至少 6 頁（主報告 5 頁加個人心得 1 頁）。用 [`Group Final Proejct Report_StudentID.docx`](<docs/course/Group Final Proejct Report_StudentID.docx>) 範本，章節：
  1. Motivation and Objectives
  2. Related Work／Market Survey：找相關論文或市面產品，說明做法和限制，**用表格比較**和我們的差別
  3. Solution Overview：應用介紹、系統架構圖、雲端技術和怎麼用
  4. Project Outcomes／Performance Evaluation：功能截圖和實驗結果（範本和說明 PDF 的章節名稱不同，兩邊的內容都要寫到）
  5. Mind Map：最後做的和提案不同就要畫。我們換了題目，**一定要畫**，不能照抄提案
  6. The most time-consuming part：遇到什麼問題、怎麼解決、以後可以怎麼改進
  7. Team Interaction Photos：合照和討論時的照片，**從現在起每次開會都要拍**
- **互評**：12/24（四）助教會在小組討論區貼出要評的 5 組影片。**每個人**都要在 12/28（一）前評完，沒交的人期末專案扣 10 分。
- **老師舉的設計範例**：
  - 兩個 NAT Gateway，AZ-a 壞掉時不會讓所有 NAT Gateway 一起掛。
  - 依不同情境設計 security group。
- **老師舉的實驗範例**（每個實驗都要說明設定、量什麼，並用圖表或截圖呈現結果）：
  1. Scalability Test：證明 Auto Scaling 會加機器。
  2. Failover／High Availability Test：關掉某個 AZ 的機器，證明服務在另一個 AZ 繼續運作。
  3. Performance Comparison：單機和多台或分散式處理比較，例如執行時間、吞吐量、加速比。
  4. Cost Analysis：比較不同設計的成本，例如不同機型、EC2 和 serverless。
- **評分**：

  | 項目 | 比重 |
  | --- | --- |
  | 報告 | 25% |
  | 簡報（同學排名） | 20% |
  | 原創性 | 15% |
  | Performance | 20% |
  | 15 分鐘影片 | 20% |
  | 最受歡迎獎（MPA） | 第 1、2、3 名各加 8、5、3 分 |
  | 上傳 AI 討論紀錄 | 加 1% |

  加分前，各組的平均分數會被調到差不多，所以要拉開差距，主要靠同學排名和最受歡迎獎：影片要好看、好懂。

- **題目方向**（舉例）：
  1. 在雲端平台上做新的、重要的雲端應用。
  2. 用雲端運算加速演算法。
  3. 用雲端平台分析真實資料集。
  4. 爬取別人沒有的大型真實資料，在雲端平台上分析。

  投影片也說：秀出越多雲端技能，分數越高。

## 一、題目

**一句話**：給社員用的網頁版壓制工具。使用者上傳影片（燒字幕的話連同 `.ass` 和字型），系統把影片切段，交給 Auto Scaling 叢集平行轉檔，最後仍壓到指定大小。

- 對應題目方向 1（雲端應用）和方向 2（用雲端加速演算法）。
- 參考對象：小丸工具箱這類「把影片壓到指定大小」的桌面工具，以及我們自己之前寫的桌面版 [fftoolbox](https://github.com/spt22kousis/fftoolbox)。

### 三種任務（沿用 fftoolbox）

| 任務 | 內容 | 雲端怎麼跑 |
| --- | --- | --- |
| 一般轉檔 | 任意影片 → H.264 + AAC，可以指定大小 | 切段平行轉檔（主線） |
| 燒錄字幕 | 影片 + `.ass`（含 karaoke 特效字幕）+ 字型 → H.264 + AAC | 切段平行轉檔，每段先把時間戳加回段落起點再燒字幕（見第三節） |
| 只轉音訊 | 視訊不動，音訊轉成 AAC | 不切段，一台 worker 直接做完 |

**從 fftoolbox 拿什麼、不拿什麼**

- 直接拿：`job.py`（組 ffmpeg 指令、判斷串流要複製還是重新編碼、解析進度）、`ass_fonts.py` 的 ASS 解析和字型檢查、`probe.py`。這些模組不依賴 Qt，worker 可以直接 import。
- 不拿：Qt 介面、NVENC／QSV／AMF 偵測和相容版 ffmpeg（EC2 沒有 GPU，只會用到 libx264）、預覽截圖、預設檔匯入匯出。
- 要改：`ass_fonts.py` 只找 Windows 的字型資料夾和登錄檔，在 Linux worker 上會把字型全判成缺少。改成只看使用者上傳的字型資料夾和 ASS 內嵌字型。
- 報告和簡報要講清楚：哪些是 fftoolbox 原本就有的，哪些是這次在雲端新做的（切段平行、指定大小、字幕時間軸、Auto Scaling）。原創性看的是新做的部分。

### 為什麼選這題

- **負載是真的**：轉檔本來就會把 CPU 吃滿，而且一支接一支，正好是教授要的「持續性高負載」，不用硬造流量。
- **四個實驗幾乎能照老師的原話做**：加速比、故障恢復、EC2 和 serverless 比較都是現成的。
- **3 個人做得完**：ffmpeg 已經熟，不用訓練模型，沒有模型授權和人臉個資的問題。
- **動機真實**：社員用筆電燒 karaoke 特效字幕很慢，CPU 吃滿的時候也沒辦法用電腦。
- **有原創的演算法問題**：平行轉檔時位元率怎麼分配，才能讓總大小剛好、畫質又平均（見第三節）。

### 日期

- **12/23（三）23:30**：小組和個人作業截止，不能遲交。
- **12/24（四）到 12/28（一）**：每個人互評 5 組。
- 還要問助教：AI 討論紀錄傳到哪裡；YouTube 設成「不公開」（有連結才看得到）可不可以。

### 風險

1. **單機轉太快，負載撐不起來**：先用 [`scripts/bench.sh`](scripts/bench.sh) 在 c5.large 上實測（步驟見 [EC2 實測步驟](docs/EC2實測步驟.md)）。太快就改用 4K 影片、較慢的 x264 preset，或一次丟更多支。
2. **Learner Lab 的限制**：見下一節，最危險的是 EC2 台數。
3. **測試影片授權**：只用 CC 授權的影片，例如 Blender 官方的開放電影（Big Buck Bunny、Sintel、Tears of Steel，都有 4K 版本）。不要用動畫番劇或 MV 當測試素材，展示和報告都會有版權問題。fftoolbox 的 `sample/`（snooze、Project DIVA）只能在自己電腦上測試，不能放進 demo 或上傳 YouTube。燒字幕的 demo 用 CC 影片配自己做的字幕，或 fftoolbox 的 `tests/data/karaoke.ass`。

### Learner Lab 的限制（依 Learner Lab 說明頁，2025/6/24 版）

**EC2 台數（最重要，弄錯會整個帳號被刪）**

| 限制 | 內容 | 對我們的影響 |
| --- | --- | --- |
| 同時執行的台數 | 每個區域最多 9 台，超過的會被終止 | 控制機 1 台 + worker 最多 7 台，留 1 台緩衝 |
| vCPU | 同時最多 32 個 | 用 large（2 vCPU）時，9 台才 18 個，卡的是台數不是 vCPU |
| **20 台以上** | **帳號立即停用、所有資源立即刪除** | Auto Scaling 的最大值一定要寫死成 7，絕對不能設錯 |
| 機型 | 只能 nano、micro、small、medium、large | 單台最多 2 vCPU（c5.large、m5.large、t3.large） |
| 購買方式 | 只能隨需（On-Demand） | 沒有 Spot，成本實驗不比 Spot |

其他服務啟動的 EC2（Elastic Beanstalk、ECS、EMR）也算在 9 台和 32 vCPU 裡。

**其他限制**

- **區域**：只能用 us-east-1 和 us-west-2。用 us-east-1，才能用預設的 vockey 金鑰。
- **沒有 GPU 機型**：large 以下都沒有 GPU，GPU 轉檔只能用筆電的 QSV 當對照。
- **MediaConvert 不在可用服務清單裡**：成本實驗只能照價目表算。
- **Lambda**：同時最多 10 個執行環境。
- **IAM**：不能自己建角色，只能用 `LabRole`、`LabInstanceProfile`。把 `LabInstanceProfile` 掛到 EC2，就能用 Session Manager 進機器，不用開 SSH。
- **EBS**：每個 volume 最大 100 GB，只能用 gp2、gp3。
- **預算**：超過預算，帳號會被停用、所有東西都不見。預算數字每 8 到 12 小時才更新一次，看到的剩餘預算可能不是最新的。

**會話結束時**

- 執行中的 EC2 會被停止，下次開 lab 時會**自動重新啟動**、繼續扣錢。每天結束前把兩個 Auto Scaling Group（worker 和控制機）的期望台數都設成 0。
- NAT Gateway、ALB 不會停，會一直扣錢。實驗做完就刪掉整個 stack。
- 用 CloudFormation 建整套環境（說明頁也這樣建議）：刪 stack 就全部刪乾淨，下次用同一份範本再建。Terraform 也可以，但每次開 lab 都要重貼一次 AWS Details 裡的臨時憑證。

## 二、架構

### 流程

```
使用者 → 網頁 → 把影片上傳到 S3（原檔 bucket，用預先簽名的網址直接傳）
            │
            ▼
       控制機（ALB 後面，自己的 Auto Scaling Group，固定 1 台、跨兩個 AZ）：API 建立工作，寫進 DynamoDB
            │
            ▼
       控制機上的切段程式：抽出音訊，把影片依關鍵影格切成約 10 秒的小段
            │  每一段丟一則訊息到 SQS
            ▼
   ┌── SQS 佇列 ──┐
   ▼      ▼      ▼
 worker worker worker   ← EC2 Auto Scaling Group，跨兩個 AZ，依佇列長度加減機器（最多 7 台）
   │ 每台下載一段，用 libx264 轉檔，傳回 S3，更新 DynamoDB 的完成數
   ▼
  控制機上的合併程式：所有段落轉完後，依序接起來、放回音訊 → S3（成品 bucket）
            │
            ▼
       網頁顯示進度和下載連結
```

- 切段時加上 `-segment_list segs.csv`，記下每段在原片的起點。SQS 訊息裡帶著任務類型、段落起點、字幕和字型在 S3 的位置。
- 只轉音訊的工作不切段：控制機直接丟一則訊息，一台 worker 做完整支。

### 網路

- 一個 VPC，跨兩個 AZ，每個 AZ 各一個 public subnet 和 private subnet。
- **public subnet**：ALB、NAT Gateway（每個 AZ 一個）。
- **private subnet**：控制機和 worker 全部放這裡，不直接對外。
- **S3 和 DynamoDB 走 gateway endpoint**：
  - gateway endpoint 不收費。
  - 影片流量很大，不經過 NAT，就不用付 NAT 每 GB 的處理費。
  - 這是整個架構最能講的省錢設計，實驗 4 要算出省多少。
- **SQS 走 NAT**：訊息很小，流量費可以忽略。

### Security group

| Security group | 允許進來的流量 |
| --- | --- |
| ALB | 來自網路的 HTTP（要 HTTPS 的話，前面加 CloudFront，ALB 改成只收 CloudFront） |
| 控制機 | 只收 ALB |
| worker | 不收任何進來的流量（只主動去拉 SQS 的工作） |

兩種機器都不開 SSH，掛 `LabInstanceProfile` 用 Session Manager 進去。

### Auto Scaling

兩個 Auto Scaling Group：

| | 控制機 | worker |
| --- | --- | --- |
| 台數 | 最少 1、最多 1、期望 1 | 最少 0、**最多 7** |
| 跨 AZ | 是 | 是 |
| 擴展依據 | 不擴展，只負責壞了自動補 | 佇列長度 |
| 健康檢查 | ALB 的健康檢查（API 沒回應就換掉） | EC2 狀態檢查 |

合計最多 8 台，比 9 台上限少 1 台，留給替換機器時的重疊。

**worker**

- 依「佇列裡等待的段落數 ÷ worker 台數」擴展，不是依 CPU。轉檔時每台 CPU 本來就是滿的，看 CPU 判斷不出要不要加機器。
- 機型用 large（2 vCPU），Learner Lab 不能開更大的。
- 縮減時要避免砍到正在轉的 worker：設 scale-in protection，或依靠 SQS 重送（見實驗 2）。

### 容錯

**控制機壞掉**

- 控制機的 Auto Scaling Group 跨兩個 AZ。它所在的 AZ 掛了，會在另一個 AZ 自動補一台，ALB 自動把流量導過去。
- 控制機本身不存任何狀態。工作狀態都在 DynamoDB，檔案都在 S3，新的控制機開機後直接接手。
- 每個工作在 DynamoDB 記錄目前的階段（等待切段、轉檔中、等待合併、完成）。新的控制機開機時，掃描卡在「等待切段」和「等待合併」的工作，從那一步重做。
- 切段和合併的輸出檔名固定，重做會直接覆蓋，結果一樣；已經丟進 SQS 的段落會重複，靠 worker 的固定輸出檔名吸收。
- 換機器這段時間（開機加安裝約幾分鐘）API 不能用，但 worker 照常轉檔，已經在跑的工作不受影響。

**worker 壞掉**

- SQS 的 visibility timeout 設成比一段的轉檔時間長一點。worker 掛掉，這段會自動回到佇列，給別台接手。
- 同一段可能被轉兩次，所以輸出檔名固定（例如 `job123/out_007.mp4`），重轉直接覆蓋，結果一樣。
- 一段失敗太多次就進 dead-letter queue，工作標成失敗，不會卡死。

## 三、核心演算法：平行處理也能壓到指定大小

### 問題

每段各轉各的。如果每段都給一樣的位元率，靜態畫面會浪費空間、動作畫面會糊掉，總大小也會跑掉。單機兩階段編碼（two-pass）能看完整支影片再分配，但平行的時候每台只看得到自己那一段。

### 做法

1. **量複雜度**：每段先用快速設定（`-preset ultrafast -crf 23`）轉一次，記下大小 Sᵢ。畫面越複雜，檔案越大。這一步也是平行的。
2. **分配位元**：
   - 總位元數 = 目標大小 × 8 − 音訊位元數 − 封裝的額外空間（抓 1% 到 2%）。
   - 每段依 Sᵢ 的比例分配，複雜的段落分得多。比例可以再調成 Sᵢ 的 α 次方，α 用實驗找最好的值。
3. **正式轉檔**：每段用分到的位元率做兩階段編碼。
4. **合併**後檢查大小。超過目標的話，記錄超出多少，回頭調整封裝空間的估計。

### 要比較的三種方法

| 方法 | 說明 |
| --- | --- |
| 單機整支兩階段編碼 | 標準答案，畫質最好但最慢 |
| 每段平均分配 | 最簡單的平行做法 |
| 依複雜度分配 | 我們的方法 |

每種都量：最後大小和目標差多少、VMAF 畫質（平均值和最差的 5%）、花多少時間。目標是「速度接近平均分配，畫質接近單機」。

### ffmpeg 指令

```bash
# 1. 抽出音訊、只轉一次（避免段落交界處的音訊出現斷點）
ffmpeg -i in.mp4 -vn -c:a aac -b:a 128k audio.m4a
# 2. 依關鍵影格切段，不重新編碼
ffmpeg -i in.mp4 -an -c:v copy -f segment -segment_time 10 -reset_timestamps 1 seg_%03d.mp4
# 3. 量複雜度
ffmpeg -i seg_000.mp4 -c:v libx264 -preset ultrafast -crf 23 probe_000.mp4
# 4. 正式轉檔（兩階段，-passlogfile 每段要不同）
ffmpeg -y -i seg_000.mp4 -c:v libx264 -b:v 2400k -pass 1 -passlogfile p000 -f null /dev/null
ffmpeg -i seg_000.mp4 -c:v libx264 -b:v 2400k -pass 2 -passlogfile p000 out_000.mp4
# 5. 合併
ffmpeg -f concat -safe 0 -i list.txt -i audio.m4a -c copy out.mp4
# 6. 量畫質（需要有 libvmaf 的 ffmpeg）
ffmpeg -i out.mp4 -i in.mp4 -lavfi libvmaf -f null -
```

### 燒錄字幕：切段後要把時間加回去

切段時用了 `-reset_timestamps 1`，每段的時間都從 0 開始，但字幕檔用的是原片的時間。直接燒的話，第 5 段（原片 40 秒開始）會燒成第 0 到 10 秒的字幕。

worker 燒字幕時，先把時間戳加回段落起點，燒完再改回從 0 開始，合併時才接得起來：

```bash
ffmpeg -i seg_004.mp4 \
  -vf "setpts=PTS+40.033333/TB,subtitles=sub.ass:fontsdir=fonts,setpts=PTS-STARTPTS" \
  -c:v libx264 -b:v 2400k out_004.mp4
```

12/14 用 fftoolbox 的 `sample/snooze` 驗證過：取原片第 45.5 秒，整支直接燒、第 5 段直接燒、第 5 段加回起點再燒，三張截圖比較。直接燒的歌詞錯了；加回起點的和整支燒的一樣。還沒驗證的是轉完整段再合併後，段落交界處有沒有字幕閃爍或跳格，要在 EC2 上確認。

字型：使用者上傳 `.ass` 時，控制機用 `ass_fonts.py` 列出用到的字型。缺字型就在網頁上提醒，請使用者一起上傳。

注意：
- 不重新編碼的切法只能在關鍵影格切，所以每段不會剛好 10 秒。原檔關鍵影格間隔太長的話，先重新編碼一次統一間隔。
- 合併後要檢查段落交界處有沒有跳格、音畫不同步。
- libx264 會吃滿 CPU。不要在筆電上跑完整測試；本機只用短的 480p 片段驗證流程，或用 Intel QSV 做預覽。正式數據都在 EC2 上跑。

## 四、實驗設計

測試素材：Blender 開放電影，剪成 1 分鐘的 1080p 和 4K 片段。

| 實驗 | 設定 | 量什麼 | 呈現 |
| --- | --- | --- | --- |
| 1. Scalability | (a) 固定工作量（例如 20 支 1 分鐘 1080p），worker 固定 1 到 7 台（Learner Lab 上限見第一節）；(b) 用腳本讓工作持續進來，開 Auto Scaling | 總時間、加速比、平行效率；佇列長度、worker 台數、每支影片的等待時間 | 加速比曲線（加上理想的直線對照）；佇列長度和台數隨時間變化的折線圖 |
| 2. Failover | (a) 轉到一半砍掉一台 worker；(b) 停掉整個 AZ 的 worker；(c) 轉到一半砍掉控制機 | 工作有沒有完成、多花多少時間、有沒有段落遺失或重複；(c) 另外量新控制機多久接手、API 停了多久 | 時間軸，標出故障和恢復的時間點 |
| 3. Performance Comparison | (a) 三種位元分配方法；(b) 段長 5、10、30、60 秒；(c) c5.large、m5.large、t3.large 長時間滿載；(d) 燒 karaoke 特效字幕和一般轉檔，1 到 7 台的加速比 | 大小誤差、VMAF、時間；t 系列的 CPU credit 和速度變化 | 並排長條圖；VMAF 對時間的散佈圖；(a) 再放同一個動作場景的截圖並排，讓不懂 VMAF 的人也看得出差別 |
| 4. Cost Analysis | 每轉 1 分鐘影片的成本：不同機型、不同台數、Lambda、MediaConvert（Learner Lab 不能用，照價目表算）；NAT 和 gateway endpoint 的流量費 | 每分鐘影片的花費、每月轉 N 小時影片的估計 | 成本表 |

另外要誠實寫：
- 加速比不會是線性，因為切段和合併只能單機做（Amdahl 定律）。量出來的瓶頸照實寫。
- 段太短，額外開銷（下載、啟動 ffmpeg、關鍵影格）會變大；段太長，平行度不夠。實驗 3(b) 會找出最好的段長。
- 特效字幕的瓶頸是 libass 在 CPU 上渲染，單機特別慢，預期 3(d) 燒字幕的加速比會比一般轉檔好。量出來不是這樣也照實寫。
- t 系列長時間滿載可能被降速，這正好呼應「持續性高負載」。
- 單台 large 只有 2 vCPU，可能比筆電（4 核 8 緒）還慢。照實寫，雲端贏在能加機器，不是單台比較快。
- Learner Lab 限制 EC2 最多 9 台，加速比只能測到 7 台 worker。報告要說明這是環境限制，並用量到的平行效率推估更多台時的表現。

## 五、雲端技能清單（AWS）

| 類別 | 做什麼 |
| --- | --- |
| 運算 | 兩個 EC2 Auto Scaling Group 都跨兩個 AZ：worker 依佇列長度擴展，控制機固定 1 台、壞了自動補；ALB 在控制機前面 |
| 網路 | VPC、public／private subnet、兩個 NAT Gateway、S3 和 DynamoDB 的 gateway endpoint、security group 分層 |
| 佇列 | SQS 分派段落；dead-letter queue 處理一直失敗的段落 |
| 儲存 | S3 原檔和成品分開；預先簽名的網址直接上傳和下載；lifecycle rule 自動刪舊檔 |
| 資料庫 | DynamoDB 存工作狀態和完成數 |
| Serverless（選配） | Lambda 當另一種 worker，和 EC2 比較速度和成本（Lambda 同時最多 10 個，不算在 EC2 的 9 台裡） |
| 可觀測性 | CloudWatch 儀表板（佇列長度、worker 台數、每段轉檔時間）、警報（同時當擴展條件） |
| 自動化 | CloudFormation 建立和拆除整套環境；worker 用 launch template 加 user data 安裝 ffmpeg |

## 六、Demo（影片裡的 5 分鐘）

沒有現場報告，demo 先錄好，接在 10 分鐘簡報後面，合成 15 分鐘影片（見第七節「影片」）。

| 時間 | 畫面 |
| --- | --- |
| 0:00–1:00 | 網頁選「燒錄字幕」，上傳影片、`.ass` 和字型，指定大小（例如 50 MB）；網頁列出字幕用到的字型 |
| 1:00–3:00 | CloudWatch 儀表板：佇列長度下降、worker 一台台加上去。可以快轉，畫面角落標出實際經過的時間 |
| 3:00–4:00 | 轉到一半砍掉一台 worker，工作照樣完成 |
| 4:00–5:00 | 下載成品，顯示檔案大小剛好是指定大小，播放一段段落交界處，字幕沒有錯開；和單台轉檔的時間比較 |

- Learner Lab 開機和 Auto Scaling 加機器都要時間，先開好、試跑一次再錄。
- 筆電和雲端比賽是選配。筆電跑 libx264 會吃滿 CPU，錄的時候不要用那台電腦做別的；也可以直接拿實驗 1 單台 worker 的時間來比。

## 七、分工

| 組員 | 負責 |
| --- | --- |
| A：雲端與控制機 | CloudFormation、VPC、兩個 NAT Gateway、gateway endpoint、security group、SQS、兩個 Auto Scaling Group、ALB、CloudWatch 警報與儀表板；控制機上的上傳網頁和 API（任務選單、字幕和字型上傳、缺字型提醒）、DynamoDB 狀態、控制機接手卡住的工作（選配）；壓測腳本；實驗 2 |
| B：轉檔核心 | 切段、worker（import fftoolbox 的 `job.py`）、合併、指定大小演算法、燒字幕的時間軸、VMAF 量測、實驗 3；最後用 ffmpeg 把簡報和 demo 接成 15 分鐘影片 |
| C：文件與實驗 | 不寫程式、不剪片。實驗 1（用 A 的壓測腳本跑、匯出 CloudWatch 數據、用試算表畫圖）、實驗 4（用價目表算成本）；報告大部分章節和全文整合；投影片排版；網站上線後當使用者測，寫給社團同仁看的使用說明；開會拍照；交件 |

三個人要的能力不一樣：B 最吃程式，ffmpeg 和演算法出錯不會當掉，要量檔案大小、VMAF、對畫面才看得出來；A 概念最多，而且卡住會擋到另外兩個人；C 不寫程式，但報告、實驗數據和交件都在 C 身上，12/21 到 12/23 最忙。

**Learner Lab 帳號**：每個人的 Learner Lab 是分開的帳號，各有自己的預算和 9 台上限。整套環境用同一份 CloudFormation 範本，誰要做實驗就在自己的帳號建、做完自己刪，預算可以分散用。

### 報告、投影片、影片

| 項目 | 負責 |
| --- | --- |
| 報告 1 Motivation and Objectives | C |
| 報告 2 Related Work／Market Survey（含比較表） | C，技術細節問 B。可以找：小丸工具箱和 HandBrake（單機壓指定大小）、AWS Elemental MediaConvert（雲端轉檔服務）、Netflix 依鏡頭切段編碼、ExCamera（NSDI 2017，用 Lambda 平行編碼）、我們自己的 fftoolbox（單機燒字幕）。引用前要自己查證 |
| 報告 3 Solution Overview | A 寫架構圖和雲端技術；C 寫應用介紹（從使用說明改） |
| 報告 4 Outcomes 和實驗 | 誰做的實驗誰寫：A 實驗 2、B 實驗 3、C 實驗 1 和 4；C 放功能截圖 |
| 報告 5 Mind Map | C |
| 報告 6 最花時間的部分 | 每人寫一段，C 整合 |
| 報告 7 團隊照片 | C 收集 |
| 報告整合、轉 PDF | C |
| 投影片 | 每人做自己負責的頁，C 統一排版 |
| 10 分鐘英文簡報 | 每人約 3 分半：C 講動機、相關研究、實驗 1 和成本；A 講架構、雲端技術、容錯；B 講演算法和實驗 3 |
| 5 分鐘 demo | A 操作雲端，用 OBS 或 Windows 內建錄影（Win+Alt+R）錄螢幕；C 照第六節的腳本確認每一段都有錄到 |
| 影片 | 不剪片：三人開一場 Google Meet 或 Teams，用內建錄影一次錄完 10 分鐘簡報，輪流分享自己那幾頁；講錯就重錄那個人的段落。B 用 ffmpeg 把簡報和 demo 接起來，要片頭字卡就用 Windows 內建的 Clipchamp |
| 交件 | C 上傳 YouTube、填表單、交 zip；個人報告每人自己交 |

## 八、每天工作表（12/14 到 12/23）

截止是 12/23，不是原本以為的 1 月初，原本 5 週的計畫要壓成 10 天。**12/14（一）先開會**：對照這張表看第 1 週做到哪，拍第一張討論照片。

| 日期 | A：雲端與控制機 | B：轉檔核心 | C：文件與實驗 | 當天結束要看到 |
| --- | --- | --- | --- | --- |
| **12/15–12/16**<br>（二、三）<br>跑通 | 範本加入 S3、SQS 和 dead-letter queue、DynamoDB、launch template；worker 群組先固定 2 台。範本卡住就先用主控台建、截圖留著，範本之後補。先不做網頁：寫一支送工作的小腳本（`aws s3 cp` 上傳、寫 DynamoDB、通知控制機切段） | worker：拉 SQS、下載、轉檔、上傳、更新 DynamoDB，ffmpeg 指令用 fftoolbox 的 `job.py` 組；切段（記下段落起點）和合併 | 寫 Motivation；查 Related Work 的工具和論文，開始做比較表；查實驗 4 要用的價格（EC2、NAT Gateway、ALB、S3、資料傳輸、MediaConvert） | 用指令上傳一支影片，雲端轉完能下載 |
| **12/17–12/18**<br>（四、五）<br>擴展與演算法 | worker 依佇列長度自動擴展（最多 7 台）；控制機群組和 ALB；CloudWatch 儀表板；上傳網頁和 API（選檔、指定大小、任務選單、字幕和字型上傳、缺字型提醒、看進度、下載）；壓測腳本 12/18 交給 C | 指定大小演算法；燒字幕：時間軸加回段落起點，在 EC2 上轉完合併，確認交界處沒問題；只轉音訊；VMAF 量測腳本；先用 3 支影片比較三種方法 | 實驗 4 成本表；Mind Map；網頁一上線就當使用者測，問題回報給 A；寫給社團同仁看的使用說明；學會在 CloudWatch 匯出 CSV、用試算表畫圖 | 在網頁上傳一支影片能轉完下載；丟一批影片，看得到 worker 自動加上去；演算法有初步數字 |
| **12/19–12/20**<br>（六、日）<br>實驗、錄 demo | 實驗 2：砍 worker、砍控制機、停掉一個 AZ；第一次陪 C 跑實驗 1；照第六節錄 demo 畫面 | 實驗 3：(a) 三種分配方法、(b) 段長、(d) 燒字幕的加速比；動作場景截圖並排 | 實驗 1：用壓測腳本跑 1 到 7 台（在主控台改 worker 台數），畫加速比和自動擴展的圖；在旁邊對 demo 腳本，確認每段都有錄到 | 所有圖表做好、demo 錄好；**程式凍結，不再加功能** |
| **12/21**<br>（一）<br>寫報告 | 用 draw.io 畫正式架構圖；寫架構、雲端技術、實驗 2 | 寫演算法、實驗 3；幫 C 檢查 Related Work 的技術描述 | Related Work 定稿；寫應用介紹、實驗 1 和 4；整合「最花時間的部分」；整合報告和投影片 | 英文報告和投影片初稿 |
| **12/22**<br>（二）<br>錄影 | 三人一起開 Google Meet 錄簡報；寫個人報告 | 一起錄簡報；用 ffmpeg 把簡報和 demo 接成 15 分鐘；寫個人報告 | 一起錄簡報；報告轉 PDF，檢查至少 5 頁、12 號字；寫個人報告 | 影片接好、報告 PDF 定稿 |
| **12/23**<br>（三）<br>交件 | 確認所有資源都刪了 | 檢查影片和報告有沒有錯字、數字對不對 | **中午前**上傳 YouTube，用沒登入的瀏覽器確認看得到；填 Google 表單；投影片和報告壓 zip 上傳 | 每人交個人報告（學號_姓名）。**23:30 截止** |
| **12/24–12/28** | 互評 5 組 | 互評 5 組 | 互評 5 組 | 每個人都要交，沒交扣 10 分 |

**要注意的地方**

- 每天晚上在群組回報當天的檢查點有沒有到。沒到就照第十節的順序砍，不要拖到最後一天。
- Related Work、Motivation、Mind Map 不需要實驗數據，12/17 起有空檔就先寫，不要全部擠到 12/21。
- A 的範本 12/16 前要能建出 SQS 和 worker 群組，B 才能在雲端測試。範本還沒好之前，B 先用主控台手動建一個 SQS、一台 EC2 測。
- B 量到的「最慢一段」決定 SQS 的 visibility timeout，A 寫範本時要用。
- A 的壓測腳本 12/18 要交給 C，12/19 開始三個人的實驗都會用到。A 忙不過來，壓測腳本就交給 B。
- C 不寫程式、不剪片。實驗 1 要在主控台改台數、匯出數據，A 第一次要陪著做，之後 C 自己跑。
- 控制機接手卡住的工作是選配，沒做的話實驗 2 就不砍控制機。
- 時間不夠，下面這些改成選配：實驗 3(c) 機型比較、Lambda worker、錄 CloudFormation 建立和刪除的畫面、筆電和雲端比賽。

## 九、檢查清單

### 基本分：一定要做

- [ ] 另開一個新的 AI 對話專門討論這個專案，最後上傳紀錄（加 1%，問助教傳到哪裡）
- [ ] 三人都進得去 Learner Lab，記下預算
- [ ] Auto Scaling 最大值寫死 7 台，每天結束前期望台數設 0、刪掉 NAT Gateway 和 ALB
- [ ] 上傳影片、指定大小、拿到成品，整個流程能跑
- [ ] 至少一個實驗的圖表
- [ ] 英文投影片、英文報告 PDF（主報告至少 5 頁）
- [ ] 15 分鐘影片：10 分鐘英文簡報加 5 分鐘 demo，每個人都有講，不用 AI 配音
- [ ] Mind Map（換了題目，一定要有）
- [ ] 每次開會都拍照（報告的 Team Interaction Photos）
- [ ] 12/23 23:30 前：YouTube 連結填表單、zip 上傳、每人交個人報告
- [ ] 12/28 前每個人互評 5 組

### 中上：比一般組好

- [ ] VPC 跨兩個 AZ，public／private subnet 分開，兩個 NAT Gateway
- [ ] S3、DynamoDB 的 gateway endpoint
- [ ] Auto Scaling 依佇列長度擴展
- [ ] 四個實驗都做完
- [ ] CloudWatch 儀表板
- [ ] Related Work 的比較表

### 高分：拉開差距

- [ ] 依複雜度分配位元，和單機、平均分配比較（原創性的核心）
- [ ] 段長的取捨分析
- [ ] 燒 karaoke 特效字幕也能切段平行，段落交界處字幕不會錯開
- [ ] 砍 worker、砍控制機、砍 AZ 都能自動恢復，沒有段落遺失或重複
- [ ] CloudFormation 一個範本建好整套環境、刪 stack 全部拆掉
- [ ] demo 好看、好懂（同學排名和最受歡迎獎靠這個）

### 選配：時間夠再做

- [ ] 實驗 3(c)：c5.large、m5.large、t3.large 長時間滿載比較
- [ ] Lambda 當 worker，和 EC2 比較（Lambda 最多 10 個同時跑）
- [ ] demo 裡筆電和雲端比賽
- [ ] H.265、AV1 等其他編碼器的比較

## 十、優先順序

時間有限就照這個順序做，後面的先砍：

1. 雲端流程跑通：S3、SQS、固定台數的 worker、合併（12/16）
2. VPC、兩個 NAT Gateway、gateway endpoint、security group（架構圖就要有）
3. Auto Scaling 和 CloudWatch 儀表板
4. 實驗 1：加速比和自動擴展
5. 指定大小演算法和實驗 3(a)（原創性佔 15%）
6. 燒錄字幕（demo 的主角）和實驗 3(d)；只轉音訊順便做
7. 實驗 2：至少要有砍 worker
8. 實驗 4：成本分析（大多是用價目表算，半天就能做完）
9. 錄 demo
10. CloudFormation 完整版（越早做越省 Learner Lab 預算）
11. 上傳網頁做漂亮一點
12. 選配

報告、投影片、影片不在這個順序裡：不管程式做到哪，12/21 一定要開始寫，12/22 一定要錄。

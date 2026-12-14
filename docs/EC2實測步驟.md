# EC2 實測步驟：單機轉檔要多久

由 B 做：開一台 c5.large，跑 [scripts/bench.sh](../scripts/bench.sh)，量出單機轉檔和切段各要多久。大概 1 到 2 小時，c5.large 每小時約 0.09 美元。

## 1. 開機器（EC2 主控台）

先確認右上角的區域是 **us-east-1（N. Virginia）**。

**EC2 → Launch instance**，設定如下：

| 項目 | 選什麼 |
| --- | --- |
| Name | `ffmpeg-bench` |
| AMI | Ubuntu Server 24.04 LTS |
| Instance type | **c5.large** |
| Key pair | vockey（用 Session Manager 連線的話可以不選） |
| Network | 預設 VPC、public subnet、Auto-assign public IP 打開（要上網下載影片） |
| Security group | 新建，**不加任何 inbound 規則**（Session Manager 不需要開 port） |
| Storage | 30 GB gp3 |
| Advanced details → IAM instance profile | **LabInstanceProfile** |

按 Launch，等 2 到 3 分鐘。

## 2. 連進去

選這台機器 → **Connect → Session Manager → Connect**。如果顯示不能連，再等 1 到 2 分鐘重新整理。

進去後先開 tmux。Session Manager 閒置約 20 分鐘會自動斷線，用 tmux 斷線了程式也不會停：

```bash
tmux new -s bench
# 斷線後重連：tmux attach -t bench
```

## 3. 安裝 ffmpeg、準備影片

```bash
sudo apt update && sudo apt install -y ffmpeg
nproc                                     # 應該是 2
ffmpeg -hide_banner -filters | grep vmaf  # 有出現 libvmaf 才能量畫質
mkdir -p ~/bench && cd ~/bench

# Big Buck Bunny 1080p（Blender 官方，CC 授權）
wget http://download.blender.org/peach/bigbuckbunny_movies/big_buck_bunny_1080p_h264.mov

# 剪出 1 分鐘
ffmpeg -ss 60 -i big_buck_bunny_1080p_h264.mov -t 60 -c:v copy -c:a aac clip1080.mp4

# 4K 版：先用 1080p 放大，測負載用（正式實驗再換真正的 4K 素材）
ffmpeg -i clip1080.mp4 -vf scale=3840:2160 -c:v libx264 -preset veryfast -crf 18 -c:a copy clip4k.mp4
```

## 4. 放上計時腳本

在終端機打 `cat > bench.sh <<'EOF'`，按 Enter，貼上 [scripts/bench.sh](../scripts/bench.sh) 的全部內容，最後單獨一行打 `EOF` 再按 Enter。

## 5. 跑這幾組

```bash
bash bench.sh clip1080.mp4 medium 3000k
bash bench.sh clip1080.mp4 veryfast 3000k
bash bench.sh clip1080.mp4 slow 3000k
bash bench.sh clip4k.mp4 medium 12000k
```

3000k 大約等於「1 分鐘壓到 25 MB」。跑完再量一次合併成品的畫質。這步在 2 vCPU 上會跑好幾分鐘：

```bash
ffmpeg -hide_banner -i work_clip1080_medium/final.mp4 -i clip1080.mp4 -lavfi "[0:v][1:v]libvmaf" -f null - 2>&1 | grep "VMAF score"
```

最後把 `final.mp4` 拉到最前面和段落交界處，確認畫面沒有跳格、聲音沒有對不上。

## 6. 記錄成這張表

| 影片 | preset | 整支兩階段 | 切段 | 每段平均 | 最慢一段 | 段落加總 | 合併 | 檔案大小 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1080p | veryfast | | | | | | | |
| 1080p | medium | | | | | | | |
| 1080p | slow | | | | | | | |
| 4K | medium | | | | | | | |

## 7. 這些數字要拿來決定什麼

- **用哪個 preset**：選「單台轉 1 分鐘影片要 1 到 2 分鐘以上」的那個。太快的話，自動擴展還沒加上機器，工作就做完了。新機器開機加安裝大概要 2 到 3 分鐘。
- **實驗要丟多少影片**：總工作量（影片數 × 整支時間）最好有 30 分鐘以上，才看得到 worker 一台台加上去。
- **SQS 的 visibility timeout**：設成「最慢一段」的 2 到 3 倍。
- **切段的額外成本**：段落加總和整支兩階段的時間差，就是切段多花的時間。這個數字報告裡會用到。

## 8. 收工

- 不再用了就 **Terminate**（終止）。之後還要用就 **Stop**（停止）。
- 停止的機器下次開 lab 會被自動重新啟動、繼續扣錢，開 lab 後記得再停一次。

筆電要量對照的話，`bench.sh` 也能在筆電上跑（用 Git Bash 或 WSL）。但 libx264 會把 CPU 吃滿好幾分鐘，挑不用電腦的時候跑。

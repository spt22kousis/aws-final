#!/bin/bash
# 機器開機時由 user data 呼叫（見 infra/compute.yaml）：bash /opt/app/deploy/bootstrap.sh worker|control
# 之前 user data 已經寫好 /etc/transcode.env，並把 repo clone 到 /opt/app。
# 輸出會進 /var/log/cloud-init-output.log。
set -euxo pipefail
ROLE="${1:?用法：bootstrap.sh worker|control}"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ffmpeg git tmux curl
snap install aws-cli --classic || true          # 匯出 CloudWatch 數據、上傳結果用；裝不起來不影響轉檔

# fftoolbox：只用到不依賴 Qt 的模組（字幕、字型檢查），用 PYTHONPATH 匯入
if [ ! -d /opt/fftoolbox ]; then
  git clone --depth 1 https://github.com/spt22kousis/fftoolbox.git /opt/fftoolbox
fi

# uv 和 Python 3.13 裝在固定位置，systemd 直接用 /opt/app/.venv 裡的 python
export UV_INSTALL_DIR=/usr/local/bin UV_PYTHON_INSTALL_DIR=/opt/uv-python UV_CACHE_DIR=/var/cache/uv
if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
cd /opt/app
uv sync --frozen --no-dev

# 讓 Session Manager 進來的人直接有環境變數
cat > /etc/profile.d/transcode.sh <<'EOF'
set -a; . /etc/transcode.env; set +a
EOF

if [ "$ROLE" = control ]; then
  UNITS="api control"
else
  UNITS="worker"
fi
for u in $UNITS; do
  install -m 644 "deploy/$u.service" "/etc/systemd/system/$u.service"
done
systemctl daemon-reload
# shellcheck disable=SC2086
systemctl enable --now $UNITS
echo "bootstrap $ROLE 完成"

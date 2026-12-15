"""在筆電上跑一整套假的雲端：moto 模擬 S3、SQS、DynamoDB，加上 API、控制機、worker 各一個程式。
改完程式想在瀏覽器裡從頭試一次時用。

    uv run --with "moto[server]" python scripts/devstack.py
    然後打開 http://127.0.0.1:8000

用小影片試就好：worker 真的會用 libx264 轉檔（預設 PRESET=ultrafast、段長 2 秒）。
fftoolbox 要放在 repo 旁邊（../fftoolbox），或設 FFTOOLBOX_PATH。按 Ctrl+C 全部停掉。
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MOTO_PORT = int(os.environ.get("MOTO_PORT", "5055"))
API_PORT = int(os.environ.get("API_PORT", "8000"))
WORKERS = int(os.environ.get("WORKERS", "2"))


def main() -> int:
    from moto.server import ThreadedMotoServer

    srv = ThreadedMotoServer(ip_address="127.0.0.1", port=MOTO_PORT)
    srv.start()
    fft = os.environ.get("FFTOOLBOX_PATH", str(REPO.parent / "fftoolbox"))
    env = {**os.environ, "AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing",
           "AWS_DEFAULT_REGION": "us-east-1", "AWS_ENDPOINT_URL": f"http://127.0.0.1:{MOTO_PORT}",
           "PRESET": os.environ.get("PRESET", "ultrafast"),
           "SEGMENT_SECONDS": os.environ.get("SEGMENT_SECONDS", "2"),
           "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "PYTHONPATH": fft}
    os.environ.update(env)

    import boto3
    s3 = boto3.client("s3")
    s3.create_bucket(Bucket="tc-in")
    s3.create_bucket(Bucket="tc-out")
    s3.put_bucket_cors(Bucket="tc-in", CORSConfiguration={"CORSRules": [
        {"AllowedMethods": ["PUT"], "AllowedOrigins": ["*"], "AllowedHeaders": ["*"]}]})
    boto3.client("dynamodb").create_table(
        TableName="tc-jobs", BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": "job_id", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "job_id", "KeyType": "HASH"}])
    queue = boto3.client("sqs").create_queue(QueueName="tc-seg", Attributes={"VisibilityTimeout": "180"})
    env |= {"IN_BUCKET": "tc-in", "OUT_BUCKET": "tc-out", "JOBS_TABLE": "tc-jobs",
            "SEG_QUEUE_URL": queue["QueueUrl"]}

    py = sys.executable
    procs = [subprocess.Popen([py, "-m", "flask", "--app", "app.api", "run", "--port", str(API_PORT)],
                              cwd=REPO, env=env),
             subprocess.Popen([py, "-m", "app.control"], cwd=REPO, env=env)]
    procs += [subprocess.Popen([py, "-m", "app.worker"], cwd=REPO, env=env) for _ in range(WORKERS)]
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{API_PORT}/api/health", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    print(f"\n開好了：http://127.0.0.1:{API_PORT}　（Ctrl+C 停止）\n", flush=True)
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            p.terminate()
        srv.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())

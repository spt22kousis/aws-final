"""三個程式（API、控制機、worker）共用的設定、AWS client 和 DynamoDB 小工具。

設定都從環境變數讀（機器上是 /etc/transcode.env，見 README 第二節「共用約定」）。
client 第一次用到才建立，測試時可以先設好環境變數、開好 moto，再呼叫 reset()。
"""

from __future__ import annotations

import functools
import os
import time
from decimal import Decimal

import boto3
from botocore.config import Config


def setting(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"沒有設定環境變數 {name}（機器上應該寫在 /etc/transcode.env）")
    return value


def region() -> str:
    return os.environ.get("AWS_DEFAULT_REGION", "us-east-1")


def in_bucket() -> str:
    return setting("IN_BUCKET")


def out_bucket() -> str:
    return setting("OUT_BUCKET")


def queue_url() -> str:
    return setting("SEG_QUEUE_URL")


@functools.cache
def s3():
    return boto3.client("s3", region_name=region(), config=Config(signature_version="s3v4"))


@functools.cache
def sqs():
    return boto3.client("sqs", region_name=region())


@functools.cache
def cloudwatch():
    return boto3.client("cloudwatch", region_name=region())


@functools.cache
def table():
    return boto3.resource("dynamodb", region_name=region()).Table(setting("JOBS_TABLE"))


def reset() -> None:
    """清掉快取的 client（測試用）。"""
    for f in (s3, sqs, cloudwatch, table):
        f.cache_clear()


# ---------- DynamoDB 的型別 ----------

def num(x) -> Decimal | None:
    """寫進 DynamoDB 的數字要用 Decimal，不能用 float。"""
    return None if x is None else Decimal(str(x))


def plain(x):
    """DynamoDB 讀出來的 Decimal、set 轉成 JSON 能用的型別。"""
    if isinstance(x, Decimal):
        return int(x) if x == x.to_integral_value() else float(x)
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, set):
        return sorted(plain(v) for v in x)
    if isinstance(x, list):
        return [plain(v) for v in x]
    return x


def now() -> Decimal:
    return num(round(time.time(), 3))


# ---------- S3 路徑（README「共用約定」） ----------

def idx(i: int) -> str:
    return f"{int(i):03d}"


def input_key(job_id: str, name: str, role: str) -> str:
    return f"jobs/{job_id}/input/{'fonts/' if role == 'font' else ''}{name}"


def fonts_prefix(job_id: str) -> str:
    return f"jobs/{job_id}/input/fonts/"


def audio_key(job_id: str) -> str:
    return f"jobs/{job_id}/audio.m4a"


def seg_key(job_id: str, i: int) -> str:
    return f"jobs/{job_id}/seg/{idx(i)}.mp4"


def enc_key(job_id: str, i: int) -> str:
    return f"jobs/{job_id}/enc/{idx(i)}.mp4"


def file_of(job: dict, role: str) -> str | None:
    for f in job.get("files") or []:
        if f.get("role") == role:
            return f["name"]
    return None


def font_names(job: dict) -> list[str]:
    return [f["name"] for f in job.get("files") or [] if f.get("role") == "font"]


def set_fields(job_id: str, fields: dict, expect_status: str | None = None) -> bool:
    """SET 多個欄位（同時更新 updated_at）。給 expect_status 時，狀態不符就不改、回傳 False。"""
    fields = {**fields, "updated_at": now()}
    names = {f"#k{i}": k for i, k in enumerate(fields)}
    values = {f":v{i}": v for i, v in enumerate(fields.values())}
    expr = "SET " + ", ".join(f"#k{i} = :v{i}" for i in range(len(fields)))
    kw = {"Key": {"job_id": job_id}, "UpdateExpression": expr,
          "ExpressionAttributeNames": names, "ExpressionAttributeValues": values}
    if expect_status is not None:
        kw["ConditionExpression"] = "#st = :expect"
        kw["ExpressionAttributeNames"]["#st"] = "status"
        kw["ExpressionAttributeValues"][":expect"] = expect_status
    try:
        table().update_item(**kw)
    except table().meta.client.exceptions.ConditionalCheckFailedException:
        return False
    return True


def fail(job_id: str, error: str) -> None:
    set_fields(job_id, {"status": "failed", "error": str(error)[:1000], "finished_at": now()})
    print(f"[{job_id}] failed: {error}", flush=True)


def get_job(job_id: str) -> dict | None:
    return table().get_item(Key={"job_id": job_id}, ConsistentRead=True).get("Item")

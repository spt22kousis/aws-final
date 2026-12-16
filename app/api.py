"""控制機上的 API 和上傳網頁（README 第二節「API」）。

執行：gunicorn -w 4 -b 0.0.0.0:8000 app.api:app
本機試：uv run flask --app app.api run --port 8000
"""

from __future__ import annotations

import re
import shutil
import tempfile
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from . import common as c

app = Flask(__name__, static_folder="static")
app.json.ensure_ascii = False

TASKS = {"transcode", "subtitle", "audio"}
ROLES = {"video", "subtitle", "font"}
METHODS = {"complexity", "uniform"}
BAD_NAME = re.compile(r"[\\/\x00-\x1f]|^\.\.?$")
PUBLIC_FIELDS = ("job_id", "task", "method", "status", "phase", "segments_total", "created_at",
                 "started_at", "finished_at", "target_mb", "video_kbps", "duration", "output_bytes", "error")


class BadRequest(Exception):
    def __init__(self, msg: str, code: int = 400):
        super().__init__(msg)
        self.code = code


@app.errorhandler(BadRequest)
def _bad(e: BadRequest):
    return jsonify({"error": str(e)}), e.code


def _number(body: dict, key: str, lo: float, hi: float) -> float | None:
    v = body.get(key)
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise BadRequest(f"{key} 要是數字") from None
    if not lo <= v <= hi:
        raise BadRequest(f"{key} 要在 {lo} 到 {hi} 之間")
    return v


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/jobs")
def create_job():
    body = request.get_json(silent=True) or {}
    task = body.get("task")
    if task not in TASKS:
        raise BadRequest("task 要是 transcode、subtitle 或 audio")
    files = body.get("files") or []
    names = set()
    for f in files:
        name, role = f.get("name") or "", f.get("role")
        if role not in ROLES or not name or BAD_NAME.search(name) or len(name) > 200:
            raise BadRequest(f"檔名或角色不對：{f}")
        if name in names:
            raise BadRequest(f"檔名重複：{name}")
        names.add(name)
    roles = [f["role"] for f in files]
    if roles.count("video") != 1:
        raise BadRequest("要剛好一個影片檔（role=video）")
    if task == "subtitle" and roles.count("subtitle") != 1:
        raise BadRequest("燒錄字幕要剛好一個字幕檔（role=subtitle）")
    if task != "subtitle" and ("subtitle" in roles or "font" in roles):
        raise BadRequest("只有燒錄字幕才能上傳字幕和字型")

    target_mb = _number(body, "target_mb", 0.1, 10000)
    video_kbps = _number(body, "video_kbps", 50, 100000)
    if task == "audio":
        target_mb = video_kbps = None          # 只轉音訊不用指定
    elif (target_mb is None) == (video_kbps is None):
        raise BadRequest("要指定大小（target_mb）或視訊位元率（video_kbps），二選一")
    method = body.get("method") or "complexity"
    if method not in METHODS:
        raise BadRequest("method 要是 complexity 或 uniform")
    segment_seconds = _number(body, "segment_seconds", 1, 600)
    alpha = _number(body, "alpha", 0, 3)

    job_id = uuid.uuid4().hex[:12]
    item = {"job_id": job_id, "task": task, "method": method, "files": files, "status": "created",
            "created_at": c.now(), "updated_at": c.now()}
    for k, v in (("target_mb", target_mb), ("video_kbps", video_kbps),
                 ("segment_seconds", segment_seconds), ("alpha", alpha)):
        if v is not None:
            item[k] = c.num(v)
    c.table().put_item(Item=item)

    uploads = [{
        "name": f["name"], "role": f["role"],
        # 不指定 ContentType：瀏覽器和壓測腳本送的 Content-Type 不一樣，簽進去會變 403
        "url": c.s3().generate_presigned_url(
            "put_object", ExpiresIn=3600,
            Params={"Bucket": c.in_bucket(), "Key": c.input_key(job_id, f["name"], f["role"])}),
    } for f in files]
    return {"job_id": job_id, "uploads": uploads}, 201


def _require_job(job_id: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{12}", job_id):
        raise BadRequest("找不到這個工作", 404)
    job = c.get_job(job_id)
    if not job:
        raise BadRequest("找不到這個工作", 404)
    return job


def _missing_uploads(job: dict) -> list[str]:
    missing = []
    for f in job.get("files") or []:
        try:
            c.s3().head_object(Bucket=c.in_bucket(), Key=c.input_key(job["job_id"], f["name"], f["role"]))
        except c.s3().exceptions.ClientError:
            missing.append(f["name"])
    return missing


@app.post("/api/jobs/<job_id>/start")
def start_job(job_id: str):
    job = _require_job(job_id)
    if job["status"] != "created":
        raise BadRequest(f"工作已經開始過了（{job['status']}）", 409)
    missing = _missing_uploads(job)
    if missing:
        raise BadRequest("這些檔案還沒上傳：" + "、".join(missing))
    if not c.set_fields(job_id, {"status": "queued", "started_at": c.now()}, expect_status="created"):
        raise BadRequest("工作已經開始過了", 409)
    return {"job_id": job_id, "status": "queued"}, 202


@app.get("/api/jobs/<job_id>")
def get_job(job_id: str):
    j = c.plain(_require_job(job_id))
    out = {k: j.get(k) for k in PUBLIC_FIELDS}
    out["segments_done"] = len(j.get("encoded") or [])
    out["probe_done"] = len(j.get("probe_bytes") or {})
    out["download_url"] = None
    if j.get("status") == "done" and j.get("output_key"):
        out["download_url"] = c.s3().generate_presigned_url(
            "get_object", ExpiresIn=3600, Params={"Bucket": c.out_bucket(), "Key": j["output_key"]})
    return out


@app.get("/api/jobs/<job_id>/fonts")
def check_fonts(job_id: str):
    """列出字幕用到的字型，以及有沒有上傳（或內嵌在字幕裡）。只看上傳的，不看伺服器的系統字型。"""
    job = _require_job(job_id)
    sub = c.file_of(job, "subtitle")
    if not sub:
        raise BadRequest("這個工作沒有字幕檔")
    try:
        from fftoolbox.ass_fonts import FontIndex
        from fftoolbox.ass_fonts import check_fonts as fft_check
    except ImportError:
        raise BadRequest("伺服器上沒有 fftoolbox（PYTHONPATH）", 501) from None

    work = Path(tempfile.mkdtemp(prefix="tc-fonts-"))
    try:
        ass = work / sub
        try:
            c.s3().download_file(c.in_bucket(), c.input_key(job_id, sub, "subtitle"), str(ass))
        except c.s3().exceptions.ClientError:
            raise BadRequest("字幕檔還沒上傳") from None
        fonts = work / "fonts"
        fonts.mkdir()
        for name in c.font_names(job):
            try:
                c.s3().download_file(c.in_bucket(), c.input_key(job_id, name, "font"), str(fonts / name))
            except c.s3().exceptions.ClientError:
                pass  # 還沒傳上來的字型就當作沒有
        result = fft_check(ass, fonts, index=FontIndex())   # 空的 index = 不看系統字型
        return {
            "encoding": result.encoding,
            "dialogue_count": result.dialogue_count,
            "fonts": [{"name": f.usage.name, "lines": f.usage.lines, "found": f.found} for f in result.fonts],
            "missing": [f.usage.name for f in result.missing],
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)

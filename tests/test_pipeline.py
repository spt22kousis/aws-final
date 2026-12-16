"""用 moto 模擬 S3、SQS、DynamoDB，在本機跑完整流程：API 建立 → 上傳 → 開始 → 控制機切段
→ worker 量複雜度 → 控制機分配 → worker 轉檔 → 控制機合併 → 下載。ffmpeg 是真的在跑（小測試片）。"""

from __future__ import annotations

import os

import pytest

from conftest import mean_luma, needs_ffmpeg, needs_fftoolbox

moto = pytest.importorskip("moto")


@pytest.fixture
def aws(monkeypatch, tmp_path):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("PRESET", "ultrafast")
    monkeypatch.setenv("SEGMENT_SECONDS", "2")
    with moto.mock_aws():
        import boto3

        from app import common as c
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="tc-in")
        s3.create_bucket(Bucket="tc-out")
        ddb = boto3.client("dynamodb", region_name="us-east-1")
        ddb.create_table(TableName="tc-jobs", BillingMode="PAY_PER_REQUEST",
                         AttributeDefinitions=[{"AttributeName": "job_id", "AttributeType": "S"}],
                         KeySchema=[{"AttributeName": "job_id", "KeyType": "HASH"}])
        q = boto3.client("sqs", region_name="us-east-1").create_queue(
            QueueName="tc-seg", Attributes={"VisibilityTimeout": "180"})
        monkeypatch.setenv("IN_BUCKET", "tc-in")
        monkeypatch.setenv("OUT_BUCKET", "tc-out")
        monkeypatch.setenv("JOBS_TABLE", "tc-jobs")
        monkeypatch.setenv("SEG_QUEUE_URL", q["QueueUrl"])
        c.reset()
        from app.api import app
        yield {"client": app.test_client(), "s3": s3, "c": c}
        c.reset()


def submit(aws, task, files: dict[str, tuple[str, bytes]], **extra) -> str:
    """files：{檔名: (role, 內容)}。用 API 建立工作、上傳（直接 put_object，代替預先簽名網址）、開始。"""
    cl = aws["client"]
    body = {"task": task, "files": [{"name": n, "role": r} for n, (r, _) in files.items()], **extra}
    r = cl.post("/api/jobs", json=body)
    assert r.status_code == 201, r.get_json()
    job = r.get_json()
    assert {u["name"] for u in job["uploads"]} == set(files)
    assert all("X-Amz-Signature" in u["url"] for u in job["uploads"])
    # 還沒上傳就開始 → 400
    if files:
        assert cl.post(f"/api/jobs/{job['job_id']}/start").status_code == 400
    c = aws["c"]
    for n, (role, data) in files.items():
        aws["s3"].put_object(Bucket="tc-in", Key=c.input_key(job["job_id"], n, role), Body=data)
    r = cl.post(f"/api/jobs/{job['job_id']}/start")
    assert r.status_code == 202, r.get_json()
    assert cl.post(f"/api/jobs/{job['job_id']}/start").status_code == 409   # 不能開始兩次
    return job["job_id"]


def run_until_done(aws, job_id, rounds=40) -> dict:
    from app import control, worker
    for _ in range(rounds):
        control.run_once()
        while worker.poll_once(wait_seconds=0):
            pass
        j = aws["client"].get(f"/api/jobs/{job_id}").get_json()
        if j["status"] in ("done", "failed"):
            return j
    raise AssertionError(f"沒有跑完：{j}")


def download(aws, j, path):
    key = aws["c"].get_job(j["job_id"])["output_key"]
    aws["s3"].download_file("tc-out", key, str(path))
    return path


@needs_ffmpeg
def test_transcode_complexity(aws, media, tmp_path):
    job_id = submit(aws, "transcode", {"clip.mp4": ("video", media["clip"].read_bytes())}, target_mb=0.5)
    j = run_until_done(aws, job_id)
    assert j["status"] == "done", j
    assert j["segments_total"] == 4 and j["segments_done"] == 4
    assert j["download_url"]
    item = aws["c"].plain(aws["c"].get_job(job_id))
    assert item["bitrates"]["003"] > item["bitrates"]["000"]    # 複雜的段分到比較多
    out = download(aws, j, tmp_path / "out.mp4")
    from app import encode
    info = encode.probe(out)
    assert info.has_audio and info.duration == pytest.approx(8, abs=0.15)
    assert out.stat().st_size == pytest.approx(0.5e6, rel=0.25)
    assert item["output_key"].endswith("clip_enc.mp4")


@needs_ffmpeg
def test_transcode_bitrate(aws, media):
    """指定視訊位元率：平均（依段長加權）等於指定值，複雜的段還是分到比較多。"""
    job_id = submit(aws, "transcode", {"clip.mp4": ("video", media["clip"].read_bytes())}, video_kbps=300)
    j = run_until_done(aws, job_id)
    assert j["status"] == "done", j
    assert j["video_kbps"] == 300 and j["target_mb"] is None and j["duration"]
    item = aws["c"].plain(aws["c"].get_job(job_id))
    rates = [item["bitrates"][aws["c"].idx(i)] for i in range(4)]
    durs = item["seg_durations"]
    assert sum(r * d for r, d in zip(rates, durs)) / sum(durs) == pytest.approx(300, rel=0.02)
    assert rates[3] > rates[0]


@needs_ffmpeg
def test_transcode_bitrate_uniform(aws, media):
    job_id = submit(aws, "transcode", {"clip.mp4": ("video", media["clip"].read_bytes())},
                    video_kbps=300, method="uniform")
    assert run_until_done(aws, job_id)["status"] == "done"
    item = aws["c"].plain(aws["c"].get_job(job_id))
    assert set(item["bitrates"].values()) == {300}


@needs_ffmpeg
def test_transcode_uniform(aws, media):
    job_id = submit(aws, "transcode", {"clip.mp4": ("video", media["clip"].read_bytes())},
                    target_mb=0.5, method="uniform")
    j = run_until_done(aws, job_id)
    assert j["status"] == "done"
    item = aws["c"].plain(aws["c"].get_job(job_id))
    assert len(set(item["bitrates"].values())) == 1
    assert item["probe_bytes"] == {}            # 平均分配不用量複雜度


@needs_ffmpeg
@needs_fftoolbox
def test_subtitle_with_font_check(aws, media, tmp_path):
    job_id = submit(aws, "subtitle", {"clip.mp4": ("video", media["clip"].read_bytes()),
                                      "sub.ass": ("subtitle", media["ass"].read_bytes())}, target_mb=0.5)
    r = aws["client"].get(f"/api/jobs/{job_id}/fonts")
    assert r.status_code == 200, r.get_json()
    fonts = r.get_json()
    assert fonts["dialogue_count"] == 1
    assert fonts["missing"] == ["Arial"]        # 只看上傳的字型，不看系統字型
    j = run_until_done(aws, job_id)
    assert j["status"] == "done", j
    out = download(aws, j, tmp_path / "out.mp4")
    assert mean_luma(out, 3.0) > 60 and mean_luma(out, 1.0) < 30
    assert aws["c"].get_job(job_id)["output_key"].endswith("clip_sub.mp4")


@needs_ffmpeg
def test_audio_only(aws, media):
    job_id = submit(aws, "audio", {"clip.mp4": ("video", media["clip"].read_bytes())})
    j = run_until_done(aws, job_id)
    assert j["status"] == "done", j
    assert j["segments_done"] == 1
    assert aws["c"].get_job(job_id)["output_key"].endswith("clip_aac.mp4")


@needs_ffmpeg
def test_target_too_small_fails(aws, media):
    job_id = submit(aws, "transcode", {"clip.mp4": ("video", media["clip"].read_bytes())}, target_mb=0.1)
    j = run_until_done(aws, job_id)
    assert j["status"] == "failed" and "太小" in j["error"]


@needs_ffmpeg
def test_new_control_takes_over_stuck_split(aws, media):
    """上一台控制機切到一半就掛了（狀態停在 splitting），新控制機的迴圈要能接手做完。"""
    job_id = submit(aws, "transcode", {"clip.mp4": ("video", media["clip"].read_bytes())}, target_mb=0.5)
    aws["c"].set_fields(job_id, {"status": "splitting"})
    j = run_until_done(aws, job_id)
    assert j["status"] == "done"


@needs_ffmpeg
def test_duplicate_messages_are_harmless(aws, media):
    """SQS 可能把同一段送兩次（worker 被砍、重送）：結果要一樣，段數不能多算。"""
    from app import control, worker
    job_id = submit(aws, "transcode", {"clip.mp4": ("video", media["clip"].read_bytes())}, target_mb=0.5)
    control.run_once()                                   # 切段，送出 4 則 probe
    job = aws["c"].get_job(job_id)
    control.send_messages(control.segment_messages(job, "probe", [0, 1]))   # 多送兩則重複的
    j = run_until_done(aws, job_id)
    assert j["status"] == "done" and j["segments_done"] == 4
    assert len(aws["c"].get_job(job_id)["probe_bytes"]) == 4


def test_api_rejects_bad_requests(aws):
    cl = aws["client"]
    assert cl.post("/api/jobs", json={"task": "nope", "files": []}).status_code == 400
    assert cl.post("/api/jobs", json={"task": "transcode", "files": [{"name": "a.mp4", "role": "video"}]}
                   ).status_code == 400                                  # 沒有 target_mb
    assert cl.post("/api/jobs", json={"task": "transcode", "target_mb": 5, "video_kbps": 2000,
                                      "files": [{"name": "a.mp4", "role": "video"}]}
                   ).status_code == 400                                  # 大小和位元率只能選一個
    assert cl.post("/api/jobs", json={"task": "transcode", "video_kbps": 10,
                                      "files": [{"name": "a.mp4", "role": "video"}]}
                   ).status_code == 400                                  # 位元率太低
    assert cl.post("/api/jobs", json={"task": "transcode", "target_mb": 5,
                                      "files": [{"name": "../a.mp4", "role": "video"}]}).status_code == 400
    assert cl.post("/api/jobs", json={"task": "subtitle", "target_mb": 5,
                                      "files": [{"name": "a.mp4", "role": "video"}]}).status_code == 400
    assert cl.get("/api/jobs/zzz").status_code == 404
    assert cl.get("/api/health").get_json() == {"ok": True}
    assert cl.get("/").status_code == 200

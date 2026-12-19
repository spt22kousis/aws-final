"""encode.py：切段、量複雜度、分配、兩階段編碼、燒字幕的時間軸、合併。"""

from __future__ import annotations

import subprocess

import pytest

from app import encode
from conftest import mean_luma, needs_ffmpeg, needs_fftoolbox


def test_allocate_gives_more_to_complex_segments():
    kbps = encode.allocate([100, 300], [10, 10], target_mb=10, audio_bytes=0, alpha=1.0, overhead=0)
    assert kbps[1] == pytest.approx(3 * kbps[0], rel=0.01)
    # 總位元數剛好等於目標
    assert sum(k * 1000 * 10 for k in kbps) == pytest.approx(10 * 8e6, rel=0.001)


def test_allocate_alpha_zero_is_uniform():
    a = encode.allocate([100, 900], [5, 5], target_mb=5, audio_bytes=0, alpha=0, overhead=0)
    u = encode.allocate_uniform([5, 5], target_mb=5, audio_bytes=0, overhead=0)
    assert a == u


def test_allocate_bits_keeps_average_bitrate():
    durations = [10, 10, 4]
    kbps = encode.allocate_bits([100, 500, 80], durations, encode.bitrate_bits(2000, durations), alpha=1.0)
    assert sum(k * d for k, d in zip(kbps, durations)) / sum(durations) == pytest.approx(2000, rel=0.01)
    assert kbps[1] > kbps[0]


def test_allocate_target_too_small():
    with pytest.raises(encode.EncodeError):
        encode.allocate([1, 1], [10, 10], target_mb=0.1, audio_bytes=200_000)


def test_level_for():
    assert encode.level_for(1920, 1080) == "4.1"
    assert encode.level_for(3840, 2160) == "5.1"


@needs_ffmpeg
def test_split_probe_encode_merge(media, tmp_path):
    clip = media["clip"]
    info = encode.probe(clip)
    assert info.has_video and info.has_audio and info.duration == pytest.approx(8, abs=0.1)

    segs = encode.split(clip, tmp_path / "seg", seconds=2)
    assert len(segs) == 4
    assert segs[0].start == pytest.approx(0, abs=0.05)
    assert segs[2].start == pytest.approx(4, abs=0.05)
    assert sum(s.duration for s in segs) == pytest.approx(8, abs=0.1)

    sizes = [encode.probe_size(s.path, tmp_path) for s in segs]
    assert sizes[3] > sizes[0] * 3            # 後半段（testsrc2）比全黑複雜得多

    audio = tmp_path / "audio.m4a"
    encode.extract_audio(clip, audio, kbps=64)
    target_mb = 0.5
    kbps = encode.allocate(sizes, [s.duration for s in segs], target_mb, audio.stat().st_size)
    assert kbps[3] > kbps[0]

    parts = []
    for s, k in zip(segs, kbps):
        out = tmp_path / f"enc_{s.index:03d}.mp4"
        encode.encode_segment(s.path, out, k, x264_preset="ultrafast")
        parts.append(out)
    assert not list(tmp_path.glob("*-pass*"))   # pass log 有清掉

    final = tmp_path / "final.mp4"
    encode.merge(parts, audio, final)
    out_info = encode.probe(final)
    assert out_info.has_audio
    assert out_info.duration == pytest.approx(8, abs=0.15)
    # 小片段的兩階段編碼誤差比較大，這裡只確認量級對（±25%）
    assert final.stat().st_size == pytest.approx(target_mb * 1e6, rel=0.25)


def frame_count(video) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                          "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True, check=True)
    return int(out.stdout.strip())


@needs_ffmpeg
def test_two_pass_keeps_frames_on_irregular_timestamps(tmp_path, monkeypatch):
    """兩個階段要拿到一樣多的影格，不然 pass 2 的統計檔不夠用，x264 會出錯（12/19 在 EC2 上，最後一段每次都失敗）。
    Ubuntu 24.04 的 ffmpeg 6.1 輸出 mp4 時預設會依時間戳補影格，輸出到 null 則不會。筆電上的新版 ffmpeg 不會這樣，
    所以在沒指定 -fps_mode 的 pass 2 補上 cfr，模擬 6.1 的預設。"""
    src = tmp_path / "vfr.mp4"   # 前 1 秒 30fps，之後影格間隔變兩倍
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=s=320x240:r=30:d=2",
                    "-vf", "setpts='if(lt(N,30),N,2*N-30)/30/TB'", "-fps_mode", "passthrough",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(src)], check=True)
    real_run = encode.run

    def run_like_ffmpeg61(args, cwd=None):
        args = [str(a) for a in args]
        if "-pass" in args and args[args.index("-pass") + 1] == "2" and "-fps_mode" not in args:
            args = args[:-1] + ["-fps_mode", "cfr", args[-1]]
        real_run(args, cwd)

    monkeypatch.setattr(encode, "run", run_like_ffmpeg61)
    out = tmp_path / "out.mp4"
    encode.encode_segment(src, out, 300, x264_preset="ultrafast")
    assert frame_count(out) == frame_count(src) == 60


@needs_ffmpeg
@needs_fftoolbox
def test_subtitle_offset_on_segment(media, tmp_path):
    """字幕在原片 2.5–3.5 秒。切成 2 秒一段後，第 2 段（起點 2 秒）要在它自己的 0.5–1.5 秒燒出字幕。"""
    segs = encode.split(media["clip"], tmp_path / "seg", seconds=2)
    parts = []
    for s in segs:
        out = tmp_path / f"enc_{s.index:03d}.mp4"
        encode.encode_segment(s.path, out, 400, start=s.start, ass=media["ass"], x264_preset="ultrafast")
        parts.append(out)
    final = tmp_path / "final.mp4"
    encode.merge(parts, None, final)

    assert mean_luma(final, 3.0) > 60        # 有字幕（白色大字加不透明框）
    assert mean_luma(final, 1.0) < 30        # 全黑、沒字幕
    assert mean_luma(final, 3.8) < 30        # 字幕已經結束
    # 沒加回起點的話，字幕會跑到第 2 段自己的 2.5 秒，也就是原片 4.5 秒附近；
    # 那時候畫面是 testsrc2，所以只比黑底的部分。


@needs_ffmpeg
def test_audio_only(media, tmp_path):
    out = tmp_path / ("out" + encode.audio_output_suffix("clip.mp4", True))
    encode.audio_only(media["clip"], out)
    info = encode.probe(out)
    assert info.has_video and info.has_audio

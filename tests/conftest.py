"""測試共用：找 fftoolbox、產生小測試片。

fftoolbox 的位置：環境變數 FFTOOLBOX_PATH，沒設的話找 repo 旁邊的 ../fftoolbox。
測試片都是 320x240、幾秒長，libx264 用 ultrafast，筆電 CPU 一下就跑完。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_fft = Path(os.environ.get("FFTOOLBOX_PATH", ROOT.parent / "fftoolbox"))
if (_fft / "fftoolbox" / "job.py").is_file() and str(_fft) not in sys.path:
    sys.path.insert(0, str(_fft))

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="沒有 ffmpeg")

try:
    import fftoolbox.job  # noqa: F401
    HAS_FFTOOLBOX = True
except ImportError:
    HAS_FFTOOLBOX = False
needs_fftoolbox = pytest.mark.skipif(not HAS_FFTOOLBOX, reason="找不到 fftoolbox（設 FFTOOLBOX_PATH）")

ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 320
PlayResY: 240

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,120,&H00FFFFFF,&H000000FF,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,0,0,3,40,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:02.50,0:00:03.50,Default,,0,0,0,,WW
"""


def make_clip(path: Path, seconds: float = 8, audio: bool = True) -> Path:
    """前半段全黑（簡單）、後半段 testsrc2（複雜），每 1 秒一個關鍵影格。"""
    half = seconds / 2
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"color=c=black:s=320x240:r=24:d={half}",
            "-f", "lavfi", "-i", f"testsrc2=s=320x240:r=24:d={half}"]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"]
    args += ["-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]"]
    if audio:
        args += ["-map", "2:a", "-c:a", "aac", "-b:a", "64k"]
    args += ["-c:v", "libx264", "-preset", "ultrafast", "-g", "24", "-keyint_min", "24",
             "-sc_threshold", "0", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(args, check=True)
    return path


def mean_luma(video: Path, t: float) -> float:
    """取第 t 秒那一格，縮成 1x1 灰階，回傳平均亮度（0–255）。"""
    out = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1",
         "-vf", "scale=1:1:flags=area,format=gray", "-f", "rawvideo", "-"],
        check=True, capture_output=True)
    return out.stdout[0]


@pytest.fixture(scope="session")
def media(tmp_path_factory):
    if not HAS_FFMPEG:
        pytest.skip("沒有 ffmpeg")
    d = tmp_path_factory.mktemp("media")
    clip = make_clip(d / "clip.mp4")
    ass = d / "sub.ass"
    ass.write_text(ASS, encoding="utf-8")
    return {"clip": clip, "ass": ass, "dir": d}

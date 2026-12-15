"""ffmpeg 指令和位元分配（README 第三節）。只處理本機檔案，不碰 AWS，筆電上就能測。

可以用環境變數調的參數：
    PRESET          正式轉檔的 x264 preset（預設 medium）
    SEGMENT_SECONDS 預設段長（預設 10）
    AUDIO_KBPS      音訊位元率（預設 128）
    ALPHA           依複雜度分配的指數（預設 1.0）
    OVERHEAD        封裝額外空間的比例（預設 0.015）
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")
MP4_LIKE = {".mp4", ".m4v", ".mov"}


def preset() -> str:
    return os.environ.get("PRESET", "medium")


def default_segment_seconds() -> float:
    return float(os.environ.get("SEGMENT_SECONDS", "10"))


def audio_kbps() -> int:
    return int(os.environ.get("AUDIO_KBPS", "128"))


def default_alpha() -> float:
    return float(os.environ.get("ALPHA", "1.0"))


def default_overhead() -> float:
    return float(os.environ.get("OVERHEAD", "0.015"))


class EncodeError(RuntimeError):
    pass


def run(args: list[str], cwd: Path | None = None) -> None:
    """執行 ffmpeg；失敗時把 stderr 最後幾行放進錯誤訊息。"""
    proc = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-8:])
        raise EncodeError(f"{Path(str(args[0])).name} 失敗（{proc.returncode}）：{tail}")


# ---------- 讀影片資訊 ----------

@dataclass
class MediaInfo:
    duration: float
    has_video: bool
    has_audio: bool
    width: int = 0
    height: int = 0
    start_time: float = 0.0


def probe(path: Path) -> MediaInfo:
    proc = subprocess.run(
        [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise EncodeError(f"ffprobe 讀不了 {Path(path).name}：{proc.stderr.strip()[-300:]}")
    data = json.loads(proc.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = data.get("format", {})
    return MediaInfo(
        duration=float(fmt.get("duration") or 0),
        has_video=video is not None,
        has_audio=audio is not None,
        width=int(video.get("width", 0)) if video else 0,
        height=int(video.get("height", 0)) if video else 0,
        start_time=float(fmt.get("start_time") or 0),
    )


def level_for(width: int, height: int) -> str:
    """每段要用同一個 level，合併時直接複製才不會出問題。"""
    return "4.1" if width * height <= 1920 * 1088 else "5.1"


# ---------- 控制機：抽音訊、切段、合併 ----------

def extract_audio(src: Path, dst: Path, kbps: int | None = None) -> None:
    run([FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", src, "-map", "0:a:0", "-vn",
         "-c:a", "aac", "-b:a", f"{kbps or audio_kbps()}k", dst])


@dataclass
class Segment:
    index: int
    path: Path
    start: float
    duration: float


def split(src: Path, out_dir: Path, seconds: float) -> list[Segment]:
    """依關鍵影格切段、不重新編碼。回傳每段在原片的起點和長度（來自 segs.csv）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    seg_list = out_dir / "segs.csv"
    run([FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", src, "-map", "0:V:0", "-an", "-sn", "-dn",
         "-c:v", "copy", "-f", "segment", "-segment_time", f"{seconds:g}", "-reset_timestamps", "1",
         "-segment_format", "mp4", "-segment_list", seg_list, "-segment_list_type", "csv",
         out_dir / "%03d.mp4"])
    segments = []
    with seg_list.open(encoding="utf-8", newline="") as f:
        for i, row in enumerate(csv.reader(f)):
            name, start, end = row[0], float(row[1]), float(row[2])
            segments.append(Segment(i, out_dir / name, start, max(end - start, 0.001)))
    if not segments:
        raise EncodeError("切段後沒有任何段落")
    return segments


def merge(parts: list[Path], audio: Path | None, dst: Path) -> None:
    """依序接起來、放回音訊，全部直接複製。"""
    work = dst.parent
    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
    args = [FFMPEG, "-hide_banner", "-nostdin", "-y", "-f", "concat", "-safe", "0", "-i", lst]
    if audio is not None:
        args += ["-i", audio, "-map", "0:v:0", "-map", "1:a:0"]
    else:
        args += ["-map", "0:v:0"]
    args += ["-c", "copy"]
    if dst.suffix.lower() in MP4_LIKE:
        args += ["-movflags", "+faststart"]
    run(args + [dst])


# ---------- worker：量複雜度、正式轉檔、只轉音訊 ----------

def probe_size(seg: Path, work: Path) -> int:
    """用最快的設定轉一次，檔案越大代表畫面越複雜。"""
    out = work / "probe.mp4"
    run([FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", seg, "-an", "-c:v", "libx264",
         "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p", out])
    return out.stat().st_size


def subtitle_filter(start: float, ass: Path, fonts_dir: Path | None) -> tuple[str, Path | None]:
    """切段後每段的時間從 0 開始，先加回段落起點再燒字幕，燒完再改回從 0 開始（README 第三節）。
    回傳 (濾鏡字串, 要刪的暫存檔)。字幕編碼轉換和路徑跳脫沿用 fftoolbox。"""
    from fftoolbox.job import subtitle_for_ffmpeg, subtitles_filter

    sub, tmp, _enc = subtitle_for_ffmpeg(ass)
    vf = f"setpts=PTS+{start:.6f}/TB,{subtitles_filter(sub, fonts_dir)},setpts=PTS-STARTPTS"
    return vf, tmp


def encode_segment(seg: Path, dst: Path, kbps: int, *, start: float = 0.0, ass: Path | None = None,
                   fonts_dir: Path | None = None, x264_preset: str | None = None) -> None:
    """指定位元率的兩階段編碼。每段的 profile、level、pix_fmt 都一樣，合併時才能直接複製。"""
    info = probe(seg)
    vf, tmp = (None, None)
    if ass is not None:
        vf, tmp = subtitle_filter(start, ass, fonts_dir)
    passlog = dst.parent / f"{dst.stem}-pass"
    common = ["-c:v", "libx264", "-preset", x264_preset or preset(), "-profile:v", "high",
              "-level:v", level_for(info.width, info.height), "-pix_fmt", "yuv420p",
              "-b:v", f"{int(kbps)}k", "-passlogfile", passlog]
    vf_args = ["-vf", vf] if vf else []
    try:
        run([FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", seg, "-an", *vf_args, *common,
             "-pass", "1", "-f", "null", "-"])
        run([FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", seg, "-an", *vf_args, *common,
             "-pass", "2", dst])
    finally:
        if tmp is not None:
            Path(tmp).unlink(missing_ok=True)
        for p in dst.parent.glob(f"{dst.stem}-pass*"):
            p.unlink(missing_ok=True)


def audio_output_suffix(src_name: str, has_video: bool) -> str:
    ext = Path(src_name).suffix.lower()
    if ext in MP4_LIKE:
        return ext
    return ".mkv" if has_video else ".m4a"


def audio_only(src: Path, dst: Path, kbps: int = 256) -> None:
    """視訊直接複製，音訊轉 AAC。"""
    args = [FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", src, "-map", "0:V?", "-map", "0:a",
            "-c:v", "copy", "-c:a", "aac", "-b:a", f"{kbps}k"]
    if dst.suffix.lower() in MP4_LIKE | {".m4a"}:
        args += ["-movflags", "+faststart"]
    run(args + [dst])


# ---------- 位元分配（README 第三節） ----------

def video_bits(target_mb: float, audio_bytes: int, overhead: float) -> float:
    """可以給視訊用的總位元數。1 MB = 1,000,000 bytes。"""
    return target_mb * 8e6 * (1 - overhead) - audio_bytes * 8


def allocate(probe_bytes: list[int], durations: list[float], target_mb: float, audio_bytes: int,
             alpha: float | None = None, overhead: float | None = None) -> list[int]:
    """依複雜度分配：每段分到的位元數和 probe 大小的 alpha 次方成正比。回傳每段 kbps。"""
    alpha = default_alpha() if alpha is None else alpha
    overhead = default_overhead() if overhead is None else overhead
    total = video_bits(target_mb, audio_bytes, overhead)
    if total <= 0:
        raise EncodeError("指定大小太小，連音訊都放不下")
    w = [max(b, 1) ** alpha for b in probe_bytes]
    s = sum(w)
    return [max(50, round(total * wi / s / d / 1000)) for wi, d in zip(w, durations)]


def allocate_uniform(durations: list[float], target_mb: float, audio_bytes: int,
                     overhead: float | None = None) -> list[int]:
    """平均分配：每秒一樣多位元（實驗 3(a) 的對照組）。"""
    overhead = default_overhead() if overhead is None else overhead
    total = video_bits(target_mb, audio_bytes, overhead)
    if total <= 0:
        raise EncodeError("指定大小太小，連音訊都放不下")
    kbps = max(50, round(total / sum(durations) / 1000))
    return [kbps] * len(durations)

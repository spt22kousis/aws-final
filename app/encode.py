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


MIN_KBPS = 50            # 每段視訊位元率的下限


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
    # -ac 2：把多聲道或非標準聲道配置（例如 Sintel 的 "6 channels"）降混為雙聲道，
    # 避免 FFmpeg native aac 報 "Unsupported channel layout" 且符合 128 kbps 音訊規格。
    run([FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", src, "-map", "0:a:0", "-vn",
         "-c:a", "aac", "-ac", "2", "-b:a", f"{kbps or audio_kbps()}k", dst])


@dataclass
class Segment:
    index: int
    path: Path
    start: float
    duration: float
    skip_frames: int = 0     # 轉檔時開頭要丟掉幾格（見 hidden_preroll）


def video_packets(path: Path, limit: int = 3000) -> list[tuple[float, bool]]:
    """前 limit 個視訊封包的 (pts 秒數, 有沒有被 edit list 藏起來)。"""
    proc = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-read_intervals", f"%+#{limit}",
         "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise EncodeError(f"ffprobe 讀不了 {Path(path).name}：{proc.stderr.strip()[-300:]}")
    packets = []
    for line in proc.stdout.splitlines():
        pts, _, flags = line.strip().partition(",")
        try:
            packets.append((float(pts), "D" in flags))
        except ValueError:
            continue
    return packets


def hidden_preroll(src: Path, first_seg: Path) -> tuple[int, float] | None:
    """原片開頭有些影格被 edit list 藏起來（用 -ss 加直接複製剪出來的片段、手機裡修剪過的影片都會有）。
    直接複製切段後，這些影格可能變成看得到的（成品比音訊長、聲音對不上、VMAF 對不齊），
    也可能還是藏著（segs.csv 的第一段長度卻把它算進去，分到的位元用不完，成品變小）。
    回傳 (第一段開頭要丟掉幾格, 第一段裡真正的開頭在第幾秒)；原片沒有藏起來的影格就回傳 None。"""

    def leading_hidden(packets: list[tuple[float, bool]]) -> int:
        """只算排在第一個看得到的影格之前的（片尾也可能有藏起來的，不能算進來）。"""
        first = min((t for t, hidden in packets if not hidden), default=None)
        return sum(1 for t, hidden in packets if hidden and (first is None or t < first))

    hidden_src = leading_hidden(video_packets(src))
    if hidden_src == 0:
        return None
    seg = video_packets(first_seg)
    visible = sorted(t for t, hidden in seg if not hidden)
    if not visible:
        return None
    skip = max(min(hidden_src - leading_hidden(seg), len(visible) - 1), 0)
    return skip, visible[skip]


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
    preroll = hidden_preroll(src, segments[0].path)
    if preroll:
        # segs.csv 的時間包含藏起來的那段，全部往前移 offset 秒；第一段轉檔時丟掉開頭 skip 格
        skip, offset = preroll
        first = segments[0]
        segments[0] = Segment(0, first.path, 0.0, max(first.start + first.duration - offset, 0.001), skip)
        for s in segments[1:]:
            s.start = max(s.start - offset, 0.0)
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

def skip_filter(skip_frames: int) -> list[str]:
    """丟掉開頭 skip_frames 格（見 hidden_preroll），時間改回從 0 開始。"""
    return [f"trim=start_frame={skip_frames},setpts=PTS-STARTPTS"] if skip_frames > 0 else []


def probe_size(seg: Path, work: Path, skip_frames: int = 0) -> int:
    """用最快的設定轉一次，檔案越大代表畫面越複雜。"""
    out = work / "probe.mp4"
    vf = skip_filter(skip_frames)
    run([FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", seg, "-an", *(["-vf", vf[0]] if vf else []),
         "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p", out])
    return out.stat().st_size


def subtitle_filter(start: float, ass: Path, fonts_dir: Path | None) -> tuple[str, Path | None]:
    """切段後每段的時間從 0 開始，先加回段落起點再燒字幕，燒完再改回從 0 開始（README 第三節）。
    回傳 (濾鏡字串, 要刪的暫存檔)。字幕編碼轉換和路徑跳脫沿用 fftoolbox。"""
    from fftoolbox.job import subtitle_for_ffmpeg, subtitles_filter

    sub, tmp, _enc = subtitle_for_ffmpeg(ass)
    vf = f"setpts=PTS+{start:.6f}/TB,{subtitles_filter(sub, fonts_dir)},setpts=PTS-STARTPTS"
    return vf, tmp


def encode_segment(seg: Path, dst: Path, kbps: int, *, start: float = 0.0, ass: Path | None = None,
                   fonts_dir: Path | None = None, x264_preset: str | None = None, skip_frames: int = 0) -> None:
    """指定位元率的兩階段編碼。每段的 profile、level、pix_fmt 都一樣，合併時才能直接複製。"""
    info = probe(seg)
    filters, tmp = skip_filter(skip_frames), None
    if ass is not None:
        sub_vf, tmp = subtitle_filter(start, ass, fonts_dir)
        filters.append(sub_vf)
    vf = ",".join(filters)
    passlog = dst.parent / f"{dst.stem}-pass"
    # -fps_mode passthrough：兩個階段都不補也不丟影格。沒指定的話，Ubuntu 24.04 的 ffmpeg 6.1 輸出到 null 時照原樣，
    # 輸出 mp4 時卻會依時間戳補影格，兩階段影格數對不上，pass 2 的統計檔不夠用，x264 會出錯或當掉。
    # 時間戳不規則的段落（例如直接複製剪出來的片段的最後一段、手機拍的可變影格率影片）都會遇到（12/19 實測）
    common = ["-c:v", "libx264", "-preset", x264_preset or preset(), "-profile:v", "high",
              "-level:v", level_for(info.width, info.height), "-pix_fmt", "yuv420p",
              "-b:v", f"{int(kbps)}k", "-fps_mode", "passthrough", "-passlogfile", passlog]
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


def audio_layouts(path: Path) -> list[str]:
    """每個音軌的聲道配置，例如 stereo、5.1；不知道的是 unknown 或 "6 channels"。"""
    proc = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=channel_layout",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [line.strip().strip(",") for line in proc.stdout.splitlines()]


def unknown_layout(layout: str) -> bool:
    return layout in ("", "unknown") or layout.endswith("channels")


def audio_only(src: Path, dst: Path, kbps: int = 256) -> None:
    """視訊直接複製，音訊轉 AAC。

    聲道配置不明的音軌（例如 Sintel 的 "6 channels"）降成雙聲道：
    ffmpeg 6.1 的 aac 編碼器遇到會報 Unsupported channel layout。
    5.1 這種配置清楚的保持原樣，不把環繞聲道丟掉。"""
    args = [FFMPEG, "-hide_banner", "-nostdin", "-y", "-i", src, "-map", "0:V?", "-map", "0:a",
            "-c:v", "copy", "-c:a", "aac", "-b:a", f"{kbps}k"]
    for k, layout in enumerate(audio_layouts(src)):
        if unknown_layout(layout):
            # -ac 不能只套用到某一軌（會全部降成雙聲道），所以用每軌各自的濾鏡
            args += [f"-filter:a:{k}", "aformat=channel_layouts=stereo"]
    if dst.suffix.lower() in MP4_LIKE | {".m4a"}:
        args += ["-movflags", "+faststart"]
    run(args + [dst])


# ---------- 位元分配（README 第三節） ----------

def video_bits(target_mb: float, audio_bytes: int, overhead: float) -> float:
    """可以給視訊用的總位元數。1 MB = 1,000,000 bytes。"""
    return target_mb * 8e6 * (1 - overhead) - audio_bytes * 8


def bitrate_bits(video_kbps: float, durations: list[float]) -> float:
    """指定平均位元率時，視訊的總位元數 = 位元率 × 總長度。"""
    return video_kbps * 1000 * sum(durations)


def allocate_bits(probe_bytes: list[int], durations: list[float], total_bits: float,
                  alpha: float | None = None) -> list[int]:
    """把 total_bits 依複雜度分給每段：每段分到的位元數和 probe 大小的 alpha 次方成正比。回傳每段 kbps。"""
    alpha = default_alpha() if alpha is None else alpha
    if total_bits <= 0:
        raise EncodeError("指定大小太小，連音訊都放不下")
    w = [max(b, 1) ** alpha for b in probe_bytes]
    # 每段最少 MIN_KBPS。被拉到下限的段先扣掉，剩下的位元再依比例分給其他段，總數才不會超過
    floor = set()
    while True:
        left = total_bits - sum(MIN_KBPS * 1000 * durations[i] for i in floor)
        s = sum(w[i] for i in range(len(w)) if i not in floor)
        rates = [MIN_KBPS * 1000 if i in floor or s <= 0 or left <= 0 else left * w[i] / s / durations[i]
                 for i in range(len(w))]
        low = {i for i, r in enumerate(rates) if r < MIN_KBPS * 1000} - floor
        if not low:
            return [round(r / 1000) for r in rates]
        floor |= low


def allocate(probe_bytes: list[int], durations: list[float], target_mb: float, audio_bytes: int,
             alpha: float | None = None, overhead: float | None = None) -> list[int]:
    """指定大小、依複雜度分配。回傳每段 kbps。"""
    overhead = default_overhead() if overhead is None else overhead
    return allocate_bits(probe_bytes, durations, video_bits(target_mb, audio_bytes, overhead), alpha)


def allocate_uniform(durations: list[float], target_mb: float, audio_bytes: int,
                     overhead: float | None = None) -> list[int]:
    """平均分配：每秒一樣多位元（實驗 3(a) 的對照組）。"""
    overhead = default_overhead() if overhead is None else overhead
    total = video_bits(target_mb, audio_bytes, overhead)
    if total <= 0:
        raise EncodeError("指定大小太小，連音訊都放不下")
    kbps = max(MIN_KBPS, round(total / sum(durations) / 1000))
    return [kbps] * len(durations)

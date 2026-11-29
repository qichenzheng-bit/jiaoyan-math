"""语音字幕 · 稀疏字幕合成

职责：
    只在真的有字幕的帧上贴 MathTex 图片，其余帧直接透传，然后一次编码成片。

为什么不铺满整条字幕带：铺满会强制全程重编码，画质与体积都吃亏；
稀疏合成在时间轴上精确对齐，一次编码即可。
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

from ..errors import EngineError
from ..infra.video_probe import _run_checked, video_frames as _video_frames
from ..infra.windowless import no_window_kwargs, text_kwargs
from .spoken_captions import CAPTION_BAND_TOP, CAPTION_IMAGE_SIZE


def make_sparse_caption_playlist(
    cues: list[dict], mapped: dict[tuple,Path],
    folder: Path, *, fps: int, frames: int,
) -> Path:
    """生成精确到帧的字幕时间轴；帧重叠或丢帧一律拒绝。
    """
    from PIL import Image
    if type(fps) is not int or not 8<=fps<=60 or type(frames) is not int or frames<1:
        raise EngineError("SPARSE_CAPTION_INVALID_VIDEO_CLOCK")
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    blank=folder/"blank.png"
    Image.new("RGBA",CAPTION_IMAGE_SIZE,(0,0,0,0)).save(blank)
    assets:dict[tuple,str]={}
    ordered=sorted(cues,key=lambda row:row["start_frame"])
    segments=[]
    cursor=0
    for cue in ordered:
        start,end=cue["start_frame"],cue["end_frame"]
        if (type(start) is not int or type(end) is not int or
                start<cursor or end<=start or end>frames):
            raise EngineError("SPARSE_CAPTION_FRAME_OVERLAP")
        key=(cue["kind"],cue["display"], cue.get("math") or "",
             json.dumps(cue.get("style") or {},sort_keys=True))
        if key not in mapped:
            raise EngineError("SPARSE_CAPTION_UNRENDERED_MATHTEX")
        if key not in assets:
            source=Path(mapped[key])
            with Image.open(source) as picture:
                picture.load()
                if (picture.mode!="RGBA" or picture.size!=CAPTION_IMAGE_SIZE or
                        picture.getchannel("A").getextrema()[0]!=0):
                    raise EngineError("SPARSE_CAPTION_INVALID_SAFE_BAND")
            fname=f"caption_{len(assets):04d}.png"
            shutil.copyfile(source,folder/fname)
            assets[key]=fname
        if start>cursor:
            segments.append(("blank.png",start-cursor))
        segments.append((assets[key],end-start))
        cursor=end
    if cursor<frames:
        segments.append(("blank.png",frames-cursor))
    if not segments or sum(n for _,n in segments)!=frames:
        raise EngineError("SPARSE_CAPTION_FRAME_COVERAGE")
    # A final repeated image marks the final duration in FFconcat.
    parts=["ffconcat version 1.0"]
    for fname,count in segments:
        parts+= [
            f"file '{fname}'",
            f"option framerate {fps}",
            f"duration {count/fps:.12f}",
        ]
    parts+= [f"file '{segments[-1][0]}'",f"option framerate {fps}"]
    listfile=folder/"caption_timeline.ffconcat"
    listfile.write_text("\n".join(parts)+"\n",encoding="utf-8")
    (folder/"source_caption_audit.json").write_text(
        json.dumps({
            "source":"verified_mathtex_png_events",
            "pixel_width":CAPTION_IMAGE_SIZE[0],"safe_height":CAPTION_IMAGE_SIZE[1],
            "fps":fps,"frames":frames,
            "segments":len(segments),
            "unique_glyphs":len(assets),
            "frame_coverage":sum(n for _,n in segments),
        },ensure_ascii=False,indent=2)+"\n",
        encoding="utf-8",
    )
    return listfile


def _legacy_caption_playlist(timeline: Path, *, fps: int, cancel_check=None) -> Path:
    """FFmpeg 4.4 concat lacks the per-file 'option framerate' directive.

    Wrap each distinct PNG in a single-frame NUT container at the actual frame
    rate, using stream copy (no re-encoding). Explicit concat durations and a
    final sentinel preserve the original frame clock and RGBA transparency.
    Merely removing 'option' would silently quantize PNG timestamps to 25 fps.
    """
    folder = timeline.parent
    result = folder / "caption_legacy.ffconcat"
    lines = []
    converted = set()
    for line in timeline.read_text(encoding="utf-8").splitlines():
        if line == f"option framerate {fps}":
            continue
        if line.startswith("file "):
            match = re.fullmatch(r"file '(blank|caption_[0-9]+)\.png'", line)
            if not match:
                raise EngineError("SPARSE_CAPTION_DIRECT_MUX_FAILED: invalid legacy caption asset")
            name = match.group(1)
            if name not in converted:
                if cancel_check is not None:
                    cancel_check()
                target = folder / (name + ".nut")
                proc = _run_checked([
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-framerate", str(fps), "-i", str(folder / (name + ".png")),
                    "-frames:v", "1", "-c:v", "copy", "-f", "nut", str(target),
                ], timeout=60, cancel_check=cancel_check)
                if proc.returncode or not target.is_file():
                    raise EngineError(
                        f"SPARSE_CAPTION_DIRECT_MUX_FAILED: legacy PNG wrapping rc={proc.returncode}: "
                        + (proc.stderr or "")[-700:])
                converted.add(name)
            line = f"file '{name}.nut'"
        lines.append(line)
    result.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return result


def _watch_encode_progress(path: Path, frames: int, stop: threading.Event,
                           on_progress) -> None:
    """读 ffmpeg `-progress` 写出的文件，把已编码帧数回调出去。

    ffmpeg 每个统计周期往文件里追加一段 key=value，取到的最大的 frame 就是
    当前已编码帧数；读不到/解析失败一律忽略，进度绝不能影响出片。
    """
    last = -1
    while not stop.is_set():
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        value = -1
        for line in text.splitlines():
            key, _, raw = line.strip().partition("=")
            if key != "frame":
                continue
            try:
                value = max(value, int(raw.strip()))
            except ValueError:
                continue
        if value > last:
            last = value
            try:
                on_progress(min(frames, value))
            except Exception:      # 回调异常绝不能影响编码
                pass
        stop.wait(0.5)


def mux_sparse_mathtex(
    silent_video: Path | None, audio_wav: Path, cues: list[dict],
    mapped: dict[tuple,Path], output: Path,
    *, workdir: Path, fps: int, frames: int,
    brand_png: Path | None = None,
    brand_position: dict | None = None,
    on_progress=None,
    video_playlist: Path | None = None,
    cancel_check=None,
) -> dict:
    """最终 H264 + AAC 导出，一次渲染完成，不产生中间字幕带。

    brand_png：角标 PNG。给了就在同一次编码里一起叠（字幕带 + 水印合并），
    避免再跑一遍全片 overlay 水印（实测多花约 70 s）。
    on_progress(已编码帧)：全片重编码通常要几分钟，之前这段是完全静默的；
    给回调就用 ffmpeg 自带的 `-progress` 文件推真实进度，不给则行为不变。
    video_playlist：分镜片段的 ffconcat 清单。给了就直接拼进这一趟编码，
    省掉"先 concat 出一条 silent.mp4 再整片重编码"的第一趟全片编码。
    """
    timeline=make_sparse_caption_playlist(
        cues,mapped,Path(workdir)/"sparse_caption_source",
        fps=fps,frames=frames,
    )
    graph=(
        f"[2:v]fps={fps},format=rgba[cap];"
        f"[0:v][cap]overlay=0:{CAPTION_BAND_TOP}:shortest=1:eof_action=pass[v0]"
    )
    tail="[v0]"
    if video_playlist is not None:
        video_inputs=["-f","concat","-safe","0","-i",str(video_playlist)]
    elif silent_video is not None:
        video_inputs=["-i",str(silent_video)]
    else:
        raise EngineError("SPARSE_CAPTION_NO_VIDEO_SOURCE")
    inputs=video_inputs+["-i",str(audio_wav),
            "-f","concat","-safe","0","-i",str(timeline)]
    if brand_png is not None:
        if not isinstance(brand_position, dict):
            raise EngineError("WATERMARK_POSITION_MISSING")
        x, y = brand_position.get("x"), brand_position.get("y")
        if type(x) is not int or type(y) is not int or x < 0 or y < 0:
            raise EngineError("WATERMARK_POSITION_INVALID")
        inputs+=["-loop","1","-framerate",str(fps),"-t",f"{frames/fps:.7f}",
                 "-i",str(brand_png)]
        graph+=(
            f";[v0][3:v]overlay={x}:{y}"
            ":shortest=1:format=auto[v]"
        )
        tail="[v]"
    command=[
        "ffmpeg","-hide_banner","-loglevel","error","-y",
        *inputs,
        "-filter_complex",graph,
        "-map",tail,"-map","1:a",
        "-frames:v",str(frames),
        "-c:v","libx264","-preset","superfast","-crf","20",
        "-pix_fmt","yuv420p","-r",str(fps),
        "-c:a","aac","-b:a","128k",
        "-t",f"{frames/fps:.7f}",
        "-movflags","+faststart",str(output),
    ]
    # 进度写独立文件而不是 stdout：capture_output 的 stdout/stderr 处理保持原样，
    # 拿不到进度时最多没有数字，不会影响编码本身。
    progress_path=Path(workdir)/"encode_progress.txt"
    watcher=stop_watch=None
    if on_progress is not None:
        try:
            progress_path.parent.mkdir(parents=True,exist_ok=True)
            progress_path.write_text("",encoding="utf-8")
            command[1:1]=["-progress",str(progress_path),"-nostats"]
            stop_watch=threading.Event()
            watcher=threading.Thread(
                target=_watch_encode_progress,
                args=(progress_path,frames,stop_watch,on_progress),
                name="encode-progress",daemon=True)
            watcher.start()
        except OSError:
            watcher=stop_watch=None
    try:
        proc = _run_checked(command, timeout=1800, cancel_check=cancel_check)
        legacy_clock = False
        if proc.returncode and re.search(r"unknown keyword\s+['\"]?option\b", proc.stderr or "", re.IGNORECASE):
            # Retry only this proven compatibility failure, not arbitrary encoder errors.
            legacy = _legacy_caption_playlist(timeline, fps=fps, cancel_check=cancel_check)
            command[command.index(str(timeline))] = str(legacy)
            legacy_clock = True
            proc = _run_checked(command, timeout=1800, cancel_check=cancel_check)
    finally:
        if stop_watch is not None:
            stop_watch.set()
        if watcher is not None:
            watcher.join(timeout=2)
    if proc.returncode or not Path(output).is_file():
        raise EngineError(
            f"SPARSE_CAPTION_DIRECT_MUX_FAILED: rc={proc.returncode}: "+(proc.stderr or "")[-700:]
        )
    actual=_video_frames(Path(output),fps)
    if abs(actual-frames)>2:
        raise EngineError("SPARSE_CAPTION_FINAL_FRAME_MISMATCH")
    return {
        "pipeline":(("frame_exact_sparse_png_final_overlay_with_brand"
                     if brand_png is not None
                     else "frame_exact_sparse_png_final_overlay")
                    + ("_single_pass_concat" if video_playlist is not None else "")),
        "caption_input":"genuine_manim_mathtex_png",
        "caption_clock":"legacy_nut" if legacy_clock else "concat_option",
        "brand_merged":brand_png is not None,
        "subtitle_frames":frames,
        "output_frames":actual,
        "intermediate_ffv1_band_required":False,
    }

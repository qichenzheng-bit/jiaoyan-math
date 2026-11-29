"""Exercise the actual FFmpeg mux, including the 4.4 concat compatibility path."""
import ast
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "vendor/video-overlay/app/animation_engine/src/animation_engine/speech/sparse_caption_mux.py"


def test_legacy_concat_preserves_exact_frames_and_alpha(tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("real FFmpeg and ffprobe required")
    from PIL import Image

    def run(args, *, timeout=180, cancel_check=None):
        if cancel_check:
            cancel_check()
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout)

    def checked(args):
        return subprocess.run(args, check=True, capture_output=True, timeout=120).stdout

    # Load the actual functions without installing the separate video runtime.
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    wanted = {"make_sparse_caption_playlist", "_legacy_caption_playlist", "_watch_encode_progress", "mux_sparse_mathtex"}
    body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    globals_ = dict(Path=Path, json=json, re=re, shutil=shutil, threading=threading,
                    EngineError=RuntimeError, CAPTION_IMAGE_SIZE=(1920, 240), CAPTION_BAND_TOP=840,
                    _run_checked=run)
    def frames(path, fps):
        return int(checked(["ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=nb_frames", "-of", "csv=p=0", str(path)]))
    globals_["_video_frames"] = frames
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SOURCE), "exec"), globals_)
    red = tmp_path / "red.png"
    blue = tmp_path / "blue.png"
    Image.new("RGBA", (1920, 240), (255, 0, 0, 255)).save(red)
    Image.new("RGBA", (1920, 240), (0, 0, 255, 255)).save(blue)
    # A transparent pixel is required by the actual caption safe-band guard.
    for file in (red, blue):
        with Image.open(file) as src:
            im = src.copy()
        im.putpixel((0, 0), (0, 0, 0, 0))
        im.save(file)
    cues = [
        dict(start_frame=1, end_frame=5, kind="text", display="red", style={}),
        dict(start_frame=7, end_frame=12, kind="text", display="blue", style={}),
    ]
    mapped = {("text", "red", "", "{}"): red, ("text", "blue", "", "{}"): blue}
    timeline = globals_["make_sparse_caption_playlist"](cues, mapped, tmp_path / "captions", fps=60, frames=13)
    legacy = globals_["_legacy_caption_playlist"](timeline, fps=60)
    assert "option" not in legacy.read_text()
    raw = checked(["ffmpeg", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(legacy),
                   "-vf", "fps=60,format=rgba,crop=1:1:100:100", "-frames:v", "13",
                   "-f", "rawvideo", "-pix_fmt", "rgba", "-"])
    assert [tuple(raw[i:i+4]) for i in range(0, len(raw), 4)] == (
        [(0,0,0,0)] + [(255,0,0,255)]*4 + [(0,0,0,0)]*2 + [(0,0,255,255)]*5 + [(0,0,0,0)])
    # Verify the compatibility retry produces a real 1080p60 H264/AAC movie.
    video, audio, output = (tmp_path / name for name in ("silent.mp4", "audio.wav", "final.mp4"))
    checked(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=white:s=1920x1080:r=60",
             "-frames:v", "60", "-c:v", "libx264", "-threads", "2", "-y", str(video)])
    checked(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-y", str(audio)])
    attempts = []
    def emulate_44(args, **kwargs):
        if "-filter_complex" in args:
            attempts.append(args[:])
            if len(attempts) == 1:
                return subprocess.CompletedProcess(args, 1, "", "Line 3: unknown keyword 'option'")
        return run(args, **kwargs)
    globals_["_run_checked"] = emulate_44
    report = globals_["mux_sparse_mathtex"](video, audio, cues, mapped, output,
               workdir=tmp_path / "mux", fps=60, frames=60)
    assert len(attempts) == 2 and report["caption_clock"] == "legacy_nut"
    assert frames(output, 60) == 60
    streams = json.loads(checked(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(output)]))["streams"]
    assert {(x["codec_type"], x["codec_name"]) for x in streams} >= {("video", "h264"), ("audio", "aac")}
    assert any(x.get("r_frame_rate") == "60/1" and x.get("width") == 1920 and x.get("height") == 1080 for x in streams)

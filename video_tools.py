"""Advanced video tools: local 1080p/2K/4K & 60fps upscaling + AI Lip-Sync."""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from audio_engine import (
    generate_voiceover_mp3,
    load_reference_audio,
    mix_audio_into_video,
    probe_media_duration,
    probe_media_info,
)
from generators import OUTPUTS_DIR, _slugify
from hf_registry import get_space_host
from photo_tools import _download_bytes, _extract_gradio_file_url, _gradio_call_sse, _gradio_upload_bytes
from process_manager import run_managed
from usage_tracker import record_usage
from vault import Vault
from video_generators import (
    VIDEOS_DIR,
    _get_ffmpeg_exe,
    _render_motion_mp4,
    ensure_video_thumbnail,
)
from youtube_studio import _render_subtitle_overlay


VIDEO_EXTS = {".mp4", ".webm", ".mov"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _subprocess_flags() -> int:
    return int(getattr(subprocess, "CREATE_NO_WINDOW", 0)) if sys.platform == "win32" else 0


def _validate_in_outputs(path_str: str, allowed: set[str]) -> Path:
    root = OUTPUTS_DIR.resolve()
    cand = Path(path_str or "").resolve()
    try:
        cand.relative_to(root)
    except ValueError as exc:
        raise ValueError("Dosya yalnızca outputs klasöründen seçilebilir.") from exc
    if not cand.is_file() or cand.suffix.lower() not in allowed:
        raise ValueError("Geçerli bir dosya bulunamadı.")
    return cand


def _compute_target_dims(src_w: int, src_h: int, target: str) -> tuple[int, int]:
    long_map = {"4k": 3840, "2k": 2560, "1080p": 1920}
    long_edge = long_map.get((target or "4k").strip().lower(), 3840)
    w = max(16, int(src_w or 1280))
    h = max(16, int(src_h or 720))
    if abs(w - h) <= max(w, h) * 0.08:
        side = min(long_edge, 2160 if long_edge == 3840 else (1440 if long_edge == 2560 else 1080))
        return side, side
    if w >= h:
        out_w = long_edge
        out_h = max(64, int(round(h * (long_edge / w))))
    else:
        out_h = long_edge
        out_w = max(64, int(round(w * (long_edge / h))))
    if out_w % 2:
        out_w += 1
    if out_h % 2:
        out_h += 1
    return out_w, out_h


def upscale_video(
    path_str: str,
    target: str = "4k",
    fps_mode: str = "keep",
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Upscale a video to 1080p/2K/4K using FFmpeg hqdn3d + lanczos + CAS sharpening (+ optional 60fps)."""
    t0 = time.perf_counter()
    try:
        src = _validate_in_outputs(path_str, VIDEO_EXTS)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    tgt = (target or "4k").strip().lower()
    if tgt not in ("1080p", "2k", "4k"):
        tgt = "4k"
    want_60 = str(fps_mode or "keep").strip() == "60"

    info = probe_media_info(src)
    out_w, out_h = _compute_target_dims(int(info.get("width") or 1280), int(info.get("height") or 720), tgt)

    vf_parts = [
        "hqdn3d=1.5:1.5:4:4",
        f"scale={out_w}:{out_h}:flags=lanczos",
        "cas=0.42",
    ]
    if want_60:
        vf_parts.append("minterpolate=fps=60:mi_mode=blend")
    vf_parts.append("format=yuv420p")

    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    tag = f"upscale_{tgt}_60fps" if want_60 else f"upscale_{tgt}"
    out_name = f"{ts}_{tag}_{_slugify(src.stem, max_len=20)}_{uuid.uuid4().hex[:4]}.mp4"
    out_path = VIDEOS_DIR / out_name

    ffmpeg_exe = _get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(src),
        "-vf",
        ",".join(vf_parts),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
    ]
    if info.get("has_audio"):
        cmd += ["-c:a", "copy"]
    else:
        cmd += ["-an"]
    cmd += ["-movflags", "+faststart", str(out_path)]

    proc = run_managed(
        cmd,
        category="video",
        label="upscale_video",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=360,
        creationflags=_subprocess_flags(),
        temp_paths=[out_path],
    )
    if proc.returncode != 0 or not out_path.is_file() or out_path.stat().st_size < 1024:
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-260:]
        return {"ok": False, "error": f"Video yükseltme hatası: {err_txt}"}

    out_info = probe_media_info(out_path)
    size_bytes = out_path.stat().st_size
    thumb_url = ensure_video_thumbnail(out_path)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    try:
        record_usage("local", "video_upscale", f"upscale_{tgt}")
    except Exception:
        pass
    return {
        "ok": True,
        "media_type": "video",
        "filename": out_name,
        "rel_path": f"outputs/videos/{out_name}",
        "abs_path": str(out_path),
        "thumb_data_url": thumb_url,
        "width": int(out_info["width"] or out_w),
        "height": int(out_info["height"] or out_h),
        "duration": round(float(out_info["duration"] or info.get("duration") or 0.0), 1),
        "has_audio": bool(out_info["has_audio"]),
        "model": f"upscale_{tgt}",
        "model_label": f"Studio Upscale {tgt.upper()}" + (" · 60fps" if want_60 else ""),
        "size_kb": round(size_bytes / 1024, 1),
        "size_mb": round(size_bytes / (1024 * 1024), 2),
        "elapsed_ms": elapsed_ms,
    }


def lipsync_video(
    source_path: str,
    voice_id: str = "tr-TR-AhmetNeural",
    speech_text: str = "",
    audio_path: str = "",
    fallback_local: bool = True,
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Synchronize speaking audio onto a portrait image or video via LatentSync (w/ local fallback)."""
    t0 = time.perf_counter()
    try:
        src = _validate_in_outputs(source_path, VIDEO_EXTS | IMAGE_EXTS)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    v = vault or Vault()
    hf_token = v.get_raw_key("huggingface")
    clean_text = (speech_text or "").strip()

    try:
        with tempfile.TemporaryDirectory(prefix="s01_ls_") as tmp_str:
            tmp_dir = Path(tmp_str)
            # 1. Prepare audio track
            if audio_path:
                aud_file = load_reference_audio(audio_path)
                aud_dur = probe_media_duration(aud_file) or 5.0
            elif clean_text and voice_id != "none":
                aud_file = tmp_dir / "speech.mp3"
                aud_dur = generate_voiceover_mp3(clean_text, voice_id, aud_file, vault=v) or 5.0
            else:
                return {
                    "ok": False,
                    "error": "Dudak senkronizasyonu için konuşma metni yazın veya ses dosyası yükleyin.",
                }

            # 2. Ensure video input (if still image, synthesize subtle speaking-portrait base MP4)
            is_image = src.suffix.lower() in IMAGE_EXTS
            if is_image:
                vid_in = tmp_dir / "portrait_base.mp4"
                thumb_tmp = tmp_dir / "portrait_thumb.jpg"
                clip_dur = max(3, min(30, int(math.ceil(aud_dur + 0.5))))
                _render_motion_mp4(
                    src.read_bytes(),
                    None,
                    vid_in,
                    thumb_tmp,
                    width=768,
                    height=768,
                    duration=clip_dur,
                    motion_id="pulse_beat",
                )
            else:
                vid_in = src

            VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_name = f"{ts}_lipsync_{_slugify(src.stem, max_len=20)}_{uuid.uuid4().hex[:4]}.mp4"
            out_path = VIDEOS_DIR / out_name

            # 3. Try live LatentSync Space
            space_url = get_space_host("latentsync")
            ai_err = ""
            try:
                v_obj = _gradio_upload_bytes(space_url, vid_in.read_bytes(), "input.mp4", "video/mp4", hf_token)
                a_obj = _gradio_upload_bytes(space_url, aud_file.read_bytes(), "speech.mp3", "audio/mpeg", hf_token)
                outputs = _gradio_call_sse(
                    space_url,
                    "/generate_lip_sync_video",
                    [v_obj, a_obj],
                    hf_token,
                    timeout_s=150,
                )
                file_url = _extract_gradio_file_url(space_url, outputs)
                if file_url:
                    mp4_bytes = _download_bytes(file_url, hf_token)
                    out_path.write_bytes(mp4_bytes)
                    info = probe_media_info(out_path)
                    size_bytes = out_path.stat().st_size
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)
                    try:
                        record_usage("huggingface", "latentsync_ai", "lipsync")
                    except Exception:
                        pass
                    return {
                        "ok": True,
                        "media_type": "video",
                        "filename": out_name,
                        "rel_path": f"outputs/videos/{out_name}",
                        "abs_path": str(out_path),
                        "thumb_data_url": ensure_video_thumbnail(out_path),
                        "width": int(info["width"] or 768),
                        "height": int(info["height"] or 768),
                        "duration": round(float(info["duration"] or aud_dur), 1),
                        "has_audio": bool(info["has_audio"]),
                        "model": "latentsync_ai",
                        "model_label": "AI Dudak Senkronu (LatentSync)",
                        "engine_used": "latentsync_ai",
                        "size_kb": round(size_bytes / 1024, 1),
                        "size_mb": round(size_bytes / (1024 * 1024), 2),
                        "elapsed_ms": elapsed_ms,
                    }
            except Exception as exc:
                ai_err = str(exc)

            if not fallback_local:
                return {
                    "ok": False,
                    "error_code": "HF_ZEROGPU_LIMIT",
                    "error": f"AI Dudak Senkronu (LatentSync) şu an yoğun: {ai_err}",
                }

            # 4. Graceful local speaking-portrait fallback (motion + voiceover + burned caption)
            mixed_path = tmp_dir / "mixed_local.mp4"
            mix_audio_into_video(
                vid_in,
                mixed_path,
                voice_path=aud_file,
                preserve_source_audio=False,
            )
            if clean_text:
                info_m = probe_media_info(mixed_path)
                mw = int(info_m["width"] or 768)
                mh = int(info_m["height"] or 768)
                sub_png = tmp_dir / "sub.png"
                _render_subtitle_overlay(clean_text, mw, mh, sub_png)
                ffmpeg_exe = _get_ffmpeg_exe()
                proc = run_managed(
                    [
                        ffmpeg_exe,
                        "-y",
                        "-i",
                        str(mixed_path),
                        "-i",
                        str(sub_png),
                        "-filter_complex",
                        "[0:v][1:v]overlay=0:0,format=yuv420p[vout]",
                        "-map",
                        "[vout]",
                        "-map",
                        "0:a:0",
                        "-c:v",
                        "libx264",
                        "-preset",
                        "fast",
                        "-crf",
                        "20",
                        "-c:a",
                        "copy",
                        "-movflags",
                        "+faststart",
                        str(out_path),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    timeout=120,
                    creationflags=_subprocess_flags(),
                )
                if proc.returncode != 0 or not out_path.is_file():
                    out_path.write_bytes(mixed_path.read_bytes())
            else:
                out_path.write_bytes(mixed_path.read_bytes())

            info = probe_media_info(out_path)
            size_bytes = out_path.stat().st_size
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            try:
                record_usage("local", "lipsync_fallback", "lipsync")
            except Exception:
                pass
            return {
                "ok": True,
                "media_type": "video",
                "filename": out_name,
                "rel_path": f"outputs/videos/{out_name}",
                "abs_path": str(out_path),
                "thumb_data_url": ensure_video_thumbnail(out_path),
                "width": int(info["width"] or 768),
                "height": int(info["height"] or 768),
                "duration": round(float(info["duration"] or aud_dur), 1),
                "has_audio": bool(info["has_audio"]),
                "model": "local_speaking_fallback",
                "model_label": "Konuşan Portre (Yerel Ses + Altyazı)",
                "engine_used": "local_speaking_fallback",
                "notice": "HF ZeroGPU Lip-Sync kotası dolu olduğu için yerel sesli portre yedeği üretildi. Gerçek dudak hareketi için Ayarlar'dan ücretsiz HuggingFace Read token ekleyip tekrar deneyin.",
                "size_kb": round(size_bytes / 1024, 1),
                "size_mb": round(size_bytes / (1024 * 1024), 2),
                "elapsed_ms": elapsed_ms,
            }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

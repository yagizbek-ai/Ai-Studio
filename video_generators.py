"""Video generation backends (free keyless AI + local motion + BYOK) for STUDIO-01."""

from __future__ import annotations

import base64
import io
import json
import math
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from generators import (
    APIError,
    DEFAULT_CF_PROXY_URL,
    KLING_API_BASE,
    OUTPUTS_DIR,
    RateLimitError,
    STYLE_MAP,
    USER_AGENT,
    _call_cloudflare_flux,
    _call_pollinations,
    _classify_error_code,
    _extract_error,
    _load_reference_image,
    _slugify,
    build_kling_auth_token,
    translate_prompt_to_english,
)
from vault import Vault


VIDEOS_DIR = OUTPUTS_DIR / "videos"
THUMBS_DIR = VIDEOS_DIR / ".thumbs"

HF_LTX_SPACE_HOST = os.environ.get(
    "STUDIO_HF_LTX_HOST",
    "https://lightricks-ltx-video-distilled.hf.space",
).rstrip("/")
HF_LTX23_SPACE_HOST = os.environ.get(
    "STUDIO_HF_LTX23_HOST",
    "https://lightricks-ltx-2-3.hf.space",
).rstrip("/")
HF_WAN_SPACE_HOST = os.environ.get(
    "STUDIO_HF_WAN_HOST",
    "https://zerogpu-aoti-wan2-2-fp8da-aoti-faster.hf.space",
).rstrip("/")

GEMINI_API_REVISION = "2026-05-20"
DEFAULT_NEG_PROMPT = (
    "worst quality, inconsistent motion, blurry, jittery, distorted, watermark, text overlay, static frame"
)

VIDEO_RESOLUTIONS: dict[str, dict[str, tuple[int, int]]] = {
    "720p": {
        "16:9": (1280, 720),
        "9:16": (720, 1280),
        "1:1": (720, 720),
    },
    "1080p": {
        "16:9": (1920, 1080),
        "9:16": (1080, 1920),
        "1:1": (1080, 1080),
    },
}

LTX_NATIVE_SIZES: dict[str, tuple[int, int]] = {
    "16:9": (704, 416),
    "9:16": (416, 704),
    "1:1": (512, 512),
}

MOTION_PRESETS: list[dict[str, str]] = [
    {"id": "ken_burns", "label": "Ken Burns"},
    {"id": "zoom_in", "label": "Yakınlaş"},
    {"id": "zoom_out", "label": "Uzaklaş"},
    {"id": "pan_right", "label": "Sağa Kaydır"},
    {"id": "pan_left", "label": "Sola Kaydır"},
    {"id": "pulse_beat", "label": "Ritmik İtiş"},
]

MOTION_MAP: dict[str, dict[str, str]] = {m["id"]: m for m in MOTION_PRESETS}

VIDEO_MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "hf_ltx_free",
        "label": "LTX-Video Distilled (Ücretsiz · Anahtarsız AI)",
        "provider": None,
        "requires_key": False,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "hf_ltx23_free",
        "label": "LTX-2.3 Audio (Ücretsiz · Anahtarsız Sesli AI)",
        "provider": None,
        "requires_key": False,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": True,
    },
    {
        "id": "hf_wan_free",
        "label": "Wan 2.2 14B AOTI (Ücretsiz · Anahtarsız AI)",
        "provider": None,
        "requires_key": False,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "local_motion",
        "label": "Sinematik Hareket Motoru (Ücretsiz · Çevrimdışı)",
        "provider": None,
        "requires_key": False,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": True,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": True,
        "has_audio": False,
    },
    {
        "id": "gemini_omni_video",
        "label": "Google Gemini — Omni 1.2 Flash (Sesli AI Video)",
        "provider": "gemini",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": True,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": True,
    },
    {
        "id": "fal_wan_video",
        "label": "Fal.ai — Wan 2.2 A14B",
        "provider": "fal",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "fal_kling_video",
        "label": "Fal.ai — Kling 2.5 Turbo Pro",
        "provider": "fal",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "openai_sora2",
        "label": "OpenAI — Sora 2 (Sesli AI Video)",
        "provider": "openai",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": True,
    },
    {
        "id": "fal_veo3",
        "label": "Fal.ai — Google Veo 3.1 (Sesli AI Video)",
        "provider": "fal",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": True,
    },
    {
        "id": "fal_hailuo",
        "label": "Fal.ai — MiniMax Hailuo 02",
        "provider": "fal",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "fal_luma_ray2",
        "label": "Fal.ai — Luma Dream Machine Ray 2",
        "provider": "fal",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "runway_gen4",
        "label": "Runway — Gen-4.5 / Gen-4 Turbo",
        "provider": "runway",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "replicate_video",
        "label": "Replicate — Kling 2.1 Video",
        "provider": "replicate",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "replicate_wan_fast",
        "label": "Replicate — Wan 2.2 Fast (Ekonomik Bulut)",
        "provider": "replicate",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": True,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "kling_direct",
        "label": "Kling AI — Doğrudan API (v2.5 Turbo)",
        "provider": "kling",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": True,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
    {
        "id": "fal_ltx_fast",
        "label": "Fal.ai — LTX-Video 13B Fast (Ekonomik Bulut)",
        "provider": "fal",
        "requires_key": True,
        "supports_t2v": True,
        "supports_i2v": True,
        "supports_two_frame": False,
        "supports_v2v": True,
        "supports_extend": True,
        "supports_motion": False,
        "has_audio": False,
    },
]

VIDEO_MODEL_MAP: dict[str, dict[str, Any]] = {m["id"]: m for m in VIDEO_MODEL_CATALOG}
SOURCE_VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}

STYLE_FFMPEG_FILTERS: dict[str, str] = {
    "none": "eq=contrast=1.06:saturation=1.06",
    "cinematic": "eq=contrast=1.14:saturation=1.18:brightness=-0.02,colorbalance=rs=0.05:bs=-0.04:bh=0.05,vignette=PI/5",
    "mono": "hue=s=0,eq=contrast=1.28:brightness=-0.03,vignette=PI/4",
    "analog": "colorbalance=rs=0.08:gs=0.03:bs=-0.07,eq=contrast=1.08:saturation=0.92,noise=alls=6:allf=t",
    "ig_editorial": "colorbalance=rs=0.06:gs=0.02:bs=-0.04,eq=brightness=0.03:contrast=1.06:saturation=1.12",
    "yt_click": "eq=contrast=1.22:saturation=1.32,unsharp=5:5:0.9:5:5:0.0",
    "anime": "eq=contrast=1.16:saturation=1.35,unsharp=3:3:1.2:3:3:0.0",
    "product": "eq=contrast=1.10:saturation=1.06,unsharp=5:5:0.8:5:5:0.0",
    "render3d": "eq=contrast=1.10:saturation=1.08,unsharp=5:5:0.8:5:5:0.0",
    "architecture": "eq=contrast=1.12:saturation=0.96,unsharp=5:5:0.8:5:5:0.0",
}


def _subprocess_flags() -> int:
    return int(getattr(subprocess, "CREATE_NO_WINDOW", 0)) if sys.platform == "win32" else 0


def _get_ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass
    which = shutil.which("ffmpeg")
    if which:
        return which
    raise APIError(
        "FFmpeg bulunamadı. 'pip install imageio-ffmpeg' komutunu çalıştırın.",
        code="FFMPEG_MISSING",
    )


def get_video_models(vault: Vault) -> list[dict[str, Any]]:
    models: list[dict[str, Any]] = []
    for entry in VIDEO_MODEL_CATALOG:
        provider = entry["provider"]
        enabled = (not entry["requires_key"]) or bool(
            provider and vault.get_raw_key(provider)
        )
        models.append(
            {
                "id": entry["id"],
                "label": entry["label"],
                "provider": provider,
                "requires_key": entry["requires_key"],
                "enabled": enabled,
                "supports_t2v": entry["supports_t2v"],
                "supports_i2v": entry["supports_i2v"],
                "supports_two_frame": entry["supports_two_frame"],
                "supports_v2v": entry["supports_v2v"],
                "supports_extend": entry["supports_extend"],
                "supports_motion": entry["supports_motion"],
                "has_audio": entry["has_audio"],
            }
        )
    return models


def get_video_motions() -> list[dict[str, str]]:
    return [{"id": m["id"], "label": m["label"]} for m in MOTION_PRESETS]


def enhance_video_prompt(prompt: str, style_id: str, vault: Vault) -> dict[str, Any]:
    """Enhance a short video prompt with cinematic camera and motion cues."""
    clean = (prompt or "").strip()
    if not clean:
        return {"ok": False, "error": "Güçlendirmek için önce kısa bir video promptu yazın."}

    style = STYLE_MAP.get(style_id or "cinematic", STYLE_MAP.get("cinematic", {"id": "cinematic", "label": "Sinematik", "suffix": ""}))
    style_label = style["label"] if style["id"] != "none" else "Sinematik"
    cf_raw = (vault.get_raw_key("cloudflare") or DEFAULT_CF_PROXY_URL).strip()

    hint_prompt = (
        f"Single smooth cinematic video shot description with camera motion, subject action, lighting, and atmosphere: {clean}"
    )
    if cf_raw.startswith(("http://", "https://")):
        proxy_url = cf_raw.rstrip("/")
        try:
            resp = requests.post(
                f"{proxy_url}/enhance",
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": USER_AGENT,
                },
                json={"prompt": hint_prompt, "style": style_label},
                timeout=25,
            )
            if resp.status_code == 200:
                enhanced = str(resp.json().get("enhanced") or "").strip()
                if enhanced:
                    return {"ok": True, "enhanced": enhanced, "source": "ai"}
        except Exception:
            pass

    detail = style["suffix"] or "cinematic film still, dramatic studio lighting"
    return {
        "ok": True,
        "enhanced": f"{clean}, smooth slow camera push-in, subtle realistic motion, stable framing, {detail}",
        "source": "local",
    }


def _ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _prepare_overscaled_frame(img_bytes: bytes, target_w: int, target_h: int, margin: float = 1.22):
    from PIL import Image, ImageOps

    ov_w = int(math.ceil(target_w * margin / 2.0) * 2)
    ov_h = int(math.ceil(target_h * margin / 2.0) * 2)
    with Image.open(io.BytesIO(img_bytes)) as im:
        rgb = im.convert("RGB")
        return ImageOps.fit(
            rgb,
            (ov_w, ov_h),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )


def _crop_motion_frame(src, target_w: int, target_h: int, progress: float, motion_id: str):
    """Return a sub-pixel smooth camera-moved RGB frame using Pillow affine transform."""
    from PIL import Image

    sw, sh = src.size
    e = _ease_in_out(progress)

    # Default scale factor (relative to overscaled image where 1.0 fits full width/height)
    if motion_id == "zoom_in":
        zoom = 1.0 + 0.16 * e
        cx, cy = 0.5, 0.5
    elif motion_id == "zoom_out":
        zoom = 1.16 - 0.16 * e
        cx, cy = 0.5, 0.5
    elif motion_id == "pan_right":
        zoom = 1.14
        cx = 0.08 + 0.84 * e
        cy = 0.5
    elif motion_id == "pan_left":
        zoom = 1.14
        cx = 0.92 - 0.84 * e
        cy = 0.5
    elif motion_id == "pulse_beat":
        pulse = 0.5 - 0.5 * math.cos(progress * math.pi * 2.0)
        zoom = 1.03 + 0.12 * pulse
        cx = 0.5 + 0.12 * math.sin(progress * math.pi)
        cy = 0.5
    else:  # ken_burns
        zoom = 1.0 + 0.14 * e
        cx = 0.25 + 0.5 * e
        cy = 0.35 + 0.3 * e

    crop_w = sw / zoom
    crop_h = sh / zoom
    max_x = max(0.0, sw - crop_w)
    max_y = max(0.0, sh - crop_h)
    x0 = max_x * max(0.0, min(1.0, cx))
    y0 = max_y * max(0.0, min(1.0, cy))

    sx = crop_w / float(target_w)
    sy = crop_h / float(target_h)
    return src.transform(
        (target_w, target_h),
        Image.Transform.AFFINE,
        (sx, 0.0, x0, 0.0, sy, y0),
        resample=Image.Resampling.BILINEAR,
    )


def _save_thumb_from_bytes(img_bytes: bytes, thumb_path: Path) -> str:
    from PIL import Image

    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    with Image.open(io.BytesIO(img_bytes)) as im:
        rgb = im.convert("RGB")
        rgb.thumbnail((480, 480), Image.Resampling.LANCZOS)
        rgb.save(thumb_path, format="JPEG", quality=84, optimize=True)
    raw = thumb_path.read_bytes()
    return f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}"


def _save_thumb_from_pil(im, thumb_path: Path) -> str:
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    copy = im.copy()
    copy.thumbnail((480, 480), copy.Resampling.LANCZOS if hasattr(copy, "Resampling") else 1)
    copy.save(thumb_path, format="JPEG", quality=84, optimize=True)
    raw = thumb_path.read_bytes()
    return f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}"


def ensure_video_thumbnail(video_path: Path) -> str:
    """Return a cached JPEG data URL thumbnail for a video file, extracting via ffmpeg if needed."""
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    thumb_path = THUMBS_DIR / f"{video_path.stem}.jpg"
    if thumb_path.is_file():
        try:
            raw = thumb_path.read_bytes()
            if len(raw) > 64:
                return f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}"
        except OSError:
            pass

    try:
        ffmpeg_exe = _get_ffmpeg_exe()
        cmd = [
            ffmpeg_exe,
            "-y",
            "-ss",
            "0.4",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-vf",
            "scale=480:-2",
            "-q:v",
            "5",
            str(thumb_path),
        ]
        proc = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20,
            creationflags=_subprocess_flags(),
        )
        if proc.returncode != 0 or not thumb_path.is_file():
            # Retry from frame 0 for ultra-short clips
            cmd[3] = "0"
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
                creationflags=_subprocess_flags(),
            )
        if thumb_path.is_file():
            raw = thumb_path.read_bytes()
            if len(raw) > 64:
                return f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}"
    except Exception:
        pass
    return ""


def _render_motion_mp4(
    start_img_bytes: bytes,
    end_img_bytes: bytes | None,
    out_path: Path,
    thumb_path: Path,
    width: int,
    height: int,
    duration: int,
    fps: int = 24,
    motion_id: str = "ken_burns",
) -> str:
    """Stream sub-pixel eased camera-motion frames directly into ffmpeg H.264 MP4."""
    from PIL import Image, ImageEnhance

    ffmpeg_exe = _get_ffmpeg_exe()
    even_w = width if width % 2 == 0 else width + 1
    even_h = height if height % 2 == 0 else height + 1
    total_frames = max(fps, int(round(duration * fps)))
    fade_frames = max(4, min(int(fps * 0.35), total_frames // 6))

    start_src = _prepare_overscaled_frame(start_img_bytes, even_w, even_h)
    end_src = _prepare_overscaled_frame(end_img_bytes, even_w, even_h) if end_img_bytes else None

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{even_w}x{even_h}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out_path),
    ]

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        creationflags=_subprocess_flags(),
    )
    thumb_data_url = ""
    thumb_idx = min(total_frames - 1, max(0, total_frames // 4))
    stderr_out = b""

    try:
        assert proc.stdin is not None
        for idx in range(total_frames):
            progress = idx / float(max(1, total_frames - 1))
            frame = _crop_motion_frame(start_src, even_w, even_h, progress, motion_id)

            if end_src is not None:
                # Smooth eased cross-dissolve between 30% and 70% of clip duration
                blend_t = (progress - 0.30) / 0.40
                if blend_t > 0.0:
                    alpha = _ease_in_out(blend_t)
                    end_frame = _crop_motion_frame(end_src, even_w, even_h, 1.0 - progress, motion_id)
                    frame = Image.blend(frame, end_frame, alpha)

            if idx == thumb_idx:
                buf = io.BytesIO()
                frame.save(buf, format="JPEG", quality=88)
                thumb_data_url = _save_thumb_from_bytes(buf.getvalue(), thumb_path)

            # Subtle fade-in / fade-out
            fade_factor = 1.0
            if idx < fade_frames:
                fade_factor = 0.25 + 0.75 * (idx / float(fade_frames))
            elif idx >= total_frames - fade_frames:
                rem = total_frames - 1 - idx
                fade_factor = 0.25 + 0.75 * (rem / float(fade_frames))
            if fade_factor < 0.995:
                frame = ImageEnhance.Brightness(frame).enhance(fade_factor)

            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr_out = proc.stderr.read() if proc.stderr else b""
        ret = proc.wait(timeout=120)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        raise

    if ret != 0 or not out_path.is_file() or out_path.stat().st_size < 1024:
        err_txt = stderr_out.decode("utf-8", errors="ignore").strip()[-320:]
        raise APIError(f"FFmpeg video kodlama hatası: {err_txt or ret}", code="FFMPEG_FAILED")

    if not thumb_data_url:
        thumb_data_url = ensure_video_thumbnail(out_path)
    return thumb_data_url


def _load_reference_video(path_str: str) -> Path:
    """Safely verify a reference video inside ./outputs/."""
    outputs_root = OUTPUTS_DIR.resolve()
    candidate = Path(path_str).resolve()
    try:
        candidate.relative_to(outputs_root)
    except ValueError as exc:
        raise ValueError("Kaynak video yalnızca outputs klasöründen seçilebilir.") from exc
    if not candidate.is_file() or candidate.suffix.lower() not in SOURCE_VIDEO_EXTENSIONS:
        raise ValueError("Geçerli bir kaynak video dosyası (MP4/WEBM/MOV) bulunamadı.")
    if candidate.stat().st_size < 1024:
        raise ValueError("Seçilen kaynak video geçersiz veya boş.")
    return candidate


def _extract_video_frame(video_path: Path, position: str = "last") -> tuple[bytes, str]:
    """Extract first or last frame from a video file as JPEG bytes."""
    ffmpeg_exe = _get_ffmpeg_exe()
    seek_args = ["-sseof", "-0.18"] if position == "last" else ["-ss", "0.1"]
    cmd = [
        ffmpeg_exe,
        "-y",
        *seek_args,
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-q:v",
        "2",
        "pipe:1",
    ]
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=30,
        creationflags=_subprocess_flags(),
    )
    if proc.returncode != 0 or len(proc.stdout) < 128:
        # Fallback to frame 0 for ultra-short videos
        cmd_fb = [
            ffmpeg_exe,
            "-y",
            "-ss",
            "0",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "-q:v",
            "2",
            "pipe:1",
        ]
        proc = subprocess.run(
            cmd_fb,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            creationflags=_subprocess_flags(),
        )
    if len(proc.stdout) < 128:
        raise APIError("Kaynak videodan kare çıkarılamadı.", code="FFMPEG_FAILED")
    return proc.stdout, "image/jpeg"


def _prep_video_for_upload(video_path: Path, max_side: int = 704, max_seconds: float = 5.0) -> bytes:
    """Trim and normalize a video to compact H.264 MP4 bytes for fast upload."""
    ffmpeg_exe = _get_ffmpeg_exe()
    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = VIDEOS_DIR / f"_prep_{uuid.uuid4().hex[:8]}.mp4"
    scale_expr = (
        f"scale='if(gte(iw,ih),min({max_side},iw),-2)':'if(gte(iw,ih),-2,min({max_side},ih))',"
        "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    )
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(video_path),
        "-t",
        str(max_seconds),
        "-vf",
        scale_expr,
        "-r",
        "24",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(tmp_path),
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=90,
            creationflags=_subprocess_flags(),
        )
        if proc.returncode != 0 or not tmp_path.is_file() or tmp_path.stat().st_size < 1024:
            err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-260:]
            raise APIError(f"Video yükleme hazırlığı başarısız: {err_txt}", code="FFMPEG_FAILED")
        return tmp_path.read_bytes()
    finally:
        tmp_path.unlink(missing_ok=True)


def _concat_videos_seamless(
    orig_path: Path,
    cont_path: Path,
    out_path: Path,
    target_w: int,
    target_h: int,
    fps: int = 24,
) -> None:
    """Normalize both clips to matching even size/fps and concatenate seamlessly."""
    ffmpeg_exe = _get_ffmpeg_exe()
    even_w = target_w if target_w % 2 == 0 else target_w + 1
    even_h = target_h if target_h % 2 == 0 else target_h + 1
    vf_pair = (
        f"[0:v]scale={even_w}:{even_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={even_w}:{even_h},setsar=1,fps={fps},format=yuv420p[v0];"
        f"[1:v]scale={even_w}:{even_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={even_w}:{even_h},setsar=1,fps={fps},format=yuv420p[v1];"
        "[v0][v1]concat=n=2:v=1:a=0[v]"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(orig_path),
        "-i",
        str(cont_path),
        "-filter_complex",
        vf_pair,
        "-map",
        "[v]",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    proc = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=150,
        creationflags=_subprocess_flags(),
    )
    if proc.returncode != 0 or not out_path.is_file() or out_path.stat().st_size < 1024:
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-300:]
        raise APIError(f"Video birleştirme hatası: {err_txt or proc.returncode}", code="FFMPEG_FAILED")


def _restyle_video_offline(
    src_path: Path,
    out_path: Path,
    thumb_path: Path,
    target_w: int,
    target_h: int,
    style_id: str,
) -> str:
    """Apply instant offline FFmpeg style & color grading while keeping audio if present."""
    ffmpeg_exe = _get_ffmpeg_exe()
    even_w = target_w if target_w % 2 == 0 else target_w + 1
    even_h = target_h if target_h % 2 == 0 else target_h + 1
    look_filter = STYLE_FFMPEG_FILTERS.get(style_id, STYLE_FFMPEG_FILTERS["cinematic"])
    vf = (
        f"scale={even_w}:{even_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={even_w}:{even_h},{look_filter}"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(src_path),
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    proc = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=150,
        creationflags=_subprocess_flags(),
    )
    if proc.returncode != 0 or not out_path.is_file() or out_path.stat().st_size < 1024:
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-300:]
        raise APIError(f"Video stil işleme hatası: {err_txt or proc.returncode}", code="FFMPEG_FAILED")
    return ensure_video_thumbnail(out_path)


def _upload_video_to_gradio(space_host: str, video_bytes: bytes, headers: dict[str, str]) -> dict[str, Any]:
    up_resp = requests.post(
        f"{space_host}/gradio_api/upload",
        headers=headers,
        files={"files": ("input.mp4", video_bytes, "video/mp4")},
        timeout=60,
    )
    if up_resp.status_code != 200:
        raise APIError(
            f"Kaynak video ücretsiz sunucuya yüklenemedi (HTTP {up_resp.status_code}).",
            code=_classify_error_code(up_resp.status_code, up_resp.text),
        )
    paths = up_resp.json()
    if not isinstance(paths, list) or not paths:
        raise APIError("Yüklenen video yolu sunucudan alınamadı.", code="HF_SPACE_ERROR")
    return {
        "video": {"path": paths[0], "meta": {"_type": "gradio.FileData"}},
        "subtitles": None,
    }


def _reencode_to_resolution(video_bytes: bytes, out_path: Path, target_w: int, target_h: int) -> None:
    """Save downloaded MP4 directly or upscale/fit cleanly when target resolution is requested."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_tmp = out_path.with_suffix(".raw.mp4")
    raw_tmp.write_bytes(video_bytes)
    try:
        ffmpeg_exe = _get_ffmpeg_exe()
        even_w = target_w if target_w % 2 == 0 else target_w + 1
        even_h = target_h if target_h % 2 == 0 else target_h + 1
        vf = (
            f"scale={even_w}:{even_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={even_w}:{even_h}"
        )
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            str(raw_tmp),
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(out_path),
        ]
        proc = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=120,
            creationflags=_subprocess_flags(),
        )
        if proc.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 1024:
            return
    except Exception:
        pass
    finally:
        if out_path.is_file() and out_path.stat().st_size > 1024:
            raw_tmp.unlink(missing_ok=True)
    # Fallback: keep original video bytes untouched
    if raw_tmp.is_file():
        raw_tmp.replace(out_path)


def _generate_base_keyframe(
    prompt: str,
    aspect_ratio: str,
    vault: Vault,
    resolution: str = "medium",
    ref_img: tuple[bytes, str] | None = None,
) -> tuple[bytes, str]:
    """Generate a free keyless base frame via Cloudflare FLUX (Pollinations fallback).

    When ``ref_img`` is provided (Character Lock), attempts FLUX.2 Klein edit to place
    the locked character into the new scene and safely falls back to ``ref_img`` itself
    on any error or safety block.
    """
    size_map = {
        "16:9": (1280, 720),
        "9:16": (720, 1280),
        "1:1": (1024, 1024),
    }
    w, h = size_map.get(aspect_ratio, (1280, 720))
    cf_cred = (vault.get_raw_key("cloudflare") or DEFAULT_CF_PROXY_URL).strip()

    if ref_img is not None:
        if cf_cred:
            try:
                return _call_cloudflare_flux(
                    prompt,
                    resolution,
                    cf_cred,
                    width=min(1024, w),
                    height=min(1024, h),
                    ref_image=ref_img,
                )
            except (APIError, RateLimitError, requests.RequestException, RuntimeError):
                pass
        return ref_img

    cf_err: Exception | None = None
    if cf_cred:
        try:
            return _call_cloudflare_flux(prompt, resolution, cf_cred, width=w, height=h)
        except (APIError, RateLimitError, requests.RequestException, RuntimeError) as exc:
            cf_err = exc

    pol_err: Exception | None = None
    try:
        return _call_pollinations(prompt, w, h)
    except RateLimitError as exc:
        if 0 < exc.retry_after <= 8:
            time.sleep(exc.retry_after + 0.5)
            try:
                return _call_pollinations(prompt, w, h)
            except (APIError, RateLimitError, requests.RequestException, RuntimeError) as retry_exc:
                pol_err = retry_exc
        else:
            pol_err = exc
    except (APIError, requests.RequestException, RuntimeError) as exc:
        pol_err = exc

    retry_s = getattr(pol_err, "retry_after", 0) or getattr(cf_err, "retry_after", 0) or 45
    raise RateLimitError(
        "Bu video motoru metinden başlangıç karesi üretirken ücretsiz görsel kotasına takıldı "
        "(Cloudflare günlük 30 görsel / Pollinations 45 sn limiti). "
        "Doğrudan metinden üreten LTX-Video / LTX-2.3 seçebilir veya Fotoğraftan Video modunda kendi görselinizi yükleyebilirsiniz.",
        retry_after=int(retry_s),
        code="KEYFRAME_LIMIT",
    )


def _resize_for_hf_upload(img_bytes: bytes, max_side: int = 832) -> tuple[bytes, str]:
    from PIL import Image

    with Image.open(io.BytesIO(img_bytes)) as im:
        rgb = im.convert("RGB")
        rgb.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        # Ensure multiples of 16 for diffusion video models
        nw = max(256, (rgb.width // 16) * 16)
        nh = max(256, (rgb.height // 16) * 16)
        if (nw, nh) != rgb.size:
            rgb = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=90)
        return buf.getvalue(), "image/jpeg"


def _hf_headers(vault: Vault) -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT}
    token = vault.get_raw_key("huggingface")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _parse_gradio_sse_video(resp: requests.Response, space_host: str) -> str:
    """Read a Gradio /call SSE stream and return the generated video URL."""
    current_event = ""
    last_data = ""
    for raw_line in resp.iter_lines(decode_unicode=True):
        if raw_line is None:
            continue
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("event:"):
            current_event = line.split(":", 1)[1].strip().lower()
        elif line.startswith("data:"):
            last_data = line.split(":", 1)[1].strip()
            if current_event == "error":
                lower = last_data.lower()
                if (
                    not last_data
                    or lower == "null"
                    or "quota" in lower
                    or "gpu" in lower
                    or "limit" in lower
                    or "exceeded" in lower
                ):
                    raise RateLimitError(
                        "Ücretsiz ZeroGPU video kullanım kotası geçici olarak doldu veya sunucu yoğun. "
                        "Diğer ücretsiz motoru, Çevrimdışı Hareket Motorunu deneyebilir veya Ayarlar'dan HuggingFace / Fal.ai anahtarı ekleyebilirsiniz.",
                        retry_after=60,
                        code="HF_ZEROGPU_LIMIT",
                    )
                raise APIError(
                    f"Ücretsiz AI video servisi hata döndürdü: {last_data[:240]}",
                    code="HF_SPACE_ERROR",
                )
            if current_event == "complete":
                try:
                    parsed = json.loads(last_data)
                except json.JSONDecodeError as exc:
                    raise APIError(
                        f"Video yanıtı çözümlenemedi: {exc}",
                        code="HF_SPACE_ERROR",
                    ) from exc
                video_obj = parsed[0] if isinstance(parsed, list) and parsed else parsed
                url = ""
                if isinstance(video_obj, dict):
                    inner = video_obj.get("video")
                    if isinstance(inner, dict):
                        url = str(inner.get("url") or "")
                        if not url and inner.get("path"):
                            url = f"{space_host}/gradio_api/file={inner['path']}"
                    else:
                        url = str(video_obj.get("url") or "")
                        if not url and video_obj.get("path"):
                            url = f"{space_host}/gradio_api/file={video_obj['path']}"
                if url:
                    return url
                raise APIError("Video bağlantısı yanıtta bulunamadı.", code="HF_SPACE_ERROR")

    raise APIError(
        "Ücretsiz AI video sunucusu beklenen yanıtı tamamlamadı.",
        code="HF_SPACE_ERROR",
    )


def _upload_to_gradio(space_host: str, img_bytes: bytes, mime_type: str, headers: dict[str, str]) -> dict[str, Any]:
    up_resp = requests.post(
        f"{space_host}/gradio_api/upload",
        headers=headers,
        files={"files": ("frame.jpg", img_bytes, mime_type)},
        timeout=45,
    )
    if up_resp.status_code != 200:
        raise APIError(
            f"Referans görsel ücretsiz video sunucusuna yüklenemedi (HTTP {up_resp.status_code}).",
            code=_classify_error_code(up_resp.status_code, up_resp.text),
        )
    paths = up_resp.json()
    if not isinstance(paths, list) or not paths:
        raise APIError("Yüklenen görsel yolu sunucudan alınamadı.", code="HF_SPACE_ERROR")
    return {"path": paths[0], "meta": {"_type": "gradio.FileData"}}


def _call_hf_ltx_free(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    vault: Vault,
    start_img: tuple[bytes, str] | None = None,
    source_video: Path | None = None,
    seed: int | None = None,
) -> bytes:
    headers = _hf_headers(vault)
    req_w, req_h = LTX_NATIVE_SIZES.get(aspect_ratio, (704, 416))
    dur_val = max(2, min(5, int(duration)))

    if source_video is not None:
        compact_bytes = _prep_video_for_upload(source_video, max_side=704, max_seconds=float(dur_val))
        vid_obj = _upload_video_to_gradio(HF_LTX_SPACE_HOST, compact_bytes, headers)
        endpoint = "video_to_video"
        mode_name = "video-to-video"
        img_arg: Any = None
        vid_arg: Any = vid_obj
    elif start_img is not None:
        small_bytes, small_mime = _resize_for_hf_upload(start_img[0], max_side=704)
        file_obj = _upload_to_gradio(HF_LTX_SPACE_HOST, small_bytes, small_mime, headers)
        endpoint = "image_to_video"
        mode_name = "image-to-video"
        img_arg = file_obj
        vid_arg = None
    else:
        endpoint = "text_to_video"
        mode_name = "text-to-video"
        img_arg = None
        vid_arg = None

    eff_seed = int(seed) if seed is not None else 42
    randomize_seed = seed is None

    submit_resp = requests.post(
        f"{HF_LTX_SPACE_HOST}/gradio_api/call/{endpoint}",
        headers={**headers, "Content-Type": "application/json"},
        json={
            "data": [
                prompt,
                DEFAULT_NEG_PROMPT,
                img_arg,
                vid_arg,
                req_h,
                req_w,
                mode_name,
                dur_val,
                9,
                eff_seed,
                randomize_seed,
                1,
                True,
            ]
        },
        timeout=30,
    )
    if submit_resp.status_code in (429, 503):
        raise RateLimitError(
            "LTX-Video ücretsiz sunucusu şu an yoğun veya kota sınırında.",
            retry_after=30,
            code=f"HTTP_{submit_resp.status_code}",
        )
    if submit_resp.status_code != 200:
        raise APIError(
            f"LTX-Video başlatılamadı (HTTP {submit_resp.status_code}): {_extract_error(submit_resp)}",
            code=_classify_error_code(submit_resp.status_code, submit_resp.text),
        )
    event_id = submit_resp.json().get("event_id")
    if not event_id:
        raise APIError("LTX-Video oturum kimliği alınamadı.", code="HF_SPACE_ERROR")

    sse_resp = requests.get(
        f"{HF_LTX_SPACE_HOST}/gradio_api/call/{endpoint}/{event_id}",
        headers=headers,
        stream=True,
        timeout=180,
    )
    if sse_resp.status_code != 200:
        raise APIError(
            f"LTX-Video akış hatası (HTTP {sse_resp.status_code}).",
            code=_classify_error_code(sse_resp.status_code, sse_resp.text),
        )
    video_url = _parse_gradio_sse_video(sse_resp, HF_LTX_SPACE_HOST)
    dl = requests.get(video_url, headers=headers, timeout=90)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"LTX-Video dosyası indirilemedi (HTTP {dl.status_code}).", code="HF_SPACE_ERROR")
    return dl.content


def _call_hf_ltx23_free(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    vault: Vault,
    start_img: tuple[bytes, str] | None = None,
    seed: int | None = None,
) -> bytes:
    """Call Lightricks LTX-2.3 Audio Gradio Space (8-param /generate_video)."""
    headers = _hf_headers(vault)
    size_map = {
        "16:9": (768, 512),
        "9:16": (512, 768),
        "1:1": (640, 640),
    }
    req_w, req_h = size_map.get(aspect_ratio, (768, 512))
    dur_val = max(2.0, min(5.0, float(duration)))
    img_arg: Any = None
    if start_img is not None:
        small_bytes, small_mime = _resize_for_hf_upload(start_img[0], max_side=768)
        img_arg = _upload_to_gradio(HF_LTX23_SPACE_HOST, small_bytes, small_mime, headers)

    eff_seed = int(seed) if seed is not None else 42
    randomize_seed = seed is None

    submit_resp = requests.post(
        f"{HF_LTX23_SPACE_HOST}/gradio_api/call/generate_video",
        headers={**headers, "Content-Type": "application/json"},
        json={
            "data": [
                img_arg,
                prompt,
                dur_val,
                False,
                eff_seed,
                randomize_seed,
                req_h,
                req_w,
            ]
        },
        timeout=30,
    )
    if submit_resp.status_code in (429, 503):
        raise RateLimitError(
            "LTX-2.3 ücretsiz sunucusu şu an yoğun veya kota sınırında.",
            retry_after=30,
            code=f"HTTP_{submit_resp.status_code}",
        )
    if submit_resp.status_code != 200:
        raise APIError(
            f"LTX-2.3 başlatılamadı (HTTP {submit_resp.status_code}): {_extract_error(submit_resp)}",
            code=_classify_error_code(submit_resp.status_code, submit_resp.text),
        )
    event_id = submit_resp.json().get("event_id")
    if not event_id:
        raise APIError("LTX-2.3 oturum kimliği alınamadı.", code="HF_SPACE_ERROR")

    sse_resp = requests.get(
        f"{HF_LTX23_SPACE_HOST}/gradio_api/call/generate_video/{event_id}",
        headers=headers,
        stream=True,
        timeout=240,
    )
    if sse_resp.status_code != 200:
        raise APIError(
            f"LTX-2.3 akış hatası (HTTP {sse_resp.status_code}).",
            code=_classify_error_code(sse_resp.status_code, sse_resp.text),
        )
    video_url = _parse_gradio_sse_video(sse_resp, HF_LTX23_SPACE_HOST)
    dl = requests.get(video_url, headers=headers, timeout=120)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"LTX-2.3 dosyası indirilemedi (HTTP {dl.status_code}).", code="HF_SPACE_ERROR")
    return dl.content


def _call_hf_wan_free(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    vault: Vault,
    start_img: tuple[bytes, str] | None = None,
    seed: int | None = None,
) -> bytes:
    headers = _hf_headers(vault)
    if start_img is None:
        # Wan 2.2 AOTI Space is I2V: generate a crisp free keyframe first via Cloudflare FLUX
        base_bytes, base_mime = _generate_base_keyframe(prompt, aspect_ratio, vault, resolution="medium")
        start_img = (base_bytes, base_mime)

    small_bytes, small_mime = _resize_for_hf_upload(start_img[0], max_side=768)
    file_obj = _upload_to_gradio(HF_WAN_SPACE_HOST, small_bytes, small_mime, headers)
    dur_val = max(2.0, min(5.0, float(duration)))
    eff_seed = int(seed) if seed is not None else 42
    randomize_seed = seed is None

    submit_resp = requests.post(
        f"{HF_WAN_SPACE_HOST}/gradio_api/call/generate_video",
        headers={**headers, "Content-Type": "application/json"},
        json={
            "data": [
                file_obj,
                prompt,
                4,
                DEFAULT_NEG_PROMPT,
                dur_val,
                1,
                1,
                eff_seed,
                randomize_seed,
            ]
        },
        timeout=30,
    )
    if submit_resp.status_code in (429, 503):
        raise RateLimitError(
            "Wan 2.2 ücretsiz sunucusu şu an yoğun veya kota sınırında.",
            retry_after=30,
            code=f"HTTP_{submit_resp.status_code}",
        )
    if submit_resp.status_code != 200:
        raise APIError(
            f"Wan 2.2 başlatılamadı (HTTP {submit_resp.status_code}): {_extract_error(submit_resp)}",
            code=_classify_error_code(submit_resp.status_code, submit_resp.text),
        )
    event_id = submit_resp.json().get("event_id")
    if not event_id:
        raise APIError("Wan 2.2 oturum kimliği alınamadı.", code="HF_SPACE_ERROR")

    sse_resp = requests.get(
        f"{HF_WAN_SPACE_HOST}/gradio_api/call/generate_video/{event_id}",
        headers=headers,
        stream=True,
        timeout=240,
    )
    if sse_resp.status_code != 200:
        raise APIError(
            f"Wan 2.2 akış hatası (HTTP {sse_resp.status_code}).",
            code=_classify_error_code(sse_resp.status_code, sse_resp.text),
        )
    video_url = _parse_gradio_sse_video(sse_resp, HF_WAN_SPACE_HOST)
    dl = requests.get(video_url, headers=headers, timeout=120)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"Wan 2.2 dosyası indirilemedi (HTTP {dl.status_code}).", code="HF_SPACE_ERROR")
    return dl.content


def _gemini_upload_file(file_bytes: bytes, mime_type: str, display_name: str, api_key: str) -> tuple[str, str]:
    resp = requests.post(
        "https://generativelanguage.googleapis.com/upload/v1beta/files?uploadType=multipart",
        headers={"x-goog-api-key": api_key, "User-Agent": USER_AGENT},
        files={
            "metadata": (None, json.dumps({"file": {"display_name": display_name}}), "application/json"),
            "file": (display_name, file_bytes, mime_type),
        },
        timeout=90,
    )
    if resp.status_code == 429:
        raise APIError(
            "Gemini video kotası doldu veya ücretsiz katmanda kapalı (HTTP 429).",
            code="GEMINI_VIDEO_BILLING",
        )
    if resp.status_code != 200:
        raise APIError(
            f"Gemini dosya yükleme hatası (HTTP {resp.status_code}): {_extract_error(resp)}",
            code=_classify_error_code(resp.status_code, resp.text),
        )
    data = resp.json()
    file_info = data.get("file", data)
    name = str(file_info.get("name") or "")
    uri = str(file_info.get("uri") or "")
    returned_mime = str(file_info.get("mimeType") or file_info.get("mime_type") or mime_type)
    state = str(file_info.get("state") or "ACTIVE").upper()

    deadline = time.time() + 120
    while state == "PROCESSING" and name and time.time() < deadline:
        time.sleep(2.5)
        poll = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/{name}",
            headers={"x-goog-api-key": api_key, "User-Agent": USER_AGENT},
            timeout=20,
        )
        if poll.status_code != 200:
            break
        pinfo = poll.json()
        state = str(pinfo.get("state") or "ACTIVE").upper()
        uri = str(pinfo.get("uri") or uri)
        if state == "FAILED":
            raise APIError("Gemini dosya işleme başarısız oldu.", code="API_ERROR")

    if not uri:
        raise APIError("Gemini dosya URI bilgisi alınamadı.", code="API_ERROR")
    return uri, returned_mime


_gemini_upload_image = _gemini_upload_file


def _extract_gemini_video_ref(payload: dict[str, Any]) -> tuple[str, str]:
    """Extract (uri, base64_data) from a Gemini Interactions response dict."""
    ov = payload.get("output_video")
    if isinstance(ov, dict):
        if ov.get("uri"):
            return str(ov["uri"]), ""
        if ov.get("data"):
            return "", str(ov["data"])

    for list_key in ("outputs", "steps"):
        items = payload.get(list_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "video":
                if item.get("uri"):
                    return str(item["uri"]), ""
                if item.get("data"):
                    return "", str(item["data"])
            content = item.get("content") or item.get("parts") or []
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "video":
                        if part.get("uri"):
                            return str(part["uri"]), ""
                        if part.get("data"):
                            return "", str(part["data"])
    return "", ""


def _call_gemini_omni_video(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    resolution: str,
    api_key: str,
    start_img: tuple[bytes, str] | None = None,
    end_img: tuple[bytes, str] | None = None,
    source_video: Path | None = None,
    task_mode: str = "t2v",
    char_consistency: bool = False,
) -> bytes:
    """Call Google Gemini Omni 1.2 Flash via Interactions REST API (no extra SDK required)."""
    input_parts: list[dict[str, Any]] = []
    prompt_text = prompt.strip()

    if source_video is not None:
        v_bytes = _prep_video_for_upload(source_video, max_side=1280, max_seconds=15.0)
        v_uri, v_mime = _gemini_upload_file(v_bytes, "video/mp4", "source.mp4", api_key)
        input_parts.append({"type": "video", "uri": v_uri, "mime_type": v_mime})
        if task_mode == "extend":
            if not any(tok in prompt_text.lower() for tok in ("extend", "continue", "continuation", "keep going")):
                prompt_text = f"Extend this video. {prompt_text}".strip()
            dur_int = max(3, min(10, int(duration)))
        else:
            if "keep everything else" not in prompt_text.lower():
                prompt_text = f"{prompt_text}. Keep everything else the same."
            dur_int = max(3, min(15, int(duration)))
    else:
        if start_img is not None:
            s_uri, s_mime = _gemini_upload_file(start_img[0], start_img[1], "start_frame.jpg", api_key)
            input_parts.append({"type": "image", "uri": s_uri, "mime_type": s_mime})

        if start_img is not None and end_img is not None:
            e_uri, e_mime = _gemini_upload_file(end_img[0], end_img[1], "end_frame.jpg", api_key)
            input_parts.append({"type": "image", "uri": e_uri, "mime_type": e_mime})
            prompt_text = f"{prompt_text}. Use the first image as the starting frame and the second image as the final frame."
            dur_int = max(3, min(10, int(duration)))
        elif start_img is not None:
            if char_consistency:
                prompt_text = (
                    "Keep the exact same person/character identity, face, hair, clothing, and visual features "
                    f"from the reference image throughout the entire video. {prompt_text}. Use this image as the starting frame."
                )
            else:
                prompt_text = f"{prompt_text}. Use this image as the starting frame."
            dur_int = max(3, min(15, int(duration)))
        else:
            dur_int = max(3, min(15, int(duration)))

    input_parts.append({"type": "text", "text": prompt_text})

    api_aspect = aspect_ratio if aspect_ratio in ("16:9", "9:16") else "16:9"
    api_res = resolution if resolution in ("360p", "720p", "1080p", "4k") else "720p"

    resp = requests.post(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Api-Revision": GEMINI_API_REVISION,
            "User-Agent": USER_AGENT,
        },
        json={
            "model": "gemini-omni-1.2-flash",
            "input": input_parts,
            "response_format": {
                "type": "video",
                "delivery": "uri",
                "aspect_ratio": api_aspect,
                "duration": f"{dur_int}s",
                "resolution": api_res,
            },
        },
        timeout=360,
    )
    if resp.status_code == 429:
        raise APIError(
            "Gemini Omni 1.2 Flash video üretim kotası doldu veya ücretsiz katmanda kapalı (HTTP 429). "
            "Google AI Studio'da faturalandırmayı (billing) açabilir veya ücretsiz LTX-Video / Wan 2.2 seçebilirsiniz.",
            code="GEMINI_VIDEO_BILLING",
        )
    if resp.status_code != 200:
        detail = _extract_error(resp)
        raise APIError(f"Gemini Omni HTTP {resp.status_code}: {detail}", code=_classify_error_code(resp.status_code, detail))

    payload = resp.json()
    vid_uri, b64_data = _extract_gemini_video_ref(payload)
    if b64_data:
        return base64.b64decode(b64_data)
    if not vid_uri:
        raise APIError("Gemini Omni yanıtında video verisi bulunamadı.", code="API_ERROR")

    dl_url = vid_uri
    if "generativelanguage.googleapis.com" in vid_uri and "alt=media" not in vid_uri:
        dl_url = f"{vid_uri.rstrip('/')}:download?alt=media"
    dl = requests.get(
        dl_url,
        headers={"x-goog-api-key": api_key, "User-Agent": USER_AGENT},
        timeout=180,
    )
    if dl.status_code != 200:
        # Retry direct URI without :download suffix
        dl = requests.get(
            vid_uri,
            headers={"x-goog-api-key": api_key, "User-Agent": USER_AGENT},
            timeout=180,
        )
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"Gemini video dosyası indirilemedi (HTTP {dl.status_code}).", code="API_ERROR")
    return dl.content


def _call_fal_video_queue(
    endpoint: str,
    body: dict[str, Any],
    api_key: str,
    timeout_s: int = 360,
) -> bytes:
    """Submit a flat JSON job to Fal.ai async Queue REST API, poll until done, and download MP4."""
    headers = {
        "Authorization": f"Key {api_key}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    submit_resp = requests.post(
        f"https://queue.fal.run/{endpoint}",
        headers=headers,
        json=body,
        timeout=45,
    )
    if submit_resp.status_code != 200:
        detail = _extract_error(submit_resp)
        raise APIError(
            f"Fal.ai kuyruk hatası (HTTP {submit_resp.status_code}): {detail}",
            code=_classify_error_code(submit_resp.status_code, detail),
        )
    ticket = submit_resp.json()
    status_url = str(ticket.get("status_url") or "")
    response_url = str(ticket.get("response_url") or "")
    if not status_url or not response_url:
        raise APIError("Fal.ai kuyruk yanıtında takip bağlantısı bulunamadı.", code="FAL_QUEUE_FAILED")

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        st_resp = requests.get(status_url, headers=headers, timeout=30)
        if st_resp.status_code not in (200, 202):
            raise APIError(
                f"Fal.ai durum kontrolü başarısız (HTTP {st_resp.status_code}).",
                code="FAL_QUEUE_FAILED",
            )
        st_data = st_resp.json()
        status = str(st_data.get("status") or "").upper()
        if status == "COMPLETED":
            break
        if status in ("FAILED", "CANCELLED"):
            raise APIError(
                f"Fal.ai video üretimi başarısız oldu ({status}).",
                code="FAL_QUEUE_FAILED",
            )
        time.sleep(3.0)
    else:
        raise APIError("Fal.ai video üretimi zaman aşımına uğradı.", code="TIMEOUT")

    res_resp = requests.get(response_url, headers=headers, timeout=45)
    if res_resp.status_code != 200:
        raise APIError(
            f"Fal.ai sonuç alınamadı (HTTP {res_resp.status_code}).",
            code="FAL_QUEUE_FAILED",
        )
    res_data = res_resp.json()
    video_obj = res_data.get("video") or {}
    vid_url = video_obj.get("url") if isinstance(video_obj, dict) else ""
    if not vid_url:
        raise APIError("Fal.ai yanıtında video bağlantısı bulunamadı.", code="FAL_QUEUE_FAILED")

    dl = requests.get(vid_url, headers={"User-Agent": USER_AGENT}, timeout=120)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"Fal.ai video dosyası indirilemedi (HTTP {dl.status_code}).", code="FAL_QUEUE_FAILED")
    return dl.content


def _call_openai_sora2(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    api_key: str,
    start_img: tuple[bytes, str] | None = None,
    timeout_s: int = 420,
) -> bytes:
    """Call OpenAI Sora 2 REST API (/v1/videos) -> poll -> download MP4 content."""
    size = "720x1280" if aspect_ratio == "9:16" else ("1024x1024" if aspect_ratio == "1:1" else "1280x720")
    seconds = "12" if duration >= 10 else ("8" if duration >= 6 else "4")
    headers = {"Authorization": f"Bearer {api_key}", "User-Agent": USER_AGENT}

    if start_img is not None:
        resp = requests.post(
            "https://api.openai.com/v1/videos",
            headers=headers,
            data={"model": "sora-2", "prompt": prompt, "seconds": seconds, "size": size},
            files={"input_reference": ("start.jpg", start_img[0], start_img[1])},
            timeout=60,
        )
    else:
        resp = requests.post(
            "https://api.openai.com/v1/videos",
            headers={**headers, "Content-Type": "application/json"},
            json={"model": "sora-2", "prompt": prompt, "seconds": seconds, "size": size},
            timeout=60,
        )
    if resp.status_code != 200 and resp.status_code != 202:
        detail = _extract_error(resp)
        raise APIError(
            f"OpenAI Sora 2 HTTP {resp.status_code}: {detail}",
            code="OPENAI_VIDEO_FAILED" if resp.status_code >= 500 else _classify_error_code(resp.status_code, detail),
        )
    job = resp.json()
    vid_id = str(job.get("id") or "")
    if not vid_id:
        raise APIError("OpenAI Sora 2 yanıtında görev kimliği (id) bulunamadı.", code="OPENAI_VIDEO_FAILED")

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        st_resp = requests.get(
            f"https://api.openai.com/v1/videos/{vid_id}",
            headers=headers,
            timeout=30,
        )
        if st_resp.status_code not in (200, 202):
            raise APIError(
                f"OpenAI Sora 2 durum kontrolü başarısız (HTTP {st_resp.status_code}).",
                code="OPENAI_VIDEO_FAILED",
            )
        st_data = st_resp.json()
        status = str(st_data.get("status") or "").lower()
        if status == "completed":
            break
        if status in ("failed", "cancelled", "expired"):
            err_msg = str(st_data.get("error") or status)
            raise APIError(f"OpenAI Sora 2 başarısız: {err_msg}", code="OPENAI_VIDEO_FAILED")
        time.sleep(4.0)
    else:
        raise APIError("OpenAI Sora 2 üretimi zaman aşımına uğradı.", code="TIMEOUT")

    dl = requests.get(
        f"https://api.openai.com/v1/videos/{vid_id}/content",
        headers=headers,
        timeout=180,
    )
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"OpenAI Sora 2 videosu indirilemedi (HTTP {dl.status_code}).", code="OPENAI_VIDEO_FAILED")
    return dl.content


def _call_runway_gen4(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    api_key: str,
    start_img: tuple[bytes, str] | None = None,
    timeout_s: int = 360,
) -> bytes:
    """Call Runway Developer API (gen4_turbo for I2V, gen4.5 for T2V) -> poll -> download MP4."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "X-Runway-Version": "2024-11-06",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    ratio = "720:1280" if aspect_ratio == "9:16" else ("960:960" if aspect_ratio == "1:1" else "1280:720")
    dur = 10 if duration >= 8 else 5

    if start_img is not None:
        endpoint = "https://api.dev.runwayml.com/v1/image_to_video"
        body: dict[str, Any] = {
            "model": "gen4_turbo",
            "promptImage": _to_data_url(start_img[0], start_img[1]),
            "promptText": prompt,
            "ratio": ratio,
            "duration": dur,
        }
    else:
        endpoint = "https://api.dev.runwayml.com/v1/text_to_video"
        body = {
            "model": "gen4.5",
            "promptText": prompt,
            "ratio": ratio,
            "duration": dur,
        }

    resp = requests.post(endpoint, headers=headers, json=body, timeout=45)
    if resp.status_code not in (200, 201, 202):
        detail = _extract_error(resp)
        raise APIError(
            f"Runway HTTP {resp.status_code}: {detail}",
            code="RUNWAY_FAILED" if resp.status_code >= 500 else _classify_error_code(resp.status_code, detail),
        )
    task_id = str(resp.json().get("id") or "")
    if not task_id:
        raise APIError("Runway yanıtında görev kimliği bulunamadı.", code="RUNWAY_FAILED")

    deadline = time.time() + timeout_s
    out_url = ""
    while time.time() < deadline:
        st_resp = requests.get(
            f"https://api.dev.runwayml.com/v1/tasks/{task_id}",
            headers=headers,
            timeout=30,
        )
        if st_resp.status_code not in (200, 202):
            raise APIError(f"Runway durum kontrolü hatası (HTTP {st_resp.status_code}).", code="RUNWAY_FAILED")
        st_data = st_resp.json()
        status = str(st_data.get("status") or "").upper()
        if status == "SUCCEEDED":
            outputs = st_data.get("output") or []
            out_url = str(outputs[0] if isinstance(outputs, list) and outputs else outputs)
            break
        if status in ("FAILED", "CANCELLED"):
            raise APIError(f"Runway görevi başarısız: {st_data.get('failure') or status}", code="RUNWAY_FAILED")
        time.sleep(4.0)
    else:
        raise APIError("Runway video üretimi zaman aşımına uğradı.", code="TIMEOUT")

    if not out_url or not out_url.startswith("http"):
        raise APIError("Runway yanıtında video bağlantısı bulunamadı.", code="RUNWAY_FAILED")
    dl = requests.get(out_url, headers={"User-Agent": USER_AGENT}, timeout=120)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"Runway video dosyası indirilemedi (HTTP {dl.status_code}).", code="RUNWAY_FAILED")
    return dl.content


def _call_replicate_video(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    api_key: str,
    start_img: tuple[bytes, str] | None = None,
    timeout_s: int = 360,
) -> bytes:
    """Call Replicate Kling 2.1 model predictions API -> poll -> download MP4."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    inp: dict[str, Any] = {
        "prompt": prompt,
        "duration": 10 if duration >= 8 else 5,
        "aspect_ratio": aspect_ratio if aspect_ratio in ("16:9", "9:16", "1:1") else "16:9",
    }
    if start_img is not None:
        inp["start_image"] = _to_data_url(start_img[0], start_img[1])

    resp = requests.post(
        "https://api.replicate.com/v1/models/kwaivgi/kling-v2.1/predictions",
        headers=headers,
        json={"input": inp},
        timeout=45,
    )
    if resp.status_code not in (200, 201, 202):
        detail = _extract_error(resp)
        raise APIError(
            f"Replicate HTTP {resp.status_code}: {detail}",
            code="REPLICATE_FAILED" if resp.status_code >= 500 else _classify_error_code(resp.status_code, detail),
        )
    data = resp.json()
    poll_url = str((data.get("urls") or {}).get("get") or "")
    if not poll_url:
        raise APIError("Replicate yanıtında takip bağlantısı bulunamadı.", code="REPLICATE_FAILED")

    deadline = time.time() + timeout_s
    out_url = ""
    while time.time() < deadline:
        st_resp = requests.get(poll_url, headers=headers, timeout=30)
        if st_resp.status_code not in (200, 202):
            raise APIError(f"Replicate durum hatası (HTTP {st_resp.status_code}).", code="REPLICATE_FAILED")
        st_data = st_resp.json()
        status = str(st_data.get("status") or "").lower()
        if status == "succeeded":
            output = st_data.get("output")
            out_url = str(output[0] if isinstance(output, list) and output else output or "")
            break
        if status in ("failed", "canceled"):
            raise APIError(f"Replicate görevi başarısız: {st_data.get('error') or status}", code="REPLICATE_FAILED")
        time.sleep(4.0)
    else:
        raise APIError("Replicate video üretimi zaman aşımına uğradı.", code="TIMEOUT")

    if not out_url or not out_url.startswith("http"):
        raise APIError("Replicate yanıtında video bağlantısı bulunamadı.", code="REPLICATE_FAILED")
    dl = requests.get(out_url, headers={"User-Agent": USER_AGENT}, timeout=120)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"Replicate video dosyası indirilemedi (HTTP {dl.status_code}).", code="REPLICATE_FAILED")
    return dl.content


def _call_replicate_wan_fast(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    resolution: str,
    api_key: str,
    start_img: tuple[bytes, str] | None = None,
    end_img: tuple[bytes, str] | None = None,
    seed: int | None = None,
    timeout_s: int = 360,
) -> bytes:
    """Call economical Replicate Wan 2.2 Fast (t2v or i2v with optional last_image & seed)."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    slug = "wan-video/wan-2.2-i2v-fast" if start_img is not None else "wan-video/wan-2.2-t2v-fast"
    inp: dict[str, Any] = {
        "prompt": prompt,
        "resolution": "720p" if resolution == "1080p" else "480p",
        "num_frames": 100 if duration >= 7 else 81,
    }
    if start_img is not None:
        inp["image"] = _to_data_url(start_img[0], start_img[1])
        if end_img is not None:
            inp["last_image"] = _to_data_url(end_img[0], end_img[1])
    else:
        inp["aspect_ratio"] = "9:16" if aspect_ratio == "9:16" else "16:9"
    if seed is not None:
        inp["seed"] = int(seed)

    resp = requests.post(
        f"https://api.replicate.com/v1/models/{slug}/predictions",
        headers=headers,
        json={"input": inp},
        timeout=45,
    )
    if resp.status_code not in (200, 201, 202):
        detail = _extract_error(resp)
        raise APIError(
            f"Replicate Wan 2.2 Fast HTTP {resp.status_code}: {detail}",
            code="REPLICATE_FAILED" if resp.status_code >= 500 else _classify_error_code(resp.status_code, detail),
        )
    data = resp.json()
    poll_url = str((data.get("urls") or {}).get("get") or "")
    if not poll_url:
        raise APIError("Replicate yanıtında takip bağlantısı bulunamadı.", code="REPLICATE_FAILED")

    deadline = time.time() + timeout_s
    out_url = ""
    while time.time() < deadline:
        st_resp = requests.get(poll_url, headers=headers, timeout=30)
        if st_resp.status_code not in (200, 202):
            raise APIError(f"Replicate durum hatası (HTTP {st_resp.status_code}).", code="REPLICATE_FAILED")
        st_data = st_resp.json()
        status = str(st_data.get("status") or "").lower()
        if status == "succeeded":
            output = st_data.get("output")
            out_url = str(output[0] if isinstance(output, list) and output else output or "")
            break
        if status in ("failed", "canceled"):
            raise APIError(f"Replicate görevi başarısız: {st_data.get('error') or status}", code="REPLICATE_FAILED")
        time.sleep(3.5)
    else:
        raise APIError("Replicate video üretimi zaman aşımına uğradı.", code="TIMEOUT")

    if not out_url or not out_url.startswith("http"):
        raise APIError("Replicate yanıtında video bağlantısı bulunamadı.", code="REPLICATE_FAILED")
    dl = requests.get(out_url, headers={"User-Agent": USER_AGENT}, timeout=120)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"Replicate video dosyası indirilemedi (HTTP {dl.status_code}).", code="REPLICATE_FAILED")
    return dl.content


def _call_kling_direct(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    api_key: str,
    start_img: tuple[bytes, str] | None = None,
    end_img: tuple[bytes, str] | None = None,
    timeout_s: int = 360,
) -> bytes:
    """Call official direct Kling AI REST API (supports ACCESS_KEY:SECRET_KEY JWT or single API key)."""
    token = build_kling_auth_token(api_key)
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    kind = "image2video" if start_img is not None else "text2video"
    body: dict[str, Any] = {
        "model_name": "kling-v2-5-turbo",
        "prompt": prompt,
        "negative_prompt": DEFAULT_NEG_PROMPT,
        "duration": "10" if duration >= 8 else "5",
        "mode": "std",
    }
    if start_img is not None:
        # Kling requires raw base64 WITHOUT data:image/...;base64, prefix
        s_bytes, _ = _resize_for_hf_upload(start_img[0], max_side=1280)
        body["image"] = base64.b64encode(s_bytes).decode("ascii")
        if end_img is not None:
            e_bytes, _ = _resize_for_hf_upload(end_img[0], max_side=1280)
            body["image_tail"] = base64.b64encode(e_bytes).decode("ascii")
    else:
        body["aspect_ratio"] = aspect_ratio if aspect_ratio in ("16:9", "9:16", "1:1") else "16:9"

    bases = [KLING_API_BASE]
    if KLING_API_BASE != "https://api.klingai.com":
        bases.append("https://api.klingai.com")

    used_base = KLING_API_BASE
    data: dict[str, Any] = {}
    for idx, base_url in enumerate(bases):
        try:
            resp = requests.post(
                f"{base_url}/v1/videos/{kind}",
                headers=headers,
                json=body,
                timeout=45,
            )
        except requests.ConnectionError:
            if idx + 1 < len(bases):
                continue
            raise
        try:
            parsed = resp.json()
            data = parsed if isinstance(parsed, dict) else {}
        except ValueError:
            data = {}
        code = data.get("code")
        msg = str(data.get("message") or _extract_error(resp))
        lower_msg = msg.lower()
        if (resp.status_code in (401, 403) or code in (1000, 1001, 1002, 1003, 1004)) and idx + 1 < len(bases):
            continue
        if code in (1100, 1101, 1102) or any(tok in lower_msg for tok in ("balance", "insufficient", "resource pack")):
            raise APIError(
                "Kling AI API bakiyesi yetersiz. Kling web sitesindeki ücretsiz krediler ile Developer API kredileri ayrıdır; "
                "API kullanımı için Kling Developer Console'dan API Resource Pack gerekir.",
                code="KLING_BALANCE",
            )
        if resp.status_code != 200 or code != 0:
            raise APIError(
                f"Kling AI HTTP {resp.status_code}: {msg}",
                code="KLING_FAILED" if resp.status_code >= 500 else _classify_error_code(resp.status_code, msg),
            )
        used_base = base_url
        break

    task_id = str((data.get("data") or {}).get("task_id") or "")
    if not task_id:
        raise APIError("Kling AI yanıtında görev kimliği (task_id) bulunamadı.", code="KLING_FAILED")

    deadline = time.time() + timeout_s
    out_url = ""
    while time.time() < deadline:
        st_resp = requests.get(
            f"{used_base}/v1/videos/{kind}/{task_id}",
            headers=headers,
            timeout=30,
        )
        if st_resp.status_code not in (200, 202):
            raise APIError(f"Kling AI durum kontrolü hatası (HTTP {st_resp.status_code}).", code="KLING_FAILED")
        st_data = st_resp.json()
        sdata = st_data.get("data") or {}
        status = str(sdata.get("task_status") or "").lower()
        if status == "succeed":
            videos = ((sdata.get("task_result") or {}).get("videos")) or []
            if videos and isinstance(videos[0], dict):
                out_url = str(videos[0].get("url") or "")
            break
        if status in ("failed", "canceled", "cancelled"):
            reason = str(sdata.get("task_status_msg") or st_data.get("message") or status)
            raise APIError(f"Kling AI görevi başarısız: {reason}", code="KLING_FAILED")
        time.sleep(4.0)
    else:
        raise APIError("Kling AI video üretimi zaman aşımına uğradı.", code="TIMEOUT")

    if not out_url or not out_url.startswith("http"):
        raise APIError("Kling AI yanıtında video bağlantısı bulunamadı.", code="KLING_FAILED")
    dl = requests.get(out_url, headers={"User-Agent": USER_AGENT}, timeout=120)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(f"Kling AI video dosyası indirilemedi (HTTP {dl.status_code}).", code="KLING_FAILED")
    return dl.content


def _to_data_url(img_bytes: bytes, mime_type: str) -> str:
    return f"data:{mime_type};base64,{base64.b64encode(img_bytes).decode('ascii')}"


def generate_video(
    prompt: str,
    mode: str = "t2v",
    model_id: str = "hf_ltx_free",
    aspect_ratio: str = "16:9",
    duration: int = 5,
    resolution: str = "720p",
    motion_id: str = "ken_burns",
    style_id: str = "cinematic",
    auto_translate: bool = True,
    start_frame_path: str = "",
    end_frame_path: str = "",
    source_video_path: str = "",
    generate_audio: bool = False,
    voice_id: str = "none",
    narration_text: str = "",
    ambient_id: str = "none",
    music_path: str = "",
    character_id: str = "",
    seed: int | None = None,
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Generate, edit (v2v), or extend a video with optional audio and Character Lock consistency."""
    v = vault or Vault()
    model = VIDEO_MODEL_MAP.get(model_id)
    if not model:
        return {"ok": False, "error": f"Geçersiz video modeli: {model_id}"}

    if mode in ("v2v", "extend"):
        eff_mode = mode
    elif mode == "i2v" or start_frame_path:
        eff_mode = "i2v"
    else:
        eff_mode = "t2v"

    # Load optional locked character for visual consistency across frames/videos
    from characters import build_consistency_prompt, get_character

    char_entry = get_character(character_id) if character_id else None
    char_img: tuple[bytes, str] | None = None
    if char_entry and char_entry.get("image_path"):
        try:
            char_img = _load_reference_image(str(char_entry["image_path"]))
        except Exception:
            char_img = None
    eff_seed: int | None = None
    try:
        if seed is not None and int(seed) > 0:
            eff_seed = int(seed)
        elif char_entry and int(char_entry.get("seed") or 0) > 0:
            eff_seed = int(char_entry["seed"])
    except (TypeError, ValueError):
        eff_seed = None

    clean_prompt = (prompt or "").strip()
    if eff_mode == "t2v" and not clean_prompt:
        return {"ok": False, "error": "Lütfen bir video promptu girin."}
    if model_id != "local_motion" and not clean_prompt:
        return {"ok": False, "error": "Lütfen hareketi veya değişikliği tarif eden bir prompt girin."}
    if eff_mode == "i2v" and not start_frame_path:
        return {"ok": False, "error": "Fotoğraftan Video modu için bir başlangıç fotoğrafı seçin."}
    if eff_mode in ("v2v", "extend") and not source_video_path:
        return {"ok": False, "error": "Video düzenleme veya uzatma için önce bir kaynak video seçin."}

    res_key = resolution if resolution in VIDEO_RESOLUTIONS else "720p"
    ratio_key = aspect_ratio if aspect_ratio in VIDEO_RESOLUTIONS[res_key] else "16:9"
    target_w, target_h = VIDEO_RESOLUTIONS[res_key][ratio_key]
    max_dur = 30 if model_id == "local_motion" else 15
    dur_int = max(3, min(max_dur, int(duration or 5)))
    motion_key = motion_id if motion_id in MOTION_MAP else "ken_burns"
    style_key = style_id if style_id in STYLE_MAP else "cinematic"

    api_key: str | None = None
    if model["requires_key"]:
        provider = str(model["provider"])
        api_key = v.get_raw_key(provider)
        if not api_key:
            return {
                "ok": False,
                "error": f"Bu video modeli için {provider.upper()} API anahtarı gerekli. Ayarlar sekmesinden ekleyebilirsiniz.",
            }

    start_img: tuple[bytes, str] | None = None
    end_img: tuple[bytes, str] | None = None
    source_video: Path | None = None
    if eff_mode in ("v2v", "extend"):
        try:
            source_video = _load_reference_video(source_video_path)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
    else:
        if start_frame_path:
            try:
                start_img = _load_reference_image(start_frame_path)
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
        if end_frame_path:
            try:
                end_img = _load_reference_image(end_frame_path)
            except Exception as exc:
                return {"ok": False, "error": str(exc)}

    start_t = time.perf_counter()
    effective_prompt = clean_prompt or "smooth cinematic camera motion"
    detected_lang = "unknown"
    was_translated = False
    if clean_prompt and auto_translate:
        effective_prompt, detected_lang, was_translated = translate_prompt_to_english(clean_prompt)

    style_suffix = STYLE_MAP.get(style_key, {}).get("suffix", "")
    if eff_mode in ("t2v", "v2v") and style_suffix:
        effective_prompt = f"{effective_prompt}, {style_suffix}"

    if char_entry:
        char_desc = str(char_entry.get("description") or "").strip()
        if char_desc and auto_translate:
            char_desc, _, _ = translate_prompt_to_english(char_desc)
        effective_prompt = build_consistency_prompt(effective_prompt, char_desc)

    effective_start_img: tuple[bytes, str] | None = start_img or char_img

    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_hex = uuid.uuid4().hex[:4]
    mode_tag = f"_{eff_mode}" if eff_mode in ("v2v", "extend") else ""
    filename = f"{timestamp}_{_slugify(clean_prompt or motion_key, max_len=24)}{mode_tag}_{short_hex}.mp4"
    out_path = VIDEOS_DIR / filename
    cont_tmp = VIDEOS_DIR / f"_cont_{short_hex}.mp4"
    thumb_path = THUMBS_DIR / f"{out_path.stem}.jpg"
    thumb_data_url = ""
    fps = 24

    try:
        if model_id == "local_motion":
            if eff_mode == "v2v" and source_video is not None:
                thumb_data_url = _restyle_video_offline(
                    source_video, out_path, thumb_path, target_w, target_h, style_key
                )
            elif eff_mode == "extend" and source_video is not None:
                last_bytes, _ = _extract_video_frame(source_video, "last")
                _render_motion_mp4(
                    last_bytes,
                    None,
                    cont_tmp,
                    thumb_path,
                    target_w,
                    target_h,
                    dur_int,
                    fps=fps,
                    motion_id=motion_key,
                )
                _concat_videos_seamless(source_video, cont_tmp, out_path, target_w, target_h, fps=fps)
                thumb_data_url = ensure_video_thumbnail(out_path)
            else:
                base_bytes: bytes
                if start_img is not None:
                    base_bytes = start_img[0]
                else:
                    base_bytes, _ = _generate_base_keyframe(
                        effective_prompt,
                        ratio_key,
                        v,
                        resolution="high" if res_key == "1080p" else "medium",
                        ref_img=char_img,
                    )
                end_bytes = end_img[0] if end_img is not None else None
                thumb_data_url = _render_motion_mp4(
                    base_bytes,
                    end_bytes,
                    out_path,
                    thumb_path,
                    target_w,
                    target_h,
                    dur_int,
                    fps=fps,
                    motion_id=motion_key,
                )

        elif model_id == "hf_ltx_free":
            if eff_mode == "v2v" and source_video is not None:
                vid_bytes = _call_hf_ltx_free(
                    effective_prompt,
                    ratio_key,
                    dur_int,
                    v,
                    source_video=source_video,
                    seed=eff_seed,
                )
                _reencode_to_resolution(vid_bytes, out_path, target_w, target_h)
            elif eff_mode == "extend" and source_video is not None:
                last_frame = _extract_video_frame(source_video, "last")
                vid_bytes = _call_hf_ltx_free(
                    effective_prompt,
                    ratio_key,
                    dur_int,
                    v,
                    start_img=last_frame,
                    seed=eff_seed,
                )
                cont_tmp.write_bytes(vid_bytes)
                _concat_videos_seamless(source_video, cont_tmp, out_path, target_w, target_h, fps=fps)
            else:
                vid_bytes = _call_hf_ltx_free(
                    effective_prompt,
                    ratio_key,
                    dur_int,
                    v,
                    start_img=effective_start_img,
                    seed=eff_seed,
                )
                _reencode_to_resolution(vid_bytes, out_path, target_w, target_h)
            thumb_data_url = ensure_video_thumbnail(out_path)

        elif model_id == "hf_ltx23_free":
            if eff_mode == "v2v" and source_video is not None:
                first_frame = _extract_video_frame(source_video, "first")
                vid_bytes = _call_hf_ltx23_free(
                    effective_prompt,
                    ratio_key,
                    dur_int,
                    v,
                    start_img=first_frame,
                    seed=eff_seed,
                )
                _reencode_to_resolution(vid_bytes, out_path, target_w, target_h)
            elif eff_mode == "extend" and source_video is not None:
                last_frame = _extract_video_frame(source_video, "last")
                vid_bytes = _call_hf_ltx23_free(
                    effective_prompt,
                    ratio_key,
                    dur_int,
                    v,
                    start_img=last_frame,
                    seed=eff_seed,
                )
                cont_tmp.write_bytes(vid_bytes)
                _concat_videos_seamless(source_video, cont_tmp, out_path, target_w, target_h, fps=fps)
            else:
                vid_bytes = _call_hf_ltx23_free(
                    effective_prompt,
                    ratio_key,
                    dur_int,
                    v,
                    start_img=effective_start_img,
                    seed=eff_seed,
                )
                _reencode_to_resolution(vid_bytes, out_path, target_w, target_h)
            thumb_data_url = ensure_video_thumbnail(out_path)

        elif model_id == "hf_wan_free":
            if eff_mode == "v2v" and source_video is not None:
                first_frame = _extract_video_frame(source_video, "first")
                cf_cred = (v.get_raw_key("cloudflare") or DEFAULT_CF_PROXY_URL).strip()
                edit_frame = first_frame
                if cf_cred:
                    try:
                        edit_frame = _call_cloudflare_flux(
                            effective_prompt,
                            "medium",
                            cf_cred,
                            width=768,
                            height=512 if ratio_key == "16:9" else (768 if ratio_key == "1:1" else 512),
                            ref_image=first_frame,
                        )
                    except (APIError, RateLimitError, requests.RequestException, RuntimeError):
                        pass
                vid_bytes = _call_hf_wan_free(effective_prompt, ratio_key, dur_int, v, start_img=edit_frame, seed=eff_seed)
                _reencode_to_resolution(vid_bytes, out_path, target_w, target_h)
            elif eff_mode == "extend" and source_video is not None:
                last_frame = _extract_video_frame(source_video, "last")
                vid_bytes = _call_hf_wan_free(effective_prompt, ratio_key, dur_int, v, start_img=last_frame, seed=eff_seed)
                cont_tmp.write_bytes(vid_bytes)
                _concat_videos_seamless(source_video, cont_tmp, out_path, target_w, target_h, fps=fps)
            else:
                vid_bytes = _call_hf_wan_free(effective_prompt, ratio_key, dur_int, v, start_img=effective_start_img, seed=eff_seed)
                _reencode_to_resolution(vid_bytes, out_path, target_w, target_h)
            thumb_data_url = ensure_video_thumbnail(out_path)

        elif model_id == "gemini_omni_video":
            vid_bytes = _call_gemini_omni_video(
                effective_prompt,
                ratio_key,
                dur_int,
                res_key,
                api_key or "",
                start_img=effective_start_img,
                end_img=end_img,
                source_video=source_video,
                task_mode=eff_mode,
                char_consistency=bool(char_entry),
            )
            out_path.write_bytes(vid_bytes)
            thumb_data_url = ensure_video_thumbnail(out_path)

        elif model_id == "fal_wan_video":
            if eff_mode == "extend" and source_video is not None:
                last_frame = _extract_video_frame(source_video, "last")
                endpoint = "fal-ai/wan/v2.2-a14b/image-to-video"
                body: dict[str, Any] = {
                    "prompt": effective_prompt,
                    "image_url": _to_data_url(last_frame[0], last_frame[1]),
                    "resolution": res_key,
                    "aspect_ratio": ratio_key,
                }
                if eff_seed is not None:
                    body["seed"] = eff_seed
                vid_bytes = _call_fal_video_queue(endpoint, body, api_key or "")
                cont_tmp.write_bytes(vid_bytes)
                _concat_videos_seamless(source_video, cont_tmp, out_path, target_w, target_h, fps=fps)
            elif eff_mode == "v2v" and source_video is not None:
                first_frame = _extract_video_frame(source_video, "first")
                endpoint = "fal-ai/wan/v2.2-a14b/image-to-video"
                body = {
                    "prompt": effective_prompt,
                    "image_url": _to_data_url(first_frame[0], first_frame[1]),
                    "resolution": res_key,
                    "aspect_ratio": ratio_key,
                }
                if eff_seed is not None:
                    body["seed"] = eff_seed
                vid_bytes = _call_fal_video_queue(endpoint, body, api_key or "")
                out_path.write_bytes(vid_bytes)
            elif effective_start_img is not None:
                endpoint = "fal-ai/wan/v2.2-a14b/image-to-video"
                body = {
                    "prompt": effective_prompt,
                    "image_url": _to_data_url(effective_start_img[0], effective_start_img[1]),
                    "resolution": res_key,
                    "aspect_ratio": ratio_key,
                }
                if eff_seed is not None:
                    body["seed"] = eff_seed
                vid_bytes = _call_fal_video_queue(endpoint, body, api_key or "")
                out_path.write_bytes(vid_bytes)
            else:
                endpoint = "fal-ai/wan/v2.2-a14b/text-to-video"
                body = {
                    "prompt": effective_prompt,
                    "resolution": res_key,
                    "aspect_ratio": ratio_key,
                }
                if eff_seed is not None:
                    body["seed"] = eff_seed
                vid_bytes = _call_fal_video_queue(endpoint, body, api_key or "")
                out_path.write_bytes(vid_bytes)
            thumb_data_url = ensure_video_thumbnail(out_path)

        elif model_id == "fal_kling_video":
            kling_dur = "10" if dur_int >= 8 else "5"
            if eff_mode == "extend" and source_video is not None:
                last_frame = _extract_video_frame(source_video, "last")
                endpoint = "fal-ai/kling-video/v2.5-turbo/pro/image-to-video"
                body = {
                    "prompt": effective_prompt,
                    "image_url": _to_data_url(last_frame[0], last_frame[1]),
                    "duration": kling_dur,
                }
                vid_bytes = _call_fal_video_queue(endpoint, body, api_key or "")
                cont_tmp.write_bytes(vid_bytes)
                _concat_videos_seamless(source_video, cont_tmp, out_path, target_w, target_h, fps=fps)
            elif eff_mode == "v2v" and source_video is not None:
                first_frame = _extract_video_frame(source_video, "first")
                endpoint = "fal-ai/kling-video/v2.5-turbo/pro/image-to-video"
                body = {
                    "prompt": effective_prompt,
                    "image_url": _to_data_url(first_frame[0], first_frame[1]),
                    "duration": kling_dur,
                }
                vid_bytes = _call_fal_video_queue(endpoint, body, api_key or "")
                out_path.write_bytes(vid_bytes)
            elif start_img is not None:
                endpoint = "fal-ai/kling-video/v2.5-turbo/pro/image-to-video"
                body = {
                    "prompt": effective_prompt,
                    "image_url": _to_data_url(start_img[0], start_img[1]),
                    "duration": kling_dur,
                }
                vid_bytes = _call_fal_video_queue(endpoint, body, api_key or "")
                out_path.write_bytes(vid_bytes)
            else:
                endpoint = "fal-ai/kling-video/v2.5-turbo/pro/text-to-video"
                body = {
                    "prompt": effective_prompt,
                    "duration": kling_dur,
                    "aspect_ratio": ratio_key,
                }
                vid_bytes = _call_fal_video_queue(endpoint, body, api_key or "")
                out_path.write_bytes(vid_bytes)
            thumb_data_url = ensure_video_thumbnail(out_path)

        elif model_id in (
            "openai_sora2",
            "fal_veo3",
            "fal_hailuo",
            "fal_luma_ray2",
            "fal_ltx_fast",
            "kling_direct",
            "runway_gen4",
            "replicate_video",
            "replicate_wan_fast",
        ):
            # Prepare optional frame for i2v / v2v / extend / Character Lock
            ref_frame: tuple[bytes, str] | None = effective_start_img
            if eff_mode == "extend" and source_video is not None:
                ref_frame = _extract_video_frame(source_video, "last")
            elif eff_mode == "v2v" and source_video is not None:
                ref_frame = _extract_video_frame(source_video, "first")

            if model_id == "openai_sora2":
                vid_bytes = _call_openai_sora2(effective_prompt, ratio_key, dur_int, api_key or "", start_img=ref_frame)
            elif model_id == "fal_veo3":
                ep = "fal-ai/veo3.1/image-to-video" if ref_frame is not None else "fal-ai/veo3.1"
                body = {
                    "prompt": effective_prompt,
                    "aspect_ratio": ratio_key,
                    "resolution": res_key,
                    "duration": f"{'8' if dur_int >= 7 else '5'}s",
                    "generate_audio": bool(generate_audio),
                }
                if ref_frame is not None:
                    body["image_url"] = _to_data_url(ref_frame[0], ref_frame[1])
                vid_bytes = _call_fal_video_queue(ep, body, api_key or "")
            elif model_id == "fal_hailuo":
                ep = (
                    "fal-ai/minimax/hailuo-02/standard/image-to-video"
                    if ref_frame is not None
                    else "fal-ai/minimax/hailuo-02/standard/text-to-video"
                )
                body = {"prompt": effective_prompt, "prompt_optimizer": True}
                if ref_frame is not None:
                    body["image_url"] = _to_data_url(ref_frame[0], ref_frame[1])
                vid_bytes = _call_fal_video_queue(ep, body, api_key or "")
            elif model_id == "fal_luma_ray2":
                ep = "fal-ai/luma-dream-machine/ray-2/image-to-video" if ref_frame is not None else "fal-ai/luma-dream-machine/ray-2"
                body = {"prompt": effective_prompt, "aspect_ratio": ratio_key, "loop": False}
                if ref_frame is not None:
                    body["image_url"] = _to_data_url(ref_frame[0], ref_frame[1])
                vid_bytes = _call_fal_video_queue(ep, body, api_key or "")
            elif model_id == "fal_ltx_fast":
                ep = (
                    "fal-ai/ltx-video-13b-distilled/image-to-video"
                    if ref_frame is not None
                    else "fal-ai/ltx-video-13b-distilled"
                )
                body = {"prompt": effective_prompt, "aspect_ratio": ratio_key}
                if ref_frame is not None:
                    body["image_url"] = _to_data_url(ref_frame[0], ref_frame[1])
                if eff_seed is not None:
                    body["seed"] = eff_seed
                vid_bytes = _call_fal_video_queue(ep, body, api_key or "")
            elif model_id == "kling_direct":
                vid_bytes = _call_kling_direct(
                    effective_prompt,
                    ratio_key,
                    dur_int,
                    api_key or "",
                    start_img=ref_frame,
                    end_img=end_img if eff_mode == "i2v" else None,
                )
            elif model_id == "runway_gen4":
                vid_bytes = _call_runway_gen4(effective_prompt, ratio_key, dur_int, api_key or "", start_img=ref_frame)
            elif model_id == "replicate_wan_fast":
                vid_bytes = _call_replicate_wan_fast(
                    effective_prompt,
                    ratio_key,
                    dur_int,
                    res_key,
                    api_key or "",
                    start_img=ref_frame,
                    end_img=end_img if eff_mode == "i2v" else None,
                    seed=eff_seed,
                )
            else:  # replicate_video
                vid_bytes = _call_replicate_video(effective_prompt, ratio_key, dur_int, api_key or "", start_img=ref_frame)

            if eff_mode == "extend" and source_video is not None:
                cont_tmp.write_bytes(vid_bytes)
                _concat_videos_seamless(source_video, cont_tmp, out_path, target_w, target_h, fps=fps)
            else:
                out_path.write_bytes(vid_bytes)
            thumb_data_url = ensure_video_thumbnail(out_path)

        else:
            return {"ok": False, "error": "Video modeli henüz desteklenmiyor."}

    except RateLimitError as exc:
        out_path.unlink(missing_ok=True)
        return {
            "ok": False,
            "error": str(exc),
            "error_code": exc.code,
            "retry_after": exc.retry_after,
        }
    except APIError as exc:
        out_path.unlink(missing_ok=True)
        return {
            "ok": False,
            "error": str(exc),
            "error_code": exc.code,
        }
    except requests.Timeout:
        out_path.unlink(missing_ok=True)
        return {
            "ok": False,
            "error": "Video isteği zaman aşımına uğradı. Lütfen tekrar deneyin veya daha kısa süre seçin.",
            "error_code": "TIMEOUT",
        }
    except requests.ConnectionError:
        out_path.unlink(missing_ok=True)
        return {
            "ok": False,
            "error": "İnternet bağlantısı veya video servisine erişim sağlanamadı.",
            "error_code": "NETWORK",
        }
    except Exception as exc:
        out_path.unlink(missing_ok=True)
        msg = str(exc)
        return {
            "ok": False,
            "error": msg,
            "error_code": _classify_error_code(0, msg),
        }
    finally:
        cont_tmp.unlink(missing_ok=True)

    if not out_path.is_file() or out_path.stat().st_size < 1024:
        out_path.unlink(missing_ok=True)
        return {
            "ok": False,
            "error": "Geçerli bir MP4 video dosyası oluşturulamadı.",
            "error_code": "API_ERROR",
        }

    # Optional AI voiceover / ambient / uploaded music mixing
    added_audio = False
    want_voice = bool(voice_id and voice_id != "none")
    want_ambient = bool(ambient_id and ambient_id != "none")
    want_music = bool(music_path)
    if want_voice or want_ambient or want_music:
        from audio_engine import generate_voiceover_mp3, load_reference_audio, mix_audio_into_video

        vo_tmp = VIDEOS_DIR / f"_vo_{short_hex}.mp3"
        mux_tmp = VIDEOS_DIR / f"_mux_{short_hex}.mp4"
        try:
            vo_path: Path | None = None
            if want_voice:
                speak_text = (narration_text or clean_prompt).strip()
                if speak_text:
                    generate_voiceover_mp3(speak_text, voice_id, vo_tmp, vault=v)
                    if vo_tmp.is_file() and vo_tmp.stat().st_size > 256:
                        vo_path = vo_tmp
            bg_file: Path | None = None
            if want_music:
                bg_file = load_reference_audio(music_path)
            if vo_path is not None or bg_file is not None or want_ambient:
                mix_audio_into_video(
                    out_path,
                    mux_tmp,
                    voice_path=vo_path,
                    music_path=bg_file,
                    ambient_id=ambient_id if bg_file is None else "none",
                )
                mux_tmp.replace(out_path)
                added_audio = True
        except APIError as exc:
            return {"ok": False, "error": str(exc), "error_code": exc.code}
        except Exception as exc:
            return {"ok": False, "error": f"Ses ekleme hatası: {exc}", "error_code": "AUDIO_FAILED"}
        finally:
            vo_tmp.unlink(missing_ok=True)
            mux_tmp.unlink(missing_ok=True)

    size_bytes = out_path.stat().st_size
    elapsed_ms = int((time.perf_counter() - start_t) * 1000)

    return {
        "ok": True,
        "media_type": "video",
        "filename": filename,
        "rel_path": f"outputs/videos/{filename}",
        "abs_path": str(out_path),
        "thumb_data_url": thumb_data_url,
        "width": target_w,
        "height": target_h,
        "aspect_ratio": ratio_key,
        "resolution": res_key,
        "duration": dur_int,
        "fps": fps,
        "motion": motion_key,
        "mode": eff_mode,
        "source_mode": eff_mode,
        "has_audio": bool(model["has_audio"] or added_audio),
        "model": model_id,
        "model_label": model["label"],
        "elapsed_ms": elapsed_ms,
        "size_kb": round(size_bytes / 1024, 1),
        "size_mb": round(size_bytes / (1024 * 1024), 2),
        "original_prompt": clean_prompt,
        "used_prompt": effective_prompt,
        "translated": was_translated,
        "detected_lang": detected_lang,
        "character_id": character_id if char_entry else "",
        "character_name": str(char_entry["name"]) if char_entry else "",
        "seed": eff_seed,
    }

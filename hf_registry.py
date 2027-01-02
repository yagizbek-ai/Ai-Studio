"""Centralized Hugging Face ZeroGPU & Space registry with resilient error classification."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SpaceSpec:
    key: str
    label: str
    category: str
    default_host: str
    env_var: str = ""
    endpoint: str = ""
    param_count: int = 0
    requires_zerogpu: bool = True
    fallback_hosts: tuple[str, ...] = ()
    timeout_s: int = 180


HF_SPACES: dict[str, SpaceSpec] = {
    # --- Video Generation Spaces ---
    "ltx25": SpaceSpec(
        key="ltx25",
        label="LTX-2.5 Audio",
        category="video",
        default_host="https://lightricks-ltx-2-5.hf.space",
        env_var="STUDIO_HF_LTX25_HOST",
        endpoint="run",
        param_count=10,
        requires_zerogpu=True,
        timeout_s=240,
    ),
    "hunyuan15": SpaceSpec(
        key="hunyuan15",
        label="HunyuanVideo 1.5",
        category="video",
        default_host="https://multimodalart-hunyuan-video-1-5.hf.space",
        env_var="STUDIO_HF_HUNYUAN15_HOST",
        endpoint="generate",
        param_count=8,
        requires_zerogpu=True,
        timeout_s=240,
    ),
    "minimax_h3": SpaceSpec(
        key="minimax_h3",
        label="MiniMax H3",
        category="video",
        default_host="https://multimodalart-minimax-h3.hf.space",
        env_var="STUDIO_HF_MINIMAX_H3_HOST",
        endpoint="generate",
        param_count=8,
        requires_zerogpu=True,
        timeout_s=240,
    ),
    "wan_fl": SpaceSpec(
        key="wan_fl",
        label="Wan 2.2 First-Last Frame",
        category="video",
        default_host="https://multimodalart-wan-2-2-first-last-frame.hf.space",
        env_var="STUDIO_HF_WAN_FL_HOST",
        endpoint="generate_video",
        param_count=10,
        requires_zerogpu=True,
        timeout_s=240,
    ),
    "ltx_distilled": SpaceSpec(
        key="ltx_distilled",
        label="LTX Video Distilled",
        category="video",
        default_host="https://lightricks-ltx-video-distilled.hf.space",
        env_var="STUDIO_HF_LTX_HOST",
        endpoint="generate_video",
        requires_zerogpu=True,
        timeout_s=240,
    ),
    "ltx23": SpaceSpec(
        key="ltx23",
        label="LTX-2.3",
        category="video",
        default_host="https://lightricks-ltx-2-3.hf.space",
        env_var="STUDIO_HF_LTX23_HOST",
        endpoint="run",
        requires_zerogpu=True,
        timeout_s=240,
    ),
    "wan_aoti": SpaceSpec(
        key="wan_aoti",
        label="Wan 2.2 AOTI",
        category="video",
        default_host="https://zerogpu-aoti-wan2-2-fp8da-aoti-faster.hf.space",
        env_var="STUDIO_HF_WAN_HOST",
        endpoint="generate_video",
        requires_zerogpu=True,
        fallback_hosts=("https://r3gm-wan2-2-fp8da-aoti-preview.hf.space",),
        timeout_s=240,
    ),
    "wan_aoti_backup": SpaceSpec(
        key="wan_aoti_backup",
        label="Wan 2.2 AOTI Backup",
        category="video",
        default_host="https://r3gm-wan2-2-fp8da-aoti-preview.hf.space",
        env_var="STUDIO_HF_WAN_BACKUP_HOST",
        endpoint="generate_video",
        requires_zerogpu=True,
        timeout_s=240,
    ),
    # --- Audio & Music Spaces ---
    "chatterbox_multi": SpaceSpec(
        key="chatterbox_multi",
        label="Chatterbox Multilingual TTS",
        category="audio",
        default_host="https://resembleai-chatterbox-multilingual-tts.hf.space",
        env_var="STUDIO_HF_CHATTERBOX_MULTI_HOST",
        endpoint="generate_tts_audio",
        param_count=7,
        requires_zerogpu=True,
        timeout_s=150,
    ),
    "qwen3_tts": SpaceSpec(
        key="qwen3_tts",
        label="Qwen3-TTS",
        category="audio",
        default_host="https://qwen-qwen3-tts.hf.space",
        env_var="STUDIO_HF_QWEN3_TTS_HOST",
        endpoint="generate_custom_voice",
        param_count=5,
        requires_zerogpu=True,
        timeout_s=150,
    ),
    "acemusic_flash": SpaceSpec(
        key="acemusic_flash",
        label="ACE-Music V1 Flash",
        category="audio",
        default_host="https://ace-music-ace-music-v1-flash.hf.space",
        env_var="STUDIO_HF_ACEMUSIC_HOST",
        endpoint="compose",
        param_count=6,
        requires_zerogpu=True,
        timeout_s=180,
    ),
    "chatterbox": SpaceSpec(
        key="chatterbox",
        label="Chatterbox TTS",
        category="audio",
        default_host="https://resembleai-chatterbox.hf.space",
        env_var="STUDIO_HF_CHATTERBOX_HOST",
        endpoint="generate_tts_audio",
        requires_zerogpu=True,
        timeout_s=150,
    ),
    "musicgen": SpaceSpec(
        key="musicgen",
        label="MusicGen",
        category="audio",
        default_host="https://facebook-musicgen.hf.space",
        env_var="STUDIO_HF_MUSICGEN_HOST",
        endpoint="predict",
        requires_zerogpu=True,
        timeout_s=180,
    ),
    "mmaudio": SpaceSpec(
        key="mmaudio",
        label="MMAudio Foley",
        category="audio",
        default_host="https://hkchengrex-mmaudio.hf.space",
        env_var="STUDIO_HF_MMAUDIO_HOST",
        endpoint="predict",
        requires_zerogpu=True,
        timeout_s=180,
    ),
    # --- Photo & Video Utility Spaces ---
    "rmbg_20": SpaceSpec(
        key="rmbg_20",
        label="BRIA RMBG 2.0",
        category="photo",
        default_host="https://briaai-bria-rmbg-2-0.hf.space",
        env_var="STUDIO_HF_RMBG20_HOST",
        endpoint="/image",
        param_count=1,
        requires_zerogpu=True,
        timeout_s=90,
    ),
    "rmbg_14": SpaceSpec(
        key="rmbg_14",
        label="BRIA RMBG 1.4",
        category="photo",
        default_host="https://briaai-bria-rmbg-1-4.hf.space",
        env_var="STUDIO_HF_RMBG14_HOST",
        endpoint="/run",
        param_count=1,
        requires_zerogpu=False,
        timeout_s=90,
    ),
    "rmbg_notlain": SpaceSpec(
        key="rmbg_notlain",
        label="Not-Lain Background Removal",
        category="photo",
        default_host="https://not-lain-background-removal.hf.space",
        env_var="STUDIO_HF_RMBG_NOTLAIN_HOST",
        endpoint="/png",
        param_count=1,
        requires_zerogpu=False,
        timeout_s=90,
    ),
    "finegrain_enhancer": SpaceSpec(
        key="finegrain_enhancer",
        label="Finegrain Image Enhancer",
        category="photo",
        default_host="https://finegrain-finegrain-image-enhancer.hf.space",
        env_var="STUDIO_HF_FINEGRAIN_HOST",
        endpoint="/enhance",
        requires_zerogpu=True,
        timeout_s=120,
    ),
    "latentsync": SpaceSpec(
        key="latentsync",
        label="LatentSync Lip-Sync",
        category="video",
        default_host="https://fffiloni-latentsync.hf.space",
        env_var="STUDIO_HF_LATENTSYNC_HOST",
        endpoint="/main",
        requires_zerogpu=True,
        timeout_s=240,
    ),
}


def get_space_spec(key: str) -> SpaceSpec:
    spec = HF_SPACES.get(key)
    if spec is None:
        raise KeyError(f"Unknown HF Space registry key: {key}")
    return spec


def get_space_host(key: str) -> str:
    """Resolve Space host URL honoring its optional environment variable override."""
    spec = get_space_spec(key)
    if spec.env_var:
        override = os.environ.get(spec.env_var, "").strip()
        if override:
            return override.rstrip("/")
    return spec.default_host.rstrip("/")


def get_space_candidates(key: str) -> list[str]:
    """Return primary host followed by deduplicated fallback hosts."""
    spec = get_space_spec(key)
    primary = get_space_host(key)
    out = [primary]
    for fb in spec.fallback_hosts:
        cleaned = fb.rstrip("/")
        if cleaned and cleaned not in out:
            out.append(cleaned)
    return out


def classify_hf_space_error(
    status_code: int,
    raw_text: str,
    *,
    has_token: bool = False,
    label: str = "HF Space",
) -> tuple[str, str]:
    """Map HF Space HTTP/Gradio errors into actionable error codes & user-friendly Turkish text."""
    lower = (raw_text or "").lower()

    quota_tokens = (
        "zerogpu",
        "gpu quota",
        "exceeded your gpu",
        "unlogged",
        "sign in",
        "log in to continue",
        "free gpu quota",
    )
    if status_code == 429 or any(tok in lower for tok in quota_tokens):
        if not has_token:
            return (
                "HF_TOKEN_REQUIRED",
                f"{label} ücretsiz ZeroGPU kotası için kişisel Hugging Face Read token gerekiyor (kredi kartı gerekmez).",
            )
        return (
            "HF_ZEROGPU_LIMIT",
            f"{label} ücretsiz ZeroGPU günlük kotası geçici olarak doldu. Diğer ücretsiz motorları veya Çevrimdışı Hareket Motorunu deneyin.",
        )

    schema_tokens = (
        "no endpoint",
        "invalid parameter",
        "wrong number of",
        "expected",
        "api_name",
        "not found",
        "does not exist",
        "missing required",
    )
    if status_code in (404, 422) or any(tok in lower for tok in schema_tokens):
        return (
            "HF_SCHEMA_CHANGED",
            f"{label} uzak Space arayüzü güncellenmiş olabilir. Diğer ücretsiz motorları veya Çevrimdışı Hareket Motorunu deneyin.",
        )

    busy_tokens = ("sleeping", "building", "paused", "queue full", "overloaded", "capacity")
    if status_code in (502, 503, 504) or any(tok in lower for tok in busy_tokens):
        return (
            "HTTP_503",
            f"{label} sunucusu şu an uyanıyor veya yoğun. Kısa süre sonra tekrar deneyin.",
        )

    return ("HF_SPACE_ERROR", f"{label} geçici bir hata döndürdü (HTTP {status_code}).")


def list_registered_spaces() -> list[dict[str, Any]]:
    """Return serializable registry snapshot for diagnostics or Settings views."""
    return [
        {
            "key": spec.key,
            "label": spec.label,
            "category": spec.category,
            "host": get_space_host(spec.key),
            "endpoint": spec.endpoint,
            "param_count": spec.param_count,
            "requires_zerogpu": spec.requires_zerogpu,
            "fallbacks": list(spec.fallback_hosts),
        }
        for spec in HF_SPACES.values()
    ]

"""Modular next-gen Hugging Face ZeroGPU audio & music engine connectors for Prometheus."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import requests

from generators import APIError
from hf_registry import get_space_host


CHATTERBOX_MULTI_SPACE = get_space_host("chatterbox_multi")
QWEN3_TTS_SPACE = get_space_host("qwen3_tts")
ACEMUSIC_FLASH_SPACE = get_space_host("acemusic_flash")

CHATTERBOX_MULTI_LANGS: list[dict[str, str]] = [
    {"id": "tr", "label": "Türkçe (tr)"},
    {"id": "en", "label": "English (en)"},
    {"id": "de", "label": "Deutsch (de)"},
    {"id": "fr", "label": "Français (fr)"},
    {"id": "es", "label": "Español (es)"},
    {"id": "it", "label": "Italiano (it)"},
    {"id": "ar", "label": "العربية (ar)"},
    {"id": "ru", "label": "Русский (ru)"},
    {"id": "ja", "label": "日本語 (ja)"},
    {"id": "ko", "label": "한국어 (ko)"},
    {"id": "zh", "label": "中文 (zh)"},
    {"id": "pt", "label": "Português (pt)"},
    {"id": "nl", "label": "Nederlands (nl)"},
    {"id": "pl", "label": "Polski (pl)"},
    {"id": "el", "label": "Ελληνικά (el)"},
    {"id": "hi", "label": "हिन्दी (hi)"},
    {"id": "sv", "label": "Svenska (sv)"},
    {"id": "no", "label": "Norsk (no)"},
    {"id": "da", "label": "Dansk (da)"},
    {"id": "fi", "label": "Suomi (fi)"},
    {"id": "he", "label": "עברית (he)"},
    {"id": "ms", "label": "Melayu (ms)"},
    {"id": "sw", "label": "Kiswahili (sw)"},
]
_CHATTERBOX_LANG_IDS = {x["id"] for x in CHATTERBOX_MULTI_LANGS}

QWEN3_TTS_VOICES: list[dict[str, str]] = [
    {"id": "Ryan", "label": "Ryan (Erkek · Doğal / Anlatıcı)"},
    {"id": "Serena", "label": "Serena (Kadın · Sıcak / Net)"},
    {"id": "Aiden", "label": "Aiden (Erkek · Genç / Dinamik)"},
    {"id": "Dylan", "label": "Dylan (Erkek · Sakin / Belgesel)"},
    {"id": "Eric", "label": "Eric (Erkek · Güçlü)"},
    {"id": "Vivian", "label": "Vivian (Kadın · Parlak)"},
    {"id": "Ono_anna", "label": "Ono Anna (Kadın · Yumuşak)"},
    {"id": "Sohee", "label": "Sohee (Kadın · Modern)"},
    {"id": "Uncle_fu", "label": "Uncle Fu (Erkek · Olgun)"},
]
_QWEN3_SPEAKERS = {x["id"] for x in QWEN3_TTS_VOICES}


def _find_audio_url(obj: Any, space_url: str, extract_url_fn: Callable[[Any, str], str]) -> str:
    """Resolve Gradio file/dict/nested API payloads into a downloadable audio URL."""
    url = extract_url_fn(obj, space_url)
    if url:
        return url
    if isinstance(obj, dict):
        for key in ("audio_url", "audio_path", "url", "path", "audio", "file", "data"):
            if key in obj and obj[key]:
                found = _find_audio_url(obj[key], space_url, extract_url_fn)
                if found:
                    return found
        for val in obj.values():
            if isinstance(val, (dict, list)):
                found = _find_audio_url(val, space_url, extract_url_fn)
                if found:
                    return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_audio_url(item, space_url, extract_url_fn)
            if found:
                return found
    elif isinstance(obj, str) and (
        obj.startswith(("http://", "https://"))
        or obj.lower().endswith((".wav", ".mp3", ".flac", ".ogg", ".m4a"))
    ):
        return obj if obj.startswith(("http://", "https://")) else f"{space_url}/gradio_api/file={obj}"
    return ""


def _download_audio_bytes(url: str, headers: dict[str, str], label: str, timeout: int = 90) -> bytes:
    dl = requests.get(url, headers=headers, timeout=timeout)
    if dl.status_code != 200 or len(dl.content) < 256:
        raise APIError(f"{label} ses dosyası indirilemedi (HTTP {dl.status_code}).", code="HF_SPACE_ERROR")
    return dl.content


def call_hf_chatterbox_multilingual(
    text: str,
    lang_id: str,
    headers: dict[str, str],
    gradio_call_fn: Callable[..., list[Any]],
    upload_fn: Callable[[str, Path, dict[str, str]], dict[str, Any]],
    extract_url_fn: Callable[[Any, str], str],
    *,
    ref_audio_path: Path | None = None,
    exaggeration: float = 0.5,
) -> bytes:
    """Call ResembleAI/Chatterbox-Multilingual-TTS (verified 7-param /generate_tts_audio)."""
    clean_lang = (lang_id or "tr").strip().lower()
    safe_lang = clean_lang if clean_lang in _CHATTERBOX_LANG_IDS else "tr"
    ref_payload: Any = upload_fn(CHATTERBOX_MULTI_SPACE, ref_audio_path, headers) if ref_audio_path else None
    exag = max(0.0, min(2.0, float(exaggeration if exaggeration is not None else 0.5)))

    data = [
        (text or "")[:600],
        safe_lang,
        ref_payload,
        exag,
        0.8,
        0,
        0.5,
    ]
    parsed = gradio_call_fn(
        CHATTERBOX_MULTI_SPACE,
        "generate_tts_audio",
        data,
        headers,
        timeout=150,
    )
    url = _find_audio_url(parsed[0] if parsed else None, CHATTERBOX_MULTI_SPACE, extract_url_fn)
    if not url:
        raise APIError("Chatterbox Multilingual ses bağlantısı döndürmedi.", code="HF_SPACE_ERROR")
    return _download_audio_bytes(url, headers, "Chatterbox Multilingual")


def call_hf_qwen3_tts(
    text: str,
    speaker: str,
    headers: dict[str, str],
    gradio_call_fn: Callable[..., list[Any]],
    upload_fn: Callable[[str, Path, dict[str, str]], dict[str, Any]],
    extract_url_fn: Callable[[Any, str], str],
    *,
    style_instruction: str = "",
    ref_audio_path: Path | None = None,
) -> bytes:
    """Call Qwen/Qwen3-TTS (verified 5-param /generate_custom_voice or 6-param /generate_voice_clone)."""
    clean_text = (text or "")[:600]
    if ref_audio_path is not None:
        ref_payload = upload_fn(QWEN3_TTS_SPACE, ref_audio_path, headers)
        data = [ref_payload, "", clean_text, "Auto", True, "1.7B"]
        endpoint = "generate_voice_clone"
    else:
        safe_speaker = speaker if speaker in _QWEN3_SPEAKERS else "Ryan"
        data = [clean_text, "Auto", safe_speaker, (style_instruction or "").strip(), "1.7B"]
        endpoint = "generate_custom_voice"

    parsed = gradio_call_fn(
        QWEN3_TTS_SPACE,
        endpoint,
        data,
        headers,
        timeout=150,
    )
    url = _find_audio_url(parsed[0] if parsed else None, QWEN3_TTS_SPACE, extract_url_fn)
    if not url:
        raise APIError("Qwen3-TTS ses bağlantısı döndürmedi.", code="HF_SPACE_ERROR")
    return _download_audio_bytes(url, headers, "Qwen3-TTS")


def call_hf_acemusic_flash(
    caption: str,
    duration: float,
    headers: dict[str, str],
    gradio_call_fn: Callable[..., list[Any]],
    extract_url_fn: Callable[[Any, str], str],
    *,
    lyrics: str = "",
) -> bytes:
    """Call ACE-Music/ACE-Music-V1-Flash (verified 6-param /compose)."""
    seconds = max(10.0, min(120.0, float(duration or 30.0)))
    data = [
        (caption or "")[:500],
        (lyrics or "").strip()[:1200],
        seconds,
        -1,
        False,
        "",
    ]
    parsed = gradio_call_fn(
        ACEMUSIC_FLASH_SPACE,
        "compose",
        data,
        headers,
        timeout=180,
    )
    url = _find_audio_url(parsed, ACEMUSIC_FLASH_SPACE, extract_url_fn)
    if not url:
        raise APIError("ACE-Music V1 Flash ses bağlantısı döndürmedi.", code="HF_SPACE_ERROR")
    return _download_audio_bytes(url, headers, "ACE-Music V1 Flash", timeout=90)

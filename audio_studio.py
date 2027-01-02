"""Dedicated Audio & Music Studio engine for STUDIO-01.

Free keyless engines:
  - Microsoft Edge Neural TTS (unlimited, 10 voices TR/Multi/EN, rate + pitch)
  - Cloudflare Workers AI Deepgram Aura-1 (/tts via live proxy or direct key)
  - HuggingFace ResembleAI Chatterbox TTS (emotion + zero-shot voice cloning)
  - HuggingFace MusicGen (AI music generation)
  - HuggingFace MMAudio (AI text-to-SFX and video-to-audio foley)
  - Cloudflare Workers AI Whisper Large v3 Turbo (/transcribe + VTT subtitles)
  - Local FFmpeg procedural music beds (6), procedural SFX (8), and -14 LUFS enhance

Direct official BYOK engines (no brokers):
  - OpenAI gpt-4o-mini-tts (fallback tts-1)
  - Google Gemini gemini-3.8-flash-tts (v1beta/interactions)
  - Google Gemini lyria-4 (v1beta/interactions, 48 kHz stereo music)
"""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import shutil
import subprocess
import time
import uuid
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from audio_engine import (
    AUDIO_DIR,
    AUDIO_EXTENSIONS,
    _get_ffmpeg_exe,
    _openai_tts_fallback,
    _subprocess_flags,
    generate_ambient_wav,
    generate_voiceover_mp3,
    probe_media_info,
)
from generators import (
    APIError,
    DEFAULT_CF_PROXY_URL,
    OUTPUTS_DIR,
    USER_AGENT,
    RateLimitError,
    _classify_error_code,
    _parse_cloudflare_config,
    translate_prompt_to_english,
)
from hf_audio_providers import (
    CHATTERBOX_MULTI_LANGS,
    QWEN3_TTS_VOICES,
    call_hf_acemusic_flash,
    call_hf_chatterbox_multilingual,
    call_hf_qwen3_tts,
)
from usage_tracker import record_usage
from vault import Vault
from video_generators import (
    SOURCE_VIDEO_EXTENSIONS,
    VIDEOS_DIR,
    ensure_video_thumbnail,
)


from hf_registry import get_space_host
from process_manager import run_managed

GEMINI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
CHATTERBOX_SPACE = get_space_host("chatterbox")
MUSICGEN_SPACE = get_space_host("musicgen")
MMAUDIO_SPACE = get_space_host("mmaudio")

AURA_SPEAKERS: list[dict[str, str]] = [
    {"id": "orion", "label": "Orion (Erkek · Derin / Anlatıcı)"},
    {"id": "asteria", "label": "Asteria (Kadın · Doğal / Net)"},
    {"id": "angus", "label": "Angus (Erkek · İrlanda)"},
    {"id": "arcas", "label": "Arcas (Erkek · Genç / Dinamik)"},
    {"id": "athena", "label": "Athena (Kadın · Sakin / Profesyonel)"},
    {"id": "luna", "label": "Luna (Kadın · Sıcak)"},
    {"id": "orpheus", "label": "Orpheus (Erkek · Belgesel)"},
    {"id": "zeus", "label": "Zeus (Erkek · Güçlü / Fragman)"},
    {"id": "perseus", "label": "Perseus (Erkek · Enerjik)"},
    {"id": "helios", "label": "Helios (Erkek · Britanya)"},
    {"id": "hera", "label": "Hera (Kadın · Olgun)"},
    {"id": "stella", "label": "Stella (Kadın · Parlak)"},
]
_AURA_IDS = {s["id"] for s in AURA_SPEAKERS}

OPENAI_TTS_VOICES: list[dict[str, str]] = [
    {"id": "onyx", "label": "Onyx (Erkek · Derin / Stüdyo)"},
    {"id": "nova", "label": "Nova (Kadın · Parlak / Enerjik)"},
    {"id": "coral", "label": "Coral (Kadın · Doğal / Sıcak)"},
    {"id": "ash", "label": "Ash (Erkek · Sakin / Net)"},
    {"id": "sage", "label": "Sage (Nötr · Bilge / Belgesel)"},
    {"id": "alloy", "label": "Alloy (Nötr · Dengeli)"},
]

GEMINI_TTS_VOICES: list[dict[str, str]] = [
    {"id": "Kore", "label": "Kore (Kadın · Net / Modern)"},
    {"id": "Charon", "label": "Charon (Erkek · Derin / Bilgilendirici)"},
    {"id": "Puck", "label": "Puck (Erkek · Enerjik)"},
    {"id": "Aoede", "label": "Aoede (Kadın · Akıcı / Doğal)"},
    {"id": "Fenrir", "label": "Fenrir (Erkek · Güçlü)"},
    {"id": "Zephyr", "label": "Zephyr (Kadın · Parlak)"},
]

SFX_PRESETS: list[dict[str, str]] = [
    {"id": "whoosh", "label": "Sinematik Whoosh", "hint": "Geçiş / logo savrulması"},
    {"id": "cinematic_boom", "label": "Derin Boom Darbe", "hint": "Fragman / vurgu darbesi"},
    {"id": "riser_tension", "label": "Gerilim Yükseliş (Riser)", "hint": "Sahne öncesi yükselme"},
    {"id": "ui_click", "label": "UI Tık / Bildirim", "hint": "Temiz arayüz tıklaması"},
    {"id": "rain_loop", "label": "Yağmur Atmosferi", "hint": "Yumuşak yağmur dokusu"},
    {"id": "fire_crackle", "label": "Şömine Çıtırtısı", "hint": "Sıcak ateş ambiyansı"},
    {"id": "heartbeat", "label": "Kalp Atışı (Gerilim)", "hint": "Düşük frekans nabız"},
    {"id": "digital_glitch", "label": "Dijital Glitch", "hint": "Kısa siber bozulma"},
]

_VTT_TIME_RE = re.compile(
    r"(\d{2}:\d{2}:\d{2}[.,]\d{3}|\d{2}:\d{2}[.,]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[.,]\d{3}|\d{2}:\d{2}[.,]\d{3})"
)


def get_aura_speakers() -> list[dict[str, str]]:
    return [dict(s) for s in AURA_SPEAKERS]


def get_sfx_presets() -> list[dict[str, str]]:
    return [dict(p) for p in SFX_PRESETS]


def get_audio_engines(vault: Vault | None = None) -> dict[str, list[dict[str, Any]]]:
    v = vault or Vault()
    has_openai = bool(v.get_raw_key("openai"))
    has_gemini = bool(v.get_raw_key("gemini"))
    has_hf = bool(v.get_raw_key("huggingface"))
    return {
        "tts": [
            {
                "id": "edge_tts",
                "label": "Edge Neural TTS (Ücretsiz · Sınırsız · TR/EN)",
                "provider": None,
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "cf_aura",
                "label": "Cloudflare Deepgram Aura-1 (Ücretsiz · EN Stüdyo)",
                "provider": "cloudflare",
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "hf_chatterbox_multi",
                "label": "Chatterbox Multilingual AI (Ücretsiz · Türkçe + 22 Dil & Klon)"
                + (" · HF Token" if has_hf else ""),
                "provider": "huggingface",
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "hf_qwen3_tts",
                "label": "Qwen3-TTS AI (Ücretsiz · 9 Stüdyo Ses & Tarz / Klon)"
                + (" · HF Token" if has_hf else ""),
                "provider": "huggingface",
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "hf_chatterbox",
                "label": "Chatterbox AI (Ücretsiz · Duygu & Ses Klonlama)"
                + (" · HF Token" if has_hf else ""),
                "provider": "huggingface",
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "openai_tts",
                "label": "OpenAI — GPT-4o-Mini TTS (BYOK · Stil Kontrollü)",
                "provider": "openai",
                "requires_key": True,
                "enabled": has_openai,
                "free": False,
            },
            {
                "id": "gemini_tts",
                "label": "Google Gemini — 3.8 Flash TTS (BYOK · Doğrudan)",
                "provider": "gemini",
                "requires_key": True,
                "enabled": has_gemini,
                "free": False,
            },
        ],
        "music": [
            {
                "id": "local_music",
                "label": "Stüdyo Atmosfer Motoru (Ücretsiz · Çevrimdışı 6 Tür)",
                "provider": None,
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "hf_acemusic_flash",
                "label": "HuggingFace — ACE-Music V1 Flash (Ücretsiz · Tam Şarkı & Vokal)"
                + (" · HF Token" if has_hf else ""),
                "provider": "huggingface",
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "hf_musicgen",
                "label": "HuggingFace — MusicGen AI (Ücretsiz · Prompt→Müzik)"
                + (" · HF Token" if has_hf else ""),
                "provider": "huggingface",
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "gemini_lyria4",
                "label": "Google Lyria 4 (BYOK · 48kHz Stereo AI Müzik)",
                "provider": "gemini",
                "requires_key": True,
                "enabled": has_gemini,
                "free": False,
            },
        ],
        "sfx": [
            {
                "id": "local_sfx",
                "label": "Stüdyo SFX Motoru (Ücretsiz · Çevrimdışı 8 Efekt)",
                "provider": None,
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
            {
                "id": "hf_mmaudio",
                "label": "HuggingFace — MMAudio AI (Ücretsiz · Metin & Video Foley)"
                + (" · HF Token" if has_hf else ""),
                "provider": "huggingface",
                "requires_key": False,
                "enabled": True,
                "free": True,
            },
        ],
        "openai_voices": [dict(x) for x in OPENAI_TTS_VOICES],
        "gemini_voices": [dict(x) for x in GEMINI_TTS_VOICES],
        "aura_speakers": [dict(x) for x in AURA_SPEAKERS],
        "chatterbox_langs": [dict(x) for x in CHATTERBOX_MULTI_LANGS],
        "qwen3_voices": [dict(x) for x in QWEN3_TTS_VOICES],
    }


def _hf_headers(vault: Vault | None) -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT}
    if vault is not None:
        token = vault.get_raw_key("huggingface")
        if token:
            headers["Authorization"] = f"Bearer {token}"
            headers["X-HF-Authorization"] = f"Bearer {token}"
    return headers


def _resolve_media_path(path_str: str, allow_video: bool = True) -> Path:
    if not path_str:
        raise ValueError("Dosya yolu belirtilmedi.")
    outputs_root = OUTPUTS_DIR.resolve()
    candidate = Path(path_str).resolve()
    try:
        candidate.relative_to(outputs_root)
    except ValueError as exc:
        raise ValueError("Yalnızca outputs klasöründeki medya dosyaları kullanılabilir.") from exc
    if not candidate.is_file():
        raise ValueError("Medya dosyası bulunamadı.")
    allowed = AUDIO_EXTENSIONS | (SOURCE_VIDEO_EXTENSIONS if allow_video else set())
    if candidate.suffix.lower() not in allowed:
        raise ValueError("Desteklenmeyen dosya türü.")
    return candidate


def _generate_waveform_png(path: Path) -> str:
    try:
        ffmpeg_exe = _get_ffmpeg_exe()
        tmp_png = AUDIO_DIR / f"_wf_{uuid.uuid4().hex[:8]}.png"
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        try:
            cmd = [
                ffmpeg_exe,
                "-y",
                "-i",
                str(path),
                "-filter_complex",
                "aformat=channel_layouts=mono,showwavespic=s=960x104:colors=#EA5A1C",
                "-frames:v",
                "1",
                str(tmp_png),
            ]
            proc = run_managed(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
                creationflags=_subprocess_flags(),category="audio",)
            if proc.returncode == 0 and tmp_png.is_file() and tmp_png.stat().st_size > 100:
                b64 = base64.b64encode(tmp_png.read_bytes()).decode("ascii")
                return f"data:image/png;base64,{b64}"
        finally:
            tmp_png.unlink(missing_ok=True)
    except Exception:
        pass
    return ""


def _transcode_to_mp3(src: Path, dst: Path, bitrate: str = "192k") -> Path:
    ffmpeg_exe = _get_ffmpeg_exe()
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(src),
        "-vn",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-c:a",
        "libmp3lame",
        "-b:a",
        bitrate,
        str(dst),
    ]
    proc = run_managed(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=120,
        creationflags=_subprocess_flags(),category="audio",)
    if proc.returncode != 0 or not dst.is_file() or dst.stat().st_size < 256:
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-240:]
        raise APIError(f"MP3 dönüştürme hatası: {err_txt}", code="FFMPEG_FAILED")
    return dst


def _build_atempo_filters(factor: float) -> list[str]:
    f = max(0.5, min(2.5, float(factor or 1.0)))
    if abs(f - 1.0) < 0.01:
        return []
    stages: list[str] = []
    rem = f
    while rem > 2.0:
        stages.append("atempo=2.0")
        rem /= 2.0
    while rem < 0.5:
        stages.append("atempo=0.5")
        rem /= 0.5
    if abs(rem - 1.0) >= 0.005:
        stages.append(f"atempo={rem:.4f}")
    return stages


def _parse_pitch_hz(pitch: str) -> int:
    raw = str(pitch or "+0Hz").strip()
    m = re.match(r"^([+-]?)(\d{1,3})\s*(?:hz)?$", raw, flags=re.IGNORECASE)
    if not m:
        return 0
    sign = -1 if m.group(1) == "-" else 1
    return max(-15, min(15, sign * int(m.group(2))))


def _shape_audio_output(
    path: Path,
    *,
    speed: float = 1.0,
    volume_pct: int = 100,
    intensity: str = "normal",
    target_duration: float = 0.0,
    fit_mode: str = "auto",
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    pitch_hz: int = 0,
    bitrate: str = "192k",
) -> Path:
    """Apply speed, pitch, target duration fitting, loudness/dynamics, and fades in-place."""
    sp = max(0.5, min(2.0, float(speed or 1.0)))
    vol = max(10, min(200, int(round(float(100 if volume_pct is None else volume_pct)))))
    inten = str(intensity or "normal").strip().lower()
    if inten not in {"soft", "normal", "strong"}:
        inten = "normal"
    tdur = max(0.0, min(180.0, float(target_duration or 0.0)))
    fi = max(0.0, min(5.0, float(fade_in or 0.0)))
    fo = max(0.0, min(5.0, float(fade_out or 0.0)))
    phz = max(-15, min(15, int(pitch_hz or 0)))

    src_dur = float(probe_media_info(path).get("duration") or 0.0)
    if (
        abs(sp - 1.0) < 0.01
        and vol == 100
        and inten == "normal"
        and fi <= 0.01
        and fo <= 0.01
        and phz == 0
        and (tdur <= 0.0 or (src_dur > 0 and abs(src_dur - tdur) <= 0.25))
    ):
        return path

    filters: list[str] = ["aresample=44100", "aformat=channel_layouts=stereo"]
    input_args: list[str] = []

    if phz != 0:
        k = max(0.82, min(1.22, 1.0 + phz * 0.012))
        filters.extend([f"asetrate={int(round(44100 * k))}", "aresample=44100"])
        total_speed = sp / k
    else:
        total_speed = sp

    final_dur = (src_dur / sp) if (src_dur > 0 and sp > 0) else src_dur
    if tdur > 0.0 and fit_mode == "tts_fit" and src_dur > 0.0:
        eff_dur = src_dur / sp
        fit_ratio = max(0.65, min(1.75, eff_dur / tdur))
        total_speed *= fit_ratio
        filters.extend(_build_atempo_filters(total_speed))
        filters.append(f"apad=whole_dur={tdur:.2f}")
        filters.append(f"atrim=0:{tdur:.2f}")
        final_dur = tdur
    else:
        filters.extend(_build_atempo_filters(total_speed))
        if tdur > 0.0 and fit_mode == "loop_trim" and src_dur > 0.0:
            if final_dur < tdur - 0.25:
                input_args = ["-stream_loop", "-1"]
            filters.append(f"atrim=0:{tdur:.2f}")
            final_dur = tdur

    if inten == "soft":
        filters.append("lowpass=f=9500")
        filters.append("acompressor=threshold=-20dB:ratio=2:attack=15:release=120")
    elif inten == "strong":
        filters.append("acompressor=threshold=-16dB:ratio=3.2:attack=5:release=60:makeup=2")
        filters.append("bass=g=2.5:f=110")
        filters.append("treble=g=2.0:f=4200")

    gain = vol / 100.0
    if abs(gain - 1.0) >= 0.01:
        filters.append(f"volume={gain:.3f}")
    if gain > 1.0 or inten == "strong":
        filters.append("alimiter=limit=0.95:attack=5:release=50")

    if fi > 0.01 and (final_dur <= 0 or fi < final_dur):
        safe_fi = min(fi, max(0.05, final_dur * 0.45)) if final_dur > 0 else fi
        filters.append(f"afade=t=in:st=0:d={safe_fi:.2f}")
    if fo > 0.01 and final_dur > 0.1:
        safe_fo = min(fo, max(0.05, final_dur * 0.45))
        fo_start = max(0.0, final_dur - safe_fo)
        filters.append(f"afade=t=out:st={fo_start:.2f}:d={safe_fo:.2f}")

    ffmpeg_exe = _get_ffmpeg_exe()
    tmp_out = path.parent / f"_sh_{uuid.uuid4().hex[:6]}.mp3"
    try:
        cmd = [
            ffmpeg_exe,
            "-y",
            *input_args,
            "-i",
            str(path),
            "-vn",
            "-af",
            ",".join(filters),
            "-ar",
            "44100",
            "-ac",
            "2",
            "-c:a",
            "libmp3lame",
            "-b:a",
            bitrate,
            str(tmp_out),
        ]
        proc = run_managed(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=120,
            creationflags=_subprocess_flags(),category="audio",)
        if proc.returncode != 0 or not tmp_out.is_file() or tmp_out.stat().st_size < 256:
            err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-240:]
            raise APIError(f"Ses şekillendirme hatası: {err_txt}", code="FFMPEG_FAILED")
        tmp_out.replace(path)
    finally:
        tmp_out.unlink(missing_ok=True)
    return path


def _shape_video_audio_inplace(
    vid_path: Path,
    *,
    volume_pct: int = 100,
    intensity: str = "normal",
) -> Path:
    vol = max(10, min(200, int(round(float(100 if volume_pct is None else volume_pct)))))
    inten = str(intensity or "normal").strip().lower()
    if inten not in {"soft", "normal", "strong"}:
        inten = "normal"
    if vol == 100 and inten == "normal":
        return vid_path

    filters: list[str] = []
    if inten == "soft":
        filters.extend(["lowpass=f=9500", "acompressor=threshold=-20dB:ratio=2:attack=15:release=120"])
    elif inten == "strong":
        filters.extend([
            "acompressor=threshold=-16dB:ratio=3.2:attack=5:release=60:makeup=2",
            "bass=g=2.5:f=110",
            "treble=g=2.0:f=4200",
        ])
    gain = vol / 100.0
    if abs(gain - 1.0) >= 0.01:
        filters.append(f"volume={gain:.3f}")
    if gain > 1.0 or inten == "strong":
        filters.append("alimiter=limit=0.95:attack=5:release=50")

    ffmpeg_exe = _get_ffmpeg_exe()
    tmp_vid = vid_path.parent / f"_shv_{uuid.uuid4().hex[:6]}.mp4"
    try:
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            str(vid_path),
            "-c:v",
            "copy",
            "-af",
            ",".join(filters),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(tmp_vid),
        ]
        proc = run_managed(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=120,
            creationflags=_subprocess_flags(),category="audio",)
        if proc.returncode == 0 and tmp_vid.is_file() and tmp_vid.stat().st_size > 1024:
            tmp_vid.replace(vid_path)
    finally:
        tmp_vid.unlink(missing_ok=True)
    return vid_path


def _build_audio_result(
    out_path: Path,
    engine_id: str,
    model_label: str,
    kind: str,
    *,
    notice: str = "",
    lyrics_plan: str = "",
    duration_override: float = 0.0,
    speed: float = 1.0,
    volume_pct: int = 100,
    intensity: str = "normal",
) -> dict[str, Any]:
    info = probe_media_info(out_path)
    dur = round(float(duration_override or info.get("duration") or 0.0), 2)
    size_kb = round(out_path.stat().st_size / 1024, 1)
    wf = _generate_waveform_png(out_path)
    safe_int = str(intensity or "normal").strip().lower()
    if safe_int not in {"soft", "normal", "strong"}:
        safe_int = "normal"
    res: dict[str, Any] = {
        "ok": True,
        "media_type": "audio",
        "kind": kind,
        "engine_id": engine_id,
        "model_label": model_label,
        "filename": out_path.name,
        "abs_path": str(out_path),
        "rel_path": f"outputs/audio/{out_path.name}",
        "duration": dur,
        "size_kb": size_kb,
        "waveform_data_url": wf,
        "speed": round(max(0.5, min(2.0, float(speed or 1.0))), 2),
        "volume_pct": max(10, min(200, int(round(float(100 if volume_pct is None else volume_pct))))),
        "intensity": safe_int,
    }
    if notice:
        res["notice"] = notice
    if lyrics_plan:
        res["lyrics_plan"] = lyrics_plan
    return res


def _gradio_upload_file(space_url: str, file_path: Path, headers: dict[str, str]) -> dict[str, Any]:
    mime = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
    raw = file_path.read_bytes()
    resp = requests.post(
        f"{space_url}/gradio_api/upload",
        headers=headers,
        files={"files": (file_path.name, raw, mime)},
        timeout=60,
    )
    if resp.status_code != 200:
        raise APIError(
            f"Dosya ücretsiz ses sunucusuna yüklenemedi (HTTP {resp.status_code}).",
            code=_classify_error_code(resp.status_code, resp.text),
        )
    paths = resp.json()
    if not isinstance(paths, list) or not paths:
        raise APIError("Yüklenen dosya yolu alınamadı.", code="HF_SPACE_ERROR")
    return {
        "path": paths[0],
        "orig_name": file_path.name,
        "size": len(raw),
        "mime_type": mime,
        "meta": {"_type": "gradio.FileData"},
    }


def _extract_gradio_file_url(obj: Any, space_url: str) -> str:
    if isinstance(obj, str):
        if obj.startswith(("http://", "https://")):
            return obj
        return f"{space_url}/gradio_api/file={obj}"
    if isinstance(obj, dict):
        if obj.get("url"):
            return str(obj["url"])
        if obj.get("path"):
            p = str(obj["path"])
            return p if p.startswith(("http://", "https://")) else f"{space_url}/gradio_api/file={p}"
        for nested in obj.values():
            if isinstance(nested, dict) and (nested.get("url") or nested.get("path")):
                return _extract_gradio_file_url(nested, space_url)
    return ""


def _gradio_call_sse(
    space_url: str,
    api_name: str,
    data: list[Any],
    headers: dict[str, str],
    timeout: int = 150,
) -> list[Any]:
    clean_api = api_name.lstrip("/")
    call_resp = requests.post(
        f"{space_url}/gradio_api/call/{clean_api}",
        headers={**headers, "Content-Type": "application/json"},
        json={"data": data},
        timeout=30,
    )
    if call_resp.status_code != 200:
        raise APIError(
            f"HuggingFace ses servisi kuyruğu reddetti (HTTP {call_resp.status_code}).",
            code=_classify_error_code(call_resp.status_code, call_resp.text),
        )
    event_id = str(call_resp.json().get("event_id") or "").strip()
    if not event_id:
        raise APIError("HuggingFace ses servisi event_id döndürmedi.", code="HF_SPACE_ERROR")

    sse_resp = requests.get(
        f"{space_url}/gradio_api/call/{clean_api}/{event_id}",
        headers=headers,
        stream=True,
        timeout=timeout,
    )
    if sse_resp.status_code != 200:
        raise APIError(
            f"HuggingFace ses servisi akışı açılamadı (HTTP {sse_resp.status_code}).",
            code=_classify_error_code(sse_resp.status_code, sse_resp.text),
        )

    current_event = ""
    for raw_line in sse_resp.iter_lines(decode_unicode=True):
        if raw_line is None:
            continue
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("event:"):
            current_event = line.split(":", 1)[1].strip().lower()
        elif line.startswith("data:"):
            payload_str = line.split(":", 1)[1].strip()
            if current_event == "error":
                lower = payload_str.lower()
                req_headers = getattr(getattr(sse_resp, "request", None), "headers", None)
                has_hf_token = isinstance(req_headers, Mapping) and bool(
                    req_headers.get("Authorization") or req_headers.get("X-HF-Authorization")
                )
                if not has_hf_token and (
                    "authenticate with a hugging face token" in lower
                    or "huggingface.co/settings/tokens" in lower
                ):
                    raise RateLimitError(
                        "Hugging Face ZeroGPU tokensiz istekleri engelliyor. Ayarlar → HuggingFace alanına ücretsiz hf_ Read token ekleyerek kişisel günlük GPU kotanızı açabilirsiniz.",
                        retry_after=60,
                        code="HF_TOKEN_REQUIRED",
                    )
                if (
                    not payload_str
                    or lower == "null"
                    or any(tok in lower for tok in ("quota", "gpu", "limit", "exceeded", "busy"))
                ):
                    raise RateLimitError(
                        "Ücretsiz HuggingFace ZeroGPU ses kotası geçici olarak dolu.",
                        retry_after=60,
                        code="HF_ZEROGPU_LIMIT",
                    )
                raise APIError(f"HuggingFace ses hatası: {payload_str[:220]}", code="HF_SPACE_ERROR")
            if current_event == "complete":
                parsed = json.loads(payload_str)
                return parsed if isinstance(parsed, list) else [parsed]
    raise APIError("HuggingFace ses servisi tamamlanmadan kapandı.", code="HF_SPACE_ERROR")


def _extract_gemini_interaction_audio(payload: dict[str, Any]) -> tuple[bytes | None, str, str]:
    """Extract (audio_bytes, mime_type, text_plan) from Gemini v1beta/interactions JSON."""
    text_parts: list[str] = []
    audio_b64 = ""
    audio_mime = "audio/wav"

    def _visit_content(items: Any) -> None:
        nonlocal audio_b64, audio_mime
        if not isinstance(items, list):
            return
        for item in items:
            if not isinstance(item, dict):
                continue
            itype = str(item.get("type") or "").lower()
            if itype == "text" and item.get("text"):
                text_parts.append(str(item["text"]))
            elif itype == "audio" and item.get("data"):
                audio_b64 = str(item["data"])
                audio_mime = str(item.get("mime_type") or item.get("mimeType") or "audio/wav")

    for key in ("outputs", "output"):
        _visit_content(payload.get(key))

    steps = payload.get("steps")
    if isinstance(steps, list):
        for step in steps:
            if isinstance(step, dict) and str(step.get("type") or "").lower() == "model_output":
                _visit_content(step.get("content"))

    oa = payload.get("output_audio")
    if not audio_b64 and isinstance(oa, dict) and oa.get("data"):
        audio_b64 = str(oa["data"])
        audio_mime = str(oa.get("mime_type") or "audio/wav")

    raw = base64.b64decode(audio_b64) if audio_b64 else None
    return raw, audio_mime, "\n".join(text_parts).strip()


def _parse_vtt_to_cues(vtt_text: str) -> list[dict[str, Any]]:
    def _to_sec(stamp: str) -> float:
        norm = stamp.replace(",", ".")
        parts = norm.split(":")
        try:
            if len(parts) == 3:
                return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
            if len(parts) == 2:
                return float(parts[0]) * 60 + float(parts[1])
        except ValueError:
            return 0.0
        return 0.0

    cues: list[dict[str, Any]] = []
    lines = [ln.strip() for ln in (vtt_text or "").splitlines()]
    i = 0
    while i < len(lines):
        m = _VTT_TIME_RE.search(lines[i])
        if m:
            st = _to_sec(m.group(1))
            en = _to_sec(m.group(2))
            txt_lines: list[str] = []
            i += 1
            while i < len(lines) and lines[i]:
                txt_lines.append(lines[i])
                i += 1
            txt = " ".join(txt_lines).strip()
            if txt and en > st:
                cues.append(
                    {
                        "start_sec": round(st, 2),
                        "end_sec": round(en, 2),
                        "text": txt,
                        "position": "bottom",
                    }
                )
        i += 1
    return cues


def synthesize_speech(
    text: str,
    engine_id: str = "edge_tts",
    voice_id: str = "tr-TR-AhmetNeural",
    *,
    rate: str = "+0%",
    pitch: str = "+0Hz",
    style_instruction: str = "",
    ref_audio_path: str = "",
    exaggeration: float = 0.5,
    speed: float = 1.0,
    volume_pct: int = 100,
    intensity: str = "normal",
    target_duration: float = 0.0,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    vault: Vault | None = None,
    lyrics: str = "",
) -> dict[str, Any]:
    """Synthesize speech using free neural/Cloudflare/HF engines or direct BYOK APIs."""
    clean = (text or "").strip()
    if not clean:
        return {"ok": False, "error": "Seslendirilecek metin boş olamaz."}
    if len(clean) > 1800:
        clean = clean[:1800]

    v = vault or Vault()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    uid = uuid.uuid4().hex[:6]
    out_path = AUDIO_DIR / f"s01_tts_{engine_id}_{ts}_{uid}.mp3"

    safe_speed = max(0.5, min(2.0, float(speed or 1.0)))
    pitch_hz = _parse_pitch_hz(pitch)
    safe_vol = max(10, min(200, int(round(float(100 if volume_pct is None else volume_pct)))))
    safe_int = str(intensity or "normal").strip().lower()
    if safe_int not in {"soft", "normal", "strong"}:
        safe_int = "normal"

    def _edge_rate_and_residual() -> tuple[str, float]:
        if abs(safe_speed - 1.0) >= 0.01 and str(rate or "").strip() in ("", "+0%", "0%"):
            native_pct = max(-45, min(50, int(round((safe_speed - 1.0) * 100))))
            native_mult = 1.0 + native_pct / 100.0
            return f"{native_pct:+d}%", (safe_speed / native_mult)
        return rate, 1.0

    def _finalize_tts(final_engine: str, label: str, *, post_speed: float, post_pitch_hz: int, notice: str = "") -> dict[str, Any]:
        _shape_audio_output(
            out_path,
            speed=post_speed,
            volume_pct=safe_vol,
            intensity=safe_int,
            target_duration=target_duration,
            fit_mode="tts_fit",
            fade_in=fade_in,
            fade_out=fade_out,
            pitch_hz=post_pitch_hz,
        )
        return _build_audio_result(
            out_path,
            final_engine,
            label,
            "tts",
            notice=notice,
            duration_override=0.0,
            speed=safe_speed,
            volume_pct=safe_vol,
            intensity=safe_int,
        )

    try:
        if engine_id == "edge_tts":
            safe_voice = voice_id if voice_id and voice_id != "none" else "tr-TR-AhmetNeural"
            eff_rate, post_speed = _edge_rate_and_residual()
            generate_voiceover_mp3(clean, safe_voice, out_path, vault=v, rate=eff_rate, pitch=pitch)
            return _finalize_tts(
                "edge_tts",
                f"Edge Neural · {safe_voice}",
                post_speed=post_speed,
                post_pitch_hz=0,
            )

        if engine_id == "cf_aura":
            speaker = (voice_id or "orion").strip().lower()
            if speaker not in _AURA_IDS:
                speaker = "orion"
            raw_cred = (v.get_raw_key("cloudflare") or DEFAULT_CF_PROXY_URL).strip()
            mode, first, second = _parse_cloudflare_config(raw_cred)
            if mode == "proxy":
                resp = requests.post(
                    f"{first}/tts",
                    headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
                    json={"text": clean[:1500], "speaker": speaker},
                    timeout=60,
                )
                if resp.status_code != 200:
                    err_msg = f"Cloudflare Aura-1 hatası (HTTP {resp.status_code})."
                    err_code = f"HTTP_{resp.status_code}"
                    try:
                        j = resp.json()
                        err_msg = str(j.get("error") or err_msg)
                        err_code = str(j.get("error_code") or err_code)
                    except ValueError:
                        pass
                    return {"ok": False, "error": err_msg, "error_code": err_code}
                data = resp.json()
                b64 = str(data.get("audio_base64") or "")
                if not b64:
                    return {"ok": False, "error": "Cloudflare TTS boş ses verisi döndürdü.", "error_code": "HTTP_502"}
                out_path.write_bytes(base64.b64decode(b64))
            else:
                resp = requests.post(
                    f"https://api.cloudflare.com/client/v4/accounts/{first}/ai/run/@cf/deepgram/aura-1",
                    headers={
                        "Authorization": f"Bearer {second}",
                        "Content-Type": "application/json",
                        "User-Agent": USER_AGENT,
                    },
                    json={"text": clean[:1500], "speaker": speaker, "encoding": "mp3"},
                    timeout=60,
                )
                if resp.status_code != 200 or len(resp.content) < 256:
                    return {
                        "ok": False,
                        "error": f"Cloudflare Aura-1 doğrudan API hatası (HTTP {resp.status_code}).",
                        "error_code": _classify_error_code(resp.status_code, resp.text),
                    }
                out_path.write_bytes(resp.content)

            est_neurons = max(50, int(round(len(clean) * 1.37)))
            record_usage("cloudflare", "cf_aura", "tts", neurons=est_neurons)
            return _finalize_tts(
                "cf_aura",
                f"Cloudflare Aura-1 · {speaker}",
                post_speed=safe_speed,
                post_pitch_hz=pitch_hz,
            )

        if engine_id == "hf_chatterbox_multi":
            headers = _hf_headers(v)
            ref_p = _resolve_media_path(ref_audio_path, allow_video=False) if ref_audio_path else None
            lang_sel = (voice_id or "tr").strip().lower()
            raw_cb = call_hf_chatterbox_multilingual(
                clean,
                lang_sel,
                headers,
                _gradio_call_sse,
                _gradio_upload_file,
                _extract_gradio_file_url,
                ref_audio_path=ref_p,
                exaggeration=float(exaggeration or 0.5),
            )
            tmp_cbm = AUDIO_DIR / f"_cbm_{uid}.wav"
            try:
                tmp_cbm.write_bytes(raw_cb)
                _transcode_to_mp3(tmp_cbm, out_path)
            finally:
                tmp_cbm.unlink(missing_ok=True)
            record_usage("huggingface", "hf_chatterbox_multi", "tts")
            return _finalize_tts(
                "hf_chatterbox_multi",
                f"Chatterbox Multilingual ({lang_sel.upper()})" + (" · Klon Ses" if ref_p else ""),
                post_speed=safe_speed,
                post_pitch_hz=pitch_hz,
            )

        if engine_id == "hf_qwen3_tts":
            headers = _hf_headers(v)
            ref_p = _resolve_media_path(ref_audio_path, allow_video=False) if ref_audio_path else None
            spk = (voice_id or "Ryan").strip()
            raw_q3 = call_hf_qwen3_tts(
                clean,
                spk,
                headers,
                _gradio_call_sse,
                _gradio_upload_file,
                _extract_gradio_file_url,
                style_instruction=style_instruction,
                ref_audio_path=ref_p,
            )
            tmp_q3 = AUDIO_DIR / f"_q3_{uid}.wav"
            try:
                tmp_q3.write_bytes(raw_q3)
                _transcode_to_mp3(tmp_q3, out_path)
            finally:
                tmp_q3.unlink(missing_ok=True)
            record_usage("huggingface", "hf_qwen3_tts", "tts")
            return _finalize_tts(
                "hf_qwen3_tts",
                "Qwen3-TTS" + (" · Klon Ses" if ref_p else f" · {spk}"),
                post_speed=safe_speed,
                post_pitch_hz=pitch_hz,
            )

        if engine_id == "hf_chatterbox":
            headers = _hf_headers(v)
            ref_payload: Any = None
            if ref_audio_path:
                ref_p = _resolve_media_path(ref_audio_path, allow_video=False)
                ref_payload = _gradio_upload_file(CHATTERBOX_SPACE, ref_p, headers)
            exag = max(0.0, min(2.0, float(exaggeration or 0.5)))
            try:
                parsed = _gradio_call_sse(
                    CHATTERBOX_SPACE,
                    "generate_tts_audio",
                    [clean[:600], ref_payload, exag, 0.8, 0, 0.5, False],
                    headers,
                    timeout=120,
                )
                url = _extract_gradio_file_url(parsed[0] if parsed else None, CHATTERBOX_SPACE)
                if not url:
                    raise APIError("Chatterbox ses dosyası bağlantısı döndürmedi.", code="HF_SPACE_ERROR")
                dl = requests.get(url, headers=headers, timeout=60)
                if dl.status_code != 200 or len(dl.content) < 256:
                    raise APIError("Chatterbox ses dosyası indirilemedi.", code="HF_SPACE_ERROR")
                tmp_in = AUDIO_DIR / f"_cb_{uid}.wav"
                try:
                    tmp_in.write_bytes(dl.content)
                    _transcode_to_mp3(tmp_in, out_path)
                finally:
                    tmp_in.unlink(missing_ok=True)
                record_usage("huggingface", "hf_chatterbox", "tts")
                return _finalize_tts(
                    "hf_chatterbox",
                    "Chatterbox AI" + (" · Klon Ses" if ref_payload else ""),
                    post_speed=safe_speed,
                    post_pitch_hz=pitch_hz,
                )
            except (APIError, RateLimitError, requests.RequestException) as exc:
                if ref_audio_path:
                    return {
                        "ok": False,
                        "error": f"Chatterbox ses klonlama şu an meşgul: {exc}. Lütfen biraz sonra tekrar deneyin veya Ayarlar'dan ücretsiz HuggingFace token ekleyin.",
                        "error_code": getattr(exc, "code", "HF_ZEROGPU_LIMIT"),
                    }
                # No voice clone requested -> fall back cleanly to unlimited Edge Neural TTS
                fb_voice = voice_id if voice_id and "Neural" in voice_id else "tr-TR-AhmetNeural"
                eff_rate, post_speed = _edge_rate_and_residual()
                generate_voiceover_mp3(clean, fb_voice, out_path, vault=v, rate=eff_rate, pitch=pitch)
                return _finalize_tts(
                    "edge_tts",
                    f"Edge Neural · {fb_voice} (Yedek)",
                    post_speed=post_speed,
                    post_pitch_hz=0,
                    notice=f"Chatterbox ZeroGPU şu an yoğun olduğu için ücretsiz Edge Neural ({fb_voice}) kullanıldı.",
                )

        if engine_id == "openai_tts":
            api_key = v.get_raw_key("openai")
            if not api_key:
                return {"ok": False, "error": "OpenAI API anahtarı bulunamadı. Ayarlar'dan ekleyin.", "error_code": "KEY_MISSING"}
            _openai_tts_fallback(clean, voice_id or "onyx", out_path, api_key, instructions=style_instruction, speed=safe_speed)
            record_usage("openai", "openai_tts", "tts")
            return _finalize_tts(
                "openai_tts",
                f"OpenAI GPT-4o-Mini TTS · {voice_id or 'onyx'}",
                post_speed=1.0,
                post_pitch_hz=pitch_hz,
            )

        if engine_id == "gemini_tts":
            api_key = v.get_raw_key("gemini")
            if not api_key:
                return {"ok": False, "error": "Google Gemini API anahtarı bulunamadı. Ayarlar'dan ekleyin.", "error_code": "KEY_MISSING"}
            prompt_txt = f"{style_instruction.strip()}\n\n{clean}" if style_instruction.strip() else clean
            g_voice = voice_id if voice_id in {x["id"] for x in GEMINI_TTS_VOICES} else "Kore"
            payload: dict[str, Any] = {
                "model": "gemini-3.8-flash-tts",
                "input": prompt_txt,
                "response_modalities": ["audio"],
                "generation_config": {
                    "speech_config": {
                        "voice_config": {"prebuilt_voice_config": {"voice_name": g_voice}}
                    }
                },
            }
            resp = requests.post(
                GEMINI_INTERACTIONS_URL,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json", "User-Agent": USER_AGENT},
                json=payload,
                timeout=90,
            )
            if resp.status_code != 200:
                return {
                    "ok": False,
                    "error": f"Gemini 3.8 Flash TTS hatası (HTTP {resp.status_code}): {resp.text[:220]}",
                    "error_code": _classify_error_code(resp.status_code, resp.text),
                }
            raw_audio, audio_mime, _ = _extract_gemini_interaction_audio(resp.json())
            if not raw_audio or len(raw_audio) < 256:
                return {"ok": False, "error": "Gemini TTS ses çıktısı döndürmedi.", "error_code": "AUDIO_FAILED"}
            ext = ".wav" if "wav" in audio_mime else ".mp3"
            tmp_g = AUDIO_DIR / f"_gm_{uid}{ext}"
            try:
                tmp_g.write_bytes(raw_audio)
                _transcode_to_mp3(tmp_g, out_path)
            finally:
                tmp_g.unlink(missing_ok=True)
            record_usage("gemini", "gemini_tts", "tts")
            return _finalize_tts(
                "gemini_tts",
                f"Gemini 3.8 Flash TTS · {g_voice}",
                post_speed=safe_speed,
                post_pitch_hz=pitch_hz,
            )

        return {"ok": False, "error": f"Bilinmeyen TTS motoru: {engine_id}"}
    except (APIError, RateLimitError, ValueError, requests.RequestException) as exc:
        out_path.unlink(missing_ok=True)
        return {
            "ok": False,
            "error": str(exc),
            "error_code": getattr(exc, "code", "AUDIO_FAILED"),
        }


def generate_music(
    prompt: str = "",
    engine_id: str = "local_music",
    ambient_id: str = "cinematic_drone",
    duration: float = 15.0,
    auto_translate: bool = True,
    volume_pct: int = 100,
    intensity: str = "normal",
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    vault: Vault | None = None,
    lyrics: str = "",
) -> dict[str, Any]:
    """Generate background music / ambient bed via local synth, HF MusicGen, or Gemini Lyria 4."""
    v = vault or Vault()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    dur = max(3.0, min(180.0, float(duration or 15.0)))
    safe_vol = max(10, min(200, int(round(float(100 if volume_pct is None else volume_pct)))))
    safe_int = str(intensity or "normal").strip().lower()
    if safe_int not in {"soft", "normal", "strong"}:
        safe_int = "normal"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    uid = uuid.uuid4().hex[:6]
    out_path = AUDIO_DIR / f"s01_music_{engine_id}_{ts}_{uid}.mp3"
    clean_prompt = (prompt or "").strip()

    try:
        if engine_id == "local_music":
            safe_amb = ambient_id if ambient_id and ambient_id != "none" else "cinematic_drone"
            tmp_wav = AUDIO_DIR / f"_mus_{uid}.wav"
            try:
                generate_ambient_wav(safe_amb, float(dur), tmp_wav)
                _transcode_to_mp3(tmp_wav, out_path)
            finally:
                tmp_wav.unlink(missing_ok=True)
            _shape_audio_output(
                out_path,
                volume_pct=safe_vol,
                intensity=safe_int,
                fade_in=fade_in,
                fade_out=fade_out,
            )
            record_usage("local", "local_music", "music")
            return _build_audio_result(
                out_path,
                "local_music",
                f"Stüdyo Atmosfer · {safe_amb}",
                "music",
                volume_pct=safe_vol,
                intensity=safe_int,
            )

        if not clean_prompt:
            return {"ok": False, "error": "AI müzik üretmek için bir müzik tarifi yazın."}

        eff_prompt = clean_prompt
        if auto_translate:
            eff_prompt, _, _ = translate_prompt_to_english(clean_prompt)

        if engine_id == "hf_acemusic_flash":
            headers = _hf_headers(v)
            raw_ace = call_hf_acemusic_flash(
                eff_prompt,
                dur,
                headers,
                _gradio_call_sse,
                _extract_gradio_file_url,
                lyrics=lyrics,
            )
            tmp_ace = AUDIO_DIR / f"_ace_{uid}.wav"
            try:
                tmp_ace.write_bytes(raw_ace)
                _transcode_to_mp3(tmp_ace, out_path, bitrate="256k")
            finally:
                tmp_ace.unlink(missing_ok=True)
            _shape_audio_output(
                out_path,
                volume_pct=safe_vol,
                intensity=safe_int,
                fade_in=fade_in,
                fade_out=fade_out,
            )
            record_usage("huggingface", "hf_acemusic_flash", "music")
            return _build_audio_result(
                out_path,
                "hf_acemusic_flash",
                "HuggingFace ACE-Music V1 Flash",
                "music",
                volume_pct=safe_vol,
                intensity=safe_int,
            )

        if engine_id == "hf_musicgen":
            headers = _hf_headers(v)
            try:
                parsed = _gradio_call_sse(
                    MUSICGEN_SPACE,
                    "predict_batched",
                    [eff_prompt[:400], None],
                    headers,
                    timeout=180,
                )
                url = _extract_gradio_file_url(parsed[0] if parsed else None, MUSICGEN_SPACE)
                if not url:
                    raise APIError("MusicGen ses bağlantısı döndürmedi.", code="HF_SPACE_ERROR")
                dl = requests.get(url, headers=headers, timeout=60)
                if dl.status_code != 200 or len(dl.content) < 512:
                    raise APIError("MusicGen ses dosyası indirilemedi.", code="HF_SPACE_ERROR")
                tmp_in = AUDIO_DIR / f"_mg_{uid}.wav"
                try:
                    tmp_in.write_bytes(dl.content)
                    _transcode_to_mp3(tmp_in, out_path)
                finally:
                    tmp_in.unlink(missing_ok=True)
                _shape_audio_output(
                    out_path,
                    volume_pct=safe_vol,
                    intensity=safe_int,
                    target_duration=dur,
                    fit_mode="loop_trim",
                    fade_in=fade_in,
                    fade_out=fade_out,
                )
                record_usage("huggingface", "hf_musicgen", "music")
                return _build_audio_result(
                    out_path,
                    "hf_musicgen",
                    "HuggingFace MusicGen AI",
                    "music",
                    volume_pct=safe_vol,
                    intensity=safe_int,
                )
            except (APIError, RateLimitError, requests.RequestException) as exc:
                safe_amb = ambient_id if ambient_id and ambient_id != "none" else "cinematic_drone"
                tmp_wav = AUDIO_DIR / f"_mgfb_{uid}.wav"
                try:
                    generate_ambient_wav(safe_amb, float(dur), tmp_wav)
                    _transcode_to_mp3(tmp_wav, out_path)
                finally:
                    tmp_wav.unlink(missing_ok=True)
                _shape_audio_output(
                    out_path,
                    volume_pct=safe_vol,
                    intensity=safe_int,
                    fade_in=fade_in,
                    fade_out=fade_out,
                )
                return _build_audio_result(
                    out_path,
                    "local_music",
                    f"Stüdyo Atmosfer · {safe_amb} (Yedek)",
                    "music",
                    notice=f"MusicGen şu an yoğun ({exc}). Yerine çevrimdışı '{safe_amb}' parçası üretildi.",
                    volume_pct=safe_vol,
                    intensity=safe_int,
                )

        if engine_id == "gemini_lyria4":
            api_key = v.get_raw_key("gemini")
            if not api_key:
                return {"ok": False, "error": "Google Gemini API anahtarı bulunamadı. Ayarlar'dan ekleyin.", "error_code": "KEY_MISSING"}
            resp = requests.post(
                GEMINI_INTERACTIONS_URL,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json", "User-Agent": USER_AGENT},
                json={
                    "model": "lyria-4",
                    "input": f"Create a {max(15, int(round(dur)))}-second track: {eff_prompt}",
                },
                timeout=300,
            )
            if resp.status_code != 200:
                return {
                    "ok": False,
                    "error": f"Google Lyria 4 hatası (HTTP {resp.status_code}): {resp.text[:240]}",
                    "error_code": _classify_error_code(resp.status_code, resp.text),
                }
            raw_audio, audio_mime, lyrics_plan = _extract_gemini_interaction_audio(resp.json())
            if not raw_audio or len(raw_audio) < 512:
                return {"ok": False, "error": "Lyria 4 ses dosyası döndürmedi.", "error_code": "AUDIO_FAILED"}
            ext = ".wav" if "wav" in audio_mime else ".mp3"
            tmp_ly = AUDIO_DIR / f"_ly_{uid}{ext}"
            try:
                tmp_ly.write_bytes(raw_audio)
                _transcode_to_mp3(tmp_ly, out_path, bitrate="256k")
            finally:
                tmp_ly.unlink(missing_ok=True)
            _shape_audio_output(
                out_path,
                volume_pct=safe_vol,
                intensity=safe_int,
                target_duration=dur,
                fit_mode="loop_trim",
                fade_in=fade_in,
                fade_out=fade_out,
                bitrate="256k",
            )
            record_usage("gemini", "gemini_lyria4", "music", cost_usd=0.10)
            return _build_audio_result(
                out_path,
                "gemini_lyria4",
                "Google Lyria 4 · 48kHz Stereo",
                "music",
                lyrics_plan=lyrics_plan,
                volume_pct=safe_vol,
                intensity=safe_int,
            )

        return {"ok": False, "error": f"Bilinmeyen müzik motoru: {engine_id}"}
    except (APIError, RateLimitError, ValueError, requests.RequestException) as exc:
        out_path.unlink(missing_ok=True)
        return {"ok": False, "error": str(exc), "error_code": getattr(exc, "code", "AUDIO_FAILED")}


def _render_local_sfx_wav(sfx_id: str, dur: float, out_wav: Path) -> None:
    ffmpeg_exe = _get_ffmpeg_exe()
    safe_dur = max(0.5, min(30.0, float(dur)))
    if sfx_id == "whoosh":
        d = safe_dur
        flt = (
            f"anoisesrc=d={d:.2f}:c=pink:r=44100:a=0.75,"
            f"bandpass=f=700:width_type=h:w=900,"
            f"afade=t=in:st=0:d={d*0.42:.2f}:curve=exp,"
            f"afade=t=out:st={d*0.42:.2f}:d={d*0.58:.2f}:curve=log,"
            f"aformat=channel_layouts=stereo"
        )
    elif sfx_id == "cinematic_boom":
        d = safe_dur
        k1 = max(0.35, min(1.8, 3.5 / max(d, 0.8)))
        k2 = k1 * 0.78
        fo_d = min(0.5, d * 0.25)
        flt = (
            f"aevalsrc=0.85*sin(2*PI*(110*exp(-2.6*t)+34)*t)*exp(-{k1:.2f}*t)"
            f"+0.28*sin(2*PI*(55*exp(-1.4*t)+28)*t)*exp(-{k2:.2f}*t):s=44100:d={d:.2f},"
            f"lowpass=f=240,afade=t=out:st={max(0.05, d-fo_d):.2f}:d={fo_d:.2f},"
            f"aformat=channel_layouts=stereo"
        )
    elif sfx_id == "riser_tension":
        d = safe_dur
        fo_d = min(0.18, d * 0.2)
        flt = (
            f"aevalsrc=0.35*sin(2*PI*(90+280*pow(t/{d:.2f}\\,2))*t)*pow(t/{d:.2f}\\,1.4)"
            f"+0.18*sin(2*PI*(135+420*pow(t/{d:.2f}\\,2))*t)*pow(t/{d:.2f}\\,1.7):s=44100:d={d:.2f},"
            f"afade=t=out:st={max(0.05, d-fo_d):.2f}:d={fo_d:.2f},aformat=channel_layouts=stereo"
        )
    elif sfx_id == "ui_click":
        flt = (
            "aevalsrc=0.75*sin(2*PI*(1480-900*t)*t)*exp(-52*t)"
            "+0.4*sin(2*PI*2960*t)*exp(-85*t):s=44100:d=0.45,"
            f"apad=whole_dur={safe_dur:.2f},atrim=0:{safe_dur:.2f},"
            "aformat=channel_layouts=stereo"
        )
    elif sfx_id == "rain_loop":
        fi_d = min(0.6, safe_dur * 0.25)
        fo_d = min(0.8, safe_dur * 0.30)
        flt = (
            f"anoisesrc=d={safe_dur:.2f}:c=pink:r=44100:a=0.45,"
            f"highpass=f=220,lowpass=f=2600,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d={fi_d:.2f},afade=t=out:st={max(0.05, safe_dur-fo_d):.2f}:d={fo_d:.2f}"
        )
    elif sfx_id == "fire_crackle":
        fi_d = min(0.4, safe_dur * 0.25)
        fo_d = min(0.6, safe_dur * 0.30)
        flt = (
            f"anoisesrc=d={safe_dur:.2f}:c=brown:r=44100:a=0.45,"
            f"bandpass=f=520:width_type=h:w=900,"
            f"tremolo=f=11:d=0.65,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d={fi_d:.2f},afade=t=out:st={max(0.05, safe_dur-fo_d):.2f}:d={fo_d:.2f}"
        )
    elif sfx_id == "heartbeat":
        fo_d = min(0.2, safe_dur * 0.2)
        flt = (
            f"aevalsrc=(0.75*sin(2*PI*56*t)*exp(-18*mod(t\\,1.0))"
            f"+0.55*sin(2*PI*62*t)*exp(-22*mod(t+0.72\\,1.0)))"
            f":s=44100:d={safe_dur:.2f},lowpass=f=160,"
            f"afade=t=out:st={max(0.05, safe_dur-fo_d):.2f}:d={fo_d:.2f},aformat=channel_layouts=stereo"
        )
    else:  # digital_glitch
        d = safe_dur
        fo_d = min(0.12, d * 0.25)
        flt = (
            f"aevalsrc=0.42*sin(2*PI*(240+980*floor(mod(t*19\\,5))/4)*t)"
            f"*gte(sin(2*PI*14*t)\\,-0.2):s=44100:d={d:.2f},"
            f"highpass=f=180,afade=t=out:st={max(0.05, d-fo_d):.2f}:d={fo_d:.2f},"
            f"aformat=channel_layouts=stereo"
        )

    proc = run_managed(
        [ffmpeg_exe, "-y", "-f", "lavfi", "-i", flt, "-c:a", "pcm_s16le", str(out_wav)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=45,
        creationflags=_subprocess_flags(),category="audio",)
    if proc.returncode != 0 or not out_wav.is_file():
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-220:]
        raise APIError(f"SFX sentez hatası: {err_txt}", code="FFMPEG_FAILED")


def generate_sfx(
    prompt: str = "",
    engine_id: str = "local_sfx",
    sfx_id: str = "whoosh",
    duration: float = 6.0,
    source_video_path: str = "",
    auto_translate: bool = True,
    volume_pct: int = 100,
    intensity: str = "normal",
    fade_in: float = 0.0,
    fade_out: float = 0.0,
    vault: Vault | None = None,
    lyrics: str = "",
) -> dict[str, Any]:
    """Generate SFX audio or AI video-to-audio foley MP4."""
    v = vault or Vault()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    dur = max(0.5, min(30.0, float(duration or 6.0)))
    ai_dur = max(1.0, min(15.0, dur))
    safe_vol = max(10, min(200, int(round(float(100 if volume_pct is None else volume_pct)))))
    safe_int = str(intensity or "normal").strip().lower()
    if safe_int not in {"soft", "normal", "strong"}:
        safe_int = "normal"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    uid = uuid.uuid4().hex[:6]
    clean_prompt = (prompt or "").strip()

    try:
        if engine_id == "hf_mmaudio":
            headers = _hf_headers(v)
            eff_prompt = clean_prompt or sfx_id.replace("_", " ")
            if auto_translate and clean_prompt:
                eff_prompt, _, _ = translate_prompt_to_english(clean_prompt)

            if source_video_path:
                vid_path = _resolve_media_path(source_video_path, allow_video=True)
                if vid_path.suffix.lower() not in SOURCE_VIDEO_EXTENSIONS:
                    return {"ok": False, "error": "Video Foley için MP4/WEBM/MOV video seçin."}
                vid_fd = _gradio_upload_file(MMAUDIO_SPACE, vid_path, headers)
                parsed = _gradio_call_sse(
                    MMAUDIO_SPACE,
                    "video_to_audio",
                    [vid_fd, eff_prompt[:300], "music", -1, 25, 4.5, float(ai_dur)],
                    headers,
                    timeout=180,
                )
                out_url = _extract_gradio_file_url(parsed[0] if parsed else None, MMAUDIO_SPACE)
                if not out_url:
                    raise APIError("MMAudio video foley bağlantısı döndürmedi.", code="HF_SPACE_ERROR")
                dl = requests.get(out_url, headers=headers, timeout=90)
                if dl.status_code != 200 or len(dl.content) < 1024:
                    raise APIError("MMAudio video foley indirilemedi.", code="HF_SPACE_ERROR")
                vid_out = VIDEOS_DIR / f"s01_foley_{ts}_{uid}.mp4"
                vid_out.write_bytes(dl.content)
                _shape_video_audio_inplace(vid_out, volume_pct=safe_vol, intensity=safe_int)
                thumb = ensure_video_thumbnail(vid_out)
                info = probe_media_info(vid_out)
                record_usage("huggingface", "hf_mmaudio", "foley")
                return {
                    "ok": True,
                    "media_type": "video",
                    "kind": "foley",
                    "engine_id": "hf_mmaudio",
                    "model_label": "MMAudio AI · Video Foley",
                    "filename": vid_out.name,
                    "abs_path": str(vid_out),
                    "rel_path": f"outputs/videos/{vid_out.name}",
                    "duration": round(float(info.get("duration") or dur), 2),
                    "width": info.get("width", 0),
                    "height": info.get("height", 0),
                    "size_kb": round(vid_out.stat().st_size / 1024, 1),
                    "thumb_data_url": thumb,
                    "volume_pct": safe_vol,
                    "intensity": safe_int,
                }

            # Text-to-Audio SFX
            out_path = AUDIO_DIR / f"s01_sfx_mmaudio_{ts}_{uid}.mp3"
            try:
                parsed = _gradio_call_sse(
                    MMAUDIO_SPACE,
                    "text_to_audio",
                    [eff_prompt[:300], "", -1, 25, 4.5, float(ai_dur)],
                    headers,
                    timeout=150,
                )
                out_url = _extract_gradio_file_url(parsed[0] if parsed else None, MMAUDIO_SPACE)
                if not out_url:
                    raise APIError("MMAudio SFX bağlantısı döndürmedi.", code="HF_SPACE_ERROR")
                dl = requests.get(out_url, headers=headers, timeout=60)
                if dl.status_code != 200 or len(dl.content) < 256:
                    raise APIError("MMAudio SFX indirilemedi.", code="HF_SPACE_ERROR")
                tmp_in = AUDIO_DIR / f"_mm_{uid}.flac"
                try:
                    tmp_in.write_bytes(dl.content)
                    _transcode_to_mp3(tmp_in, out_path)
                finally:
                    tmp_in.unlink(missing_ok=True)
                _shape_audio_output(
                    out_path,
                    volume_pct=safe_vol,
                    intensity=safe_int,
                    target_duration=dur,
                    fit_mode="loop_trim",
                    fade_in=fade_in,
                    fade_out=fade_out,
                )
                record_usage("huggingface", "hf_mmaudio", "sfx")
                return _build_audio_result(
                    out_path,
                    "hf_mmaudio",
                    "HuggingFace MMAudio AI SFX",
                    "sfx",
                    volume_pct=safe_vol,
                    intensity=safe_int,
                )
            except (APIError, RateLimitError, requests.RequestException) as exc:
                safe_sfx = sfx_id if sfx_id in {p["id"] for p in SFX_PRESETS} else "whoosh"
                tmp_wav = AUDIO_DIR / f"_mmfb_{uid}.wav"
                try:
                    _render_local_sfx_wav(safe_sfx, float(dur), tmp_wav)
                    _transcode_to_mp3(tmp_wav, out_path)
                finally:
                    tmp_wav.unlink(missing_ok=True)
                _shape_audio_output(
                    out_path,
                    volume_pct=safe_vol,
                    intensity=safe_int,
                    fade_in=fade_in,
                    fade_out=fade_out,
                )
                return _build_audio_result(
                    out_path,
                    "local_sfx",
                    f"Stüdyo SFX · {safe_sfx} (Yedek)",
                    "sfx",
                    notice=f"MMAudio şu an yoğun ({exc}). Çevrimdışı '{safe_sfx}' efekti üretildi.",
                    volume_pct=safe_vol,
                    intensity=safe_int,
                )

        # Offline local SFX
        safe_sfx = sfx_id if sfx_id in {p["id"] for p in SFX_PRESETS} else "whoosh"
        out_path = AUDIO_DIR / f"s01_sfx_{safe_sfx}_{ts}_{uid}.mp3"
        tmp_wav = AUDIO_DIR / f"_sfx_{uid}.wav"
        try:
            _render_local_sfx_wav(safe_sfx, float(dur), tmp_wav)
            _transcode_to_mp3(tmp_wav, out_path)
        finally:
            tmp_wav.unlink(missing_ok=True)
        _shape_audio_output(
            out_path,
            volume_pct=safe_vol,
            intensity=safe_int,
            fade_in=fade_in,
            fade_out=fade_out,
        )
        record_usage("local", "local_sfx", "sfx")
        return _build_audio_result(
            out_path,
            "local_sfx",
            f"Stüdyo SFX · {safe_sfx}",
            "sfx",
            volume_pct=safe_vol,
            intensity=safe_int,
        )
    except (APIError, RateLimitError, ValueError, requests.RequestException) as exc:
        return {"ok": False, "error": str(exc), "error_code": getattr(exc, "code", "AUDIO_FAILED")}


def enhance_audio(
    path_str: str,
    denoise: bool = True,
    normalize: bool = True,
) -> dict[str, Any]:
    """Apply offline FFmpeg studio cleanup (highpass, denoise, YouTube -14 LUFS loudnorm)."""
    try:
        src = _resolve_media_path(path_str, allow_video=True)
        ffmpeg_exe = _get_ffmpeg_exe()
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = AUDIO_DIR / f"s01_clean_{src.stem[:24]}_{ts}_{uuid.uuid4().hex[:5]}.mp3"

        base_filters = ["highpass=f=75", "lowpass=f=13500"]
        if denoise:
            chain_with_dn = [*base_filters, "afftdn=nf=-25"]
        else:
            chain_with_dn = list(base_filters)
        if normalize:
            chain_with_dn.append("loudnorm=I=-14:TP=-1.5:LRA=11")

        def _run_af(filters: list[str]) -> subprocess.CompletedProcess[bytes]:
            return run_managed(
                [
                    ffmpeg_exe,
                    "-y",
                    "-i",
                    str(src),
                    "-vn",
                    "-af",
                    ",".join(filters),
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    "-c:a",
                    "libmp3lame",
                    "-b:a",
                    "192k",
                    str(out_path),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=120,
                creationflags=_subprocess_flags(),category="audio",)

        proc = _run_af(chain_with_dn)
        used_dn = denoise
        if proc.returncode != 0 and denoise:
            # Fallback cleanly if build lacks afftdn
            fb_filters = list(base_filters)
            if normalize:
                fb_filters.append("loudnorm=I=-14:TP=-1.5:LRA=11")
            proc = _run_af(fb_filters)
            used_dn = False

        if proc.returncode != 0 or not out_path.is_file() or out_path.stat().st_size < 256:
            err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-240:]
            return {"ok": False, "error": f"Ses temizleme hatası: {err_txt}"}

        lbl = "Stüdyo Temizleme"
        parts = []
        if used_dn:
            parts.append("Gürültü Azaltma")
        if normalize:
            parts.append("-14 LUFS")
        if parts:
            lbl = f"{lbl} · {' + '.join(parts)}"
        return _build_audio_result(out_path, "local_enhance", lbl, "enhance")
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def transcribe_audio(
    path_str: str,
    language: str = "",
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Transcribe audio or video into text + WebVTT + Timeline cues via Cloudflare Whisper."""
    v = vault or Vault()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    tmp_mp3 = AUDIO_DIR / f"_wh_{uuid.uuid4().hex[:8]}.mp3"
    try:
        src = _resolve_media_path(path_str, allow_video=True)
        ffmpeg_exe = _get_ffmpeg_exe()
        # Downsample cleanly to mono 16kHz 48kbps MP3 so files stay compact (<4 MB)
        proc = run_managed(
            [
                ffmpeg_exe,
                "-y",
                "-i",
                str(src),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "48k",
                str(tmp_mp3),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=120,
            creationflags=_subprocess_flags(),category="audio",)
        if proc.returncode != 0 or not tmp_mp3.is_file() or tmp_mp3.stat().st_size < 128:
            return {"ok": False, "error": "Ses parçası çıkarılamadı (dosyada ses kanalı olmayabilir)."}

        raw_bytes = tmp_mp3.read_bytes()
        if len(raw_bytes) > 9_500_000:
            return {"ok": False, "error": "Ses dosyası çok uzun (~25 dk sınırı)."}
        b64_audio = base64.b64encode(raw_bytes).decode("ascii")
        dur = probe_media_info(src).get("duration") or 0.0

        raw_cred = (v.get_raw_key("cloudflare") or DEFAULT_CF_PROXY_URL).strip()
        mode, first, second = _parse_cloudflare_config(raw_cred)
        clean_lang = (language or "").strip().lower()

        if mode == "proxy":
            body: dict[str, Any] = {"audio_base64": b64_audio, "task": "transcribe"}
            if clean_lang:
                body["language"] = clean_lang
            resp = requests.post(
                f"{first}/transcribe",
                headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
                json=body,
                timeout=120,
            )
            if resp.status_code != 200:
                err_msg = f"Whisper hatası (HTTP {resp.status_code})."
                err_code = f"HTTP_{resp.status_code}"
                try:
                    j = resp.json()
                    err_msg = str(j.get("error") or err_msg)
                    err_code = str(j.get("error_code") or err_code)
                except ValueError:
                    pass
                return {"ok": False, "error": err_msg, "error_code": err_code}
            data = resp.json()
            text = str(data.get("text") or "").strip()
            vtt = str(data.get("vtt") or "").strip()
            segments = data.get("segments") if isinstance(data.get("segments"), list) else []
            word_count = int(data.get("word_count") or (len(text.split()) if text else 0))
        else:
            ai_in: dict[str, Any] = {"audio": b64_audio, "task": "transcribe"}
            if clean_lang:
                ai_in["language"] = clean_lang
            resp = requests.post(
                f"https://api.cloudflare.com/client/v4/accounts/{first}/ai/run/@cf/openai/whisper-large-v3-turbo",
                headers={
                    "Authorization": f"Bearer {second}",
                    "Content-Type": "application/json",
                    "User-Agent": USER_AGENT,
                },
                json=ai_in,
                timeout=120,
            )
            if resp.status_code != 200:
                return {
                    "ok": False,
                    "error": f"Whisper doğrudan API hatası (HTTP {resp.status_code}).",
                    "error_code": _classify_error_code(resp.status_code, resp.text),
                }
            result = (resp.json() or {}).get("result") or {}
            text = str(result.get("text") or "").strip()
            vtt = str(result.get("vtt") or "").strip()
            segments = result.get("segments") if isinstance(result.get("segments"), list) else []
            word_count = int(result.get("word_count") or (len(text.split()) if text else 0))

        cues: list[dict[str, Any]] = []
        for seg in segments:
            if not isinstance(seg, dict):
                continue
            stxt = str(seg.get("text") or "").strip()
            if not stxt:
                continue
            st = float(seg.get("start") or 0.0)
            en = float(seg.get("end") or (st + 2.5))
            cues.append(
                {
                    "start_sec": round(st, 2),
                    "end_sec": round(max(st + 0.5, en), 2),
                    "text": stxt,
                    "position": "bottom",
                }
            )
        if not cues and vtt:
            cues = _parse_vtt_to_cues(vtt)
        if not cues and text:
            cues = [{"start_sec": 0.0, "end_sec": round(max(2.0, dur or 4.0), 2), "text": text[:160], "position": "bottom"}]

        est_neurons = max(20, int(round((max(dur, 10.0) / 60.0) * 47)))
        record_usage("cloudflare", "cf_whisper", "transcribe", neurons=est_neurons)

        return {
            "ok": True,
            "filename": src.name,
            "text": text,
            "vtt": vtt,
            "segments": segments,
            "cues": cues,
            "word_count": word_count,
            "duration": round(float(dur), 2),
            "language": clean_lang or "auto",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc), "error_code": getattr(exc, "code", "TRANSCRIBE_FAILED")}
    finally:
        tmp_mp3.unlink(missing_ok=True)


def list_audio_library() -> list[dict[str, Any]]:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    items: list[tuple[float, Path]] = []
    for path in AUDIO_DIR.iterdir():
        if not path.is_file() or path.name.startswith("_"):
            continue
        if path.suffix.lower() not in AUDIO_EXTENSIONS:
            continue
        try:
            items.append((path.stat().st_mtime, path))
        except OSError:
            continue
    items.sort(key=lambda pair: pair[0], reverse=True)
    out: list[dict[str, Any]] = []
    for mtime, path in items[:80]:
        try:
            st = path.stat()
            info = probe_media_info(path)
            name_low = path.name.lower()
            kind = "audio"
            if "_tts_" in name_low:
                kind = "tts"
            elif "_music_" in name_low:
                kind = "music"
            elif "_sfx_" in name_low:
                kind = "sfx"
            elif "_clean_" in name_low:
                kind = "enhance"
            elif "_up_" in name_low:
                kind = "upload"
            out.append(
                {
                    "media_type": "audio",
                    "kind": kind,
                    "filename": path.name,
                    "abs_path": str(path),
                    "rel_path": f"outputs/audio/{path.name}",
                    "duration": round(float(info.get("duration") or 0.0), 2),
                    "size_kb": round(st.st_size / 1024, 1),
                    "created_at": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"),
                }
            )
        except OSError:
            continue
    return out


def delete_audio(path_str: str) -> dict[str, Any]:
    if not path_str:
        return {"ok": False, "error": "Silinecek ses yolu belirtilmedi."}
    audio_root = AUDIO_DIR.resolve()
    try:
        candidate = Path(path_str).resolve()
        candidate.relative_to(audio_root)
    except (ValueError, OSError):
        return {"ok": False, "error": "Geçersiz ses dosya yolu."}
    if not candidate.is_file() or candidate.suffix.lower() not in AUDIO_EXTENSIONS:
        return {"ok": False, "error": "Ses dosyası bulunamadı."}
    last_exc: OSError | None = None
    for attempt in range(5):
        try:
            candidate.unlink()
            return {"ok": True, "deleted": candidate.name, "abs_path": str(candidate)}
        except FileNotFoundError:
            return {"ok": True, "deleted": candidate.name, "abs_path": str(candidate)}
        except OSError as exc:
            last_exc = exc
            if not candidate.exists():
                return {"ok": True, "deleted": candidate.name, "abs_path": str(candidate)}
            if attempt < 4:
                time.sleep(0.08)
    return {"ok": False, "error": f"Silme hatası: {last_exc}"}

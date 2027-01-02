"""Audio generation (free neural TTS + procedural ambient music + mixing) for STUDIO-01."""

from __future__ import annotations

import asyncio
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import requests

from generators import APIError, OUTPUTS_DIR, USER_AGENT
from vault import Vault
from process_manager import run_managed


AUDIO_DIR = OUTPUTS_DIR / "audio"
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}

VOICE_PRESETS: list[dict[str, str]] = [
    {"id": "none", "label": "Seslendirme Yok", "lang": ""},
    {"id": "tr-TR-AhmetNeural", "label": "Türkçe — Ahmet (Erkek · Ücretsiz AI)", "lang": "tr"},
    {"id": "tr-TR-EmelNeural", "label": "Türkçe — Emel (Kadın · Ücretsiz AI)", "lang": "tr"},
    {"id": "en-US-AndrewMultilingualNeural", "label": "Çok Dilli (TR/EN) — Andrew (Sıcak · Ücretsiz AI)", "lang": "multi"},
    {"id": "en-US-AvaMultilingualNeural", "label": "Çok Dilli (TR/EN) — Ava (Doğal · Ücretsiz AI)", "lang": "multi"},
    {"id": "en-US-BrianMultilingualNeural", "label": "Çok Dilli (TR/EN) — Brian (Belgesel · Ücretsiz AI)", "lang": "multi"},
    {"id": "en-US-EmmaMultilingualNeural", "label": "Çok Dilli (TR/EN) — Emma (Akıcı · Ücretsiz AI)", "lang": "multi"},
    {"id": "en-US-AndrewNeural", "label": "English — Andrew (Male · Free AI)", "lang": "en"},
    {"id": "en-US-AriaNeural", "label": "English — Aria (Female · Free AI)", "lang": "en"},
    {"id": "en-GB-SoniaNeural", "label": "English — Sonia (UK · Free AI)", "lang": "en"},
    {"id": "en-US-ChristopherNeural", "label": "English — Christopher (Narrator · Free AI)", "lang": "en"},
]

AMBIENT_PRESETS: list[dict[str, str]] = [
    {"id": "none", "label": "Müzik / Ortam Yok"},
    {"id": "cinematic_drone", "label": "Sinematik Atmosfer (Ücretsiz)"},
    {"id": "lofi_pulse", "label": "Modern Ritim Pad (Ücretsiz)"},
    {"id": "rain_night", "label": "Gece Yağmuru Ortamı (Ücretsiz)"},
    {"id": "space_ambient", "label": "Uzay Belgesel Pad (Ücretsiz)"},
    {"id": "warm_piano_pad", "label": "Sıcak Piyano Pad (Ücretsiz)"},
    {"id": "cyber_synth", "label": "Synthwave / Siber Pad (Ücretsiz)"},
]

_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_AUDIO_STREAM_RE = re.compile(r"Stream\s+#\d+:\d+.*?\bAudio:", re.IGNORECASE)
_VIDEO_DIM_RE = re.compile(r"Stream\s+#\d+:\d+.*?\bVideo:.*?,\s*(\d{2,5})x(\d{2,5})\b", re.IGNORECASE)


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


def get_voice_presets() -> list[dict[str, str]]:
    return [dict(v) for v in VOICE_PRESETS]


def get_ambient_presets() -> list[dict[str, str]]:
    return [dict(a) for a in AMBIENT_PRESETS]


def load_reference_audio(path_str: str) -> Path:
    """Safely verify an uploaded audio track inside ./outputs/."""
    outputs_root = OUTPUTS_DIR.resolve()
    candidate = Path(path_str).resolve()
    try:
        candidate.relative_to(outputs_root)
    except ValueError as exc:
        raise ValueError("Müzik dosyası yalnızca outputs klasöründen seçilebilir.") from exc
    if not candidate.is_file() or candidate.suffix.lower() not in AUDIO_EXTENSIONS:
        raise ValueError("Geçerli bir ses dosyası (MP3/WAV/M4A/OGG) bulunamadı.")
    return candidate


def probe_media_info(path: Path) -> dict[str, Any]:
    """Return duration, audio stream presence, and video dimensions from ffmpeg stderr."""
    info: dict[str, Any] = {"duration": 0.0, "has_audio": False, "width": 0, "height": 0}
    try:
        ffmpeg_exe = _get_ffmpeg_exe()
        proc = run_managed(
            [ffmpeg_exe, "-i", str(path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=20,
            creationflags=_subprocess_flags(),category="audio",)
        stderr_txt = proc.stderr.decode("utf-8", errors="ignore")
        match = _DURATION_RE.search(stderr_txt)
        if match:
            hours = float(match.group(1))
            minutes = float(match.group(2))
            seconds = float(match.group(3))
            info["duration"] = max(0.0, hours * 3600.0 + minutes * 60.0 + seconds)
        info["has_audio"] = bool(_AUDIO_STREAM_RE.search(stderr_txt))
        dim_match = _VIDEO_DIM_RE.search(stderr_txt)
        if dim_match:
            info["width"] = int(dim_match.group(1))
            info["height"] = int(dim_match.group(2))
    except Exception:
        pass
    return info


def probe_media_duration(path: Path) -> float:
    """Return media duration in seconds parsed from ffmpeg stderr (0.0 if unknown)."""
    return float(probe_media_info(path)["duration"])


def _sanitize_rate(rate: str) -> str:
    raw = str(rate or "+0%").strip()
    m = re.match(r"^([+-]?)(\d{1,3})%?$", raw)
    if not m:
        return "+0%"
    sign = -1 if m.group(1) == "-" else 1
    val = max(-50, min(50, sign * int(m.group(2))))
    return f"{val:+d}%"


def _sanitize_pitch(pitch: str) -> str:
    raw = str(pitch or "+0Hz").strip()
    m = re.match(r"^([+-]?)(\d{1,3})\s*(?:hz)?$", raw, flags=re.IGNORECASE)
    if not m:
        return "+0Hz"
    sign = -1 if m.group(1) == "-" else 1
    val = max(-25, min(25, sign * int(m.group(2))))
    return f"{val:+d}Hz"


def _run_edge_tts_sync(
    text: str,
    voice_id: str,
    out_path: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> None:
    import edge_tts

    safe_rate = _sanitize_rate(rate)
    safe_pitch = _sanitize_pitch(pitch)

    async def _synth() -> None:
        comm = edge_tts.Communicate(
            text=text,
            voice=voice_id,
            rate=safe_rate,
            pitch=safe_pitch,
        )
        await comm.save(str(out_path))

    loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_synth())
    finally:
        try:
            loop.close()
        except Exception:
            pass
        try:
            asyncio.set_event_loop(None)
        except Exception:
            pass


def _openai_tts_fallback(
    text: str,
    voice_id: str,
    out_path: Path,
    api_key: str,
    instructions: str = "",
    speed: float = 1.0,
) -> None:
    if voice_id in {"onyx", "nova", "coral", "ash", "sage", "alloy", "echo", "fable", "shimmer"}:
        openai_voice = voice_id
    else:
        openai_voice = "onyx" if any(k in voice_id for k in ("Ahmet", "Andrew", "Brian", "Christopher")) else "nova"

    safe_speed = max(0.5, min(2.0, float(speed or 1.0)))
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    payload_primary: dict[str, Any] = {
        "model": "gpt-4o-mini-tts",
        "input": text,
        "voice": openai_voice,
        "response_format": "mp3",
    }
    if abs(safe_speed - 1.0) >= 0.01:
        payload_primary["speed"] = round(safe_speed, 2)
    if instructions and instructions.strip():
        payload_primary["instructions"] = instructions.strip()[:500]

    resp = requests.post(
        "https://api.openai.com/v1/audio/speech",
        headers=headers,
        json=payload_primary,
        timeout=60,
    )
    if resp.status_code in (400, 404):
        payload_fallback: dict[str, Any] = {
            "model": "tts-1",
            "input": text,
            "voice": openai_voice,
            "response_format": "mp3",
        }
        if abs(safe_speed - 1.0) >= 0.01:
            payload_fallback["speed"] = round(safe_speed, 2)
        resp = requests.post(
            "https://api.openai.com/v1/audio/speech",
            headers=headers,
            json=payload_fallback,
            timeout=60,
        )
    if resp.status_code != 200 or len(resp.content) < 256:
        raise APIError(
            f"OpenAI seslendirme hatası (HTTP {resp.status_code}).",
            code="AUDIO_FAILED",
        )
    out_path.write_bytes(resp.content)


def generate_voiceover_mp3(
    text: str,
    voice_id: str,
    out_path: Path,
    vault: Vault | None = None,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> float:
    """Synthesize speech MP3 via free edge-tts (OpenAI TTS fallback) and return duration."""
    clean = (text or "").strip()
    if not clean or voice_id == "none":
        return 0.0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Limit single narration chunk length cleanly
    clean = clean[:1800]

    edge_err: Exception | None = None
    try:
        _run_edge_tts_sync(clean, voice_id, out_path, rate=rate, pitch=pitch)
        if out_path.is_file() and out_path.stat().st_size > 256:
            return probe_media_duration(out_path)
    except Exception as exc:
        edge_err = exc

    v = vault or Vault()
    oai_key = v.get_raw_key("openai")
    if oai_key:
        try:
            _openai_tts_fallback(clean, voice_id, out_path, oai_key)
            return probe_media_duration(out_path)
        except Exception as exc:
            raise APIError(f"Seslendirme üretilemedi: {exc}", code="AUDIO_FAILED") from exc

    raise APIError(
        f"Ücretsiz seslendirme (edge-tts) başarısız oldu: {edge_err or 'Boş ses çıktısı'}",
        code="AUDIO_FAILED",
    )


def generate_ambient_wav(ambient_id: str, duration_sec: float, out_path: Path) -> Path:
    """Synthesize a clean, copyright-safe stereo ambient bed using FFmpeg lavfi."""
    ffmpeg_exe = _get_ffmpeg_exe()
    dur = max(1.0, float(duration_sec))
    fade_out_start = max(0.2, dur - 1.5)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if ambient_id == "rain_night":
        src_filter = (
            f"anoisesrc=d={dur:.2f}:c=pink:r=44100:a=0.35,"
            f"lowpass=f=1800,highpass=f=180,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.2f}:d=1.5"
        )
    elif ambient_id == "lofi_pulse":
        src_filter = (
            f"aevalsrc=0.18*sin(2*PI*110*t)*(0.65+0.35*sin(2*PI*0.8*t))"
            f"+0.12*sin(2*PI*164.8*t)*(0.65+0.35*sin(2*PI*0.4*t))"
            f"+0.09*sin(2*PI*220*t)*(0.7+0.3*sin(2*PI*1.6*t))"
            f":s=44100:d={dur:.2f},"
            f"lowpass=f=680,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.2f}:d=1.5"
        )
    elif ambient_id == "space_ambient":
        src_filter = (
            f"aevalsrc=0.20*sin(2*PI*55*t)*(0.7+0.3*sin(2*PI*0.11*t))"
            f"+0.12*sin(2*PI*82.41*t)*(0.7+0.3*sin(2*PI*0.07*t))"
            f"+0.08*sin(2*PI*130.81*t)*(0.5+0.5*sin(2*PI*0.17*t))"
            f":s=44100:d={dur:.2f},"
            f"lowpass=f=520,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_start:.2f}:d=1.5"
        )
    elif ambient_id == "warm_piano_pad":
        # Cmaj9 soft harmonic felt-piano style bed
        src_filter = (
            f"aevalsrc=0.14*sin(2*PI*130.81*t)*(0.55+0.45*exp(-mod(t\\,4.0)*0.75))"
            f"+0.11*sin(2*PI*164.81*t)*(0.5+0.5*exp(-mod(t+1.0\\,4.0)*0.9))"
            f"+0.10*sin(2*PI*196.00*t)*(0.45+0.55*exp(-mod(t+2.0\\,4.0)*0.85))"
            f"+0.07*sin(2*PI*246.94*t)*(0.4+0.6*exp(-mod(t+0.5\\,4.0)*1.1))"
            f"+0.06*sin(2*PI*293.66*t)*(0.35+0.65*exp(-mod(t+1.5\\,4.0)*1.2))"
            f":s=44100:d={dur:.2f},"
            f"lowpass=f=1100,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.2f}:d=1.5"
        )
    elif ambient_id == "cyber_synth":
        # A-minor synthwave pulse + bassline bed
        src_filter = (
            f"aevalsrc=0.16*sin(2*PI*55.0*t)*(0.6+0.4*sin(2*PI*2.0*t))"
            f"+0.09*sin(2*PI*110.0*t)*pow(0.5+0.5*sin(2*PI*4.0*t)\\,2)"
            f"+0.08*sin(2*PI*220.0*t)*(0.5+0.5*sin(2*PI*0.5*t))"
            f"+0.06*sin(2*PI*261.63*t)*(0.4+0.6*sin(2*PI*1.0*t))"
            f"+0.05*sin(2*PI*329.63*t)*(0.4+0.6*sin(2*PI*0.25*t))"
            f":s=44100:d={dur:.2f},"
            f"lowpass=f=1400,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_start:.2f}:d=1.5"
        )
    else:  # cinematic_drone
        src_filter = (
            f"aevalsrc=0.22*sin(2*PI*65.41*t)*(0.75+0.25*sin(2*PI*0.15*t))"
            f"+0.14*sin(2*PI*98.0*t)*(0.75+0.25*sin(2*PI*0.09*t))"
            f"+0.09*sin(2*PI*130.81*t)*(0.6+0.4*sin(2*PI*0.21*t))"
            f":s=44100:d={dur:.2f},"
            f"lowpass=f=600,aformat=channel_layouts=stereo,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.2f}:d=1.5"
        )

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "lavfi",
        "-i",
        src_filter,
        "-c:a",
        "pcm_s16le",
        str(out_path),
    ]
    proc = run_managed(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=60,
        creationflags=_subprocess_flags(),category="audio",)
    if proc.returncode != 0 or not out_path.is_file():
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-240:]
        raise APIError(f"Ortam sesi üretilemedi: {err_txt}", code="AUDIO_FAILED")
    return out_path


def mix_audio_into_video(
    video_path: Path,
    out_path: Path,
    voice_path: Path | None = None,
    music_path: Path | None = None,
    ambient_id: str = "none",
    target_duration: float | None = None,
    preserve_source_audio: bool = True,
) -> None:
    """Mux source audio, voiceover, and/or background music/ambient into an MP4."""
    ffmpeg_exe = _get_ffmpeg_exe()
    src_info = probe_media_info(video_path)
    base_dur = float(target_duration) if target_duration else (src_info["duration"] or 5.0)
    has_voice = voice_path is not None and voice_path.is_file()
    has_src_audio = bool(preserve_source_audio and src_info["has_audio"])

    # Avoid truncating voiceover when narration is longer than the generated clip.
    extra_dur = 0.0
    need_video_pad = False
    vid_dur = base_dur
    if has_voice and target_duration is None and voice_path is not None:
        vo_dur = probe_media_duration(voice_path)
        if vo_dur > base_dur + 0.15:
            extra_dur = (vo_dur + 0.35) - base_dur
            vid_dur = base_dur + extra_dur
            need_video_pad = True

    fade_out_start = max(0.2, vid_dur - 1.2)

    tmp_ambient: Path | None = None
    bg_path: Path | None = music_path
    if bg_path is None and ambient_id and ambient_id != "none":
        tmp_ambient = out_path.parent / f"_amb_{uuid.uuid4().hex[:8]}.wav"
        bg_path = generate_ambient_wav(ambient_id, vid_dur + 0.5, tmp_ambient)

    has_bg = bg_path is not None and bg_path.is_file()

    if not has_voice and not has_bg:
        if out_path != video_path:
            shutil.copy2(video_path, out_path)
        return

    cmd: list[str] = [ffmpeg_exe, "-y", "-i", str(video_path)]
    next_idx = 1
    vo_idx: int | None = None
    bg_idx: int | None = None
    if has_voice and voice_path is not None:
        cmd += ["-i", str(voice_path)]
        vo_idx = next_idx
        next_idx += 1
    if has_bg and bg_path is not None:
        cmd += ["-stream_loop", "-1", "-i", str(bg_path)]
        bg_idx = next_idx
        next_idx += 1

    filter_parts: list[str] = []
    if need_video_pad:
        filter_parts.append(
            f"[0:v]tpad=stop_mode=clone:stop_duration={extra_dur:.2f},format=yuv420p[vout]"
        )
        video_map = "[vout]"
    else:
        video_map = "0:v:0"

    mix_labels: list[str] = []
    if has_src_audio:
        src_vol = 0.30 if has_voice else 0.85
        filter_parts.append(
            f"[0:a]aresample=44100,aformat=channel_layouts=stereo,volume={src_vol},"
            f"apad=whole_dur={vid_dur:.2f},atrim=0:{vid_dur:.2f}[srca]"
        )
        mix_labels.append("[srca]")
    if vo_idx is not None:
        filter_parts.append(
            f"[{vo_idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
            f"apad=whole_dur={vid_dur:.2f},atrim=0:{vid_dur:.2f}[vo]"
        )
        mix_labels.append("[vo]")
    if bg_idx is not None:
        bg_vol = 0.18 if (has_voice or has_src_audio) else 0.45
        fade_in_clause = "" if has_voice else "afade=t=in:st=0:d=0.6,"
        filter_parts.append(
            f"[{bg_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume={bg_vol},"
            f"atrim=0:{vid_dur:.2f},{fade_in_clause}afade=t=out:st={fade_out_start:.2f}:d=1.2[bg]"
        )
        mix_labels.append("[bg]")

    if len(mix_labels) == 1:
        sole = mix_labels[0]
        filter_parts[-1] = filter_parts[-1][: -len(sole)] + "[aout]"
    else:
        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
            f"atrim=0:{vid_dur:.2f}[aout]"
        )

    try:
        cmd += [
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            video_map,
            "-map",
            "[aout]",
        ]
        if need_video_pad:
            cmd += [
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
            ]
        else:
            cmd += ["-c:v", "copy"]
        cmd += [
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            str(out_path),
        ]
        proc = run_managed(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=180,
            creationflags=_subprocess_flags(),category="audio",)
        if proc.returncode != 0 or not out_path.is_file() or out_path.stat().st_size < 1024:
            err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-280:]
            raise APIError(f"Ses birleştirme hatası: {err_txt}", code="AUDIO_FAILED")
    finally:
        if tmp_ambient is not None:
            tmp_ambient.unlink(missing_ok=True)

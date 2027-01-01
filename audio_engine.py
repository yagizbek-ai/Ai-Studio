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


AUDIO_DIR = OUTPUTS_DIR / "audio"
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".aac"}

VOICE_PRESETS: list[dict[str, str]] = [
    {"id": "none", "label": "Seslendirme Yok", "lang": ""},
    {"id": "tr-TR-AhmetNeural", "label": "Türkçe — Ahmet (Erkek · Ücretsiz AI)", "lang": "tr"},
    {"id": "tr-TR-EmelNeural", "label": "Türkçe — Emel (Kadın · Ücretsiz AI)", "lang": "tr"},
    {"id": "en-US-AndrewNeural", "label": "English — Andrew (Male · Free AI)", "lang": "en"},
    {"id": "en-US-AriaNeural", "label": "English — Aria (Female · Free AI)", "lang": "en"},
    {"id": "en-GB-SoniaNeural", "label": "English — Sonia (UK · Free AI)", "lang": "en"},
]

AMBIENT_PRESETS: list[dict[str, str]] = [
    {"id": "none", "label": "Müzik / Ortam Yok"},
    {"id": "cinematic_drone", "label": "Sinematik Atmosfer (Ücretsiz)"},
    {"id": "lofi_pulse", "label": "Modern Ritim Pad (Ücretsiz)"},
    {"id": "rain_night", "label": "Gece Yağmuru Ortamı (Ücretsiz)"},
    {"id": "space_ambient", "label": "Uzay Belgesel Pad (Ücretsiz)"},
]

_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")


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


def probe_media_duration(path: Path) -> float:
    """Return media duration in seconds parsed from ffmpeg stderr (0.0 if unknown)."""
    try:
        ffmpeg_exe = _get_ffmpeg_exe()
        proc = subprocess.run(
            [ffmpeg_exe, "-i", str(path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=20,
            creationflags=_subprocess_flags(),
        )
        stderr_txt = proc.stderr.decode("utf-8", errors="ignore")
        match = _DURATION_RE.search(stderr_txt)
        if match:
            hours = float(match.group(1))
            minutes = float(match.group(2))
            seconds = float(match.group(3))
            return max(0.0, hours * 3600.0 + minutes * 60.0 + seconds)
    except Exception:
        pass
    return 0.0


def _run_edge_tts_sync(text: str, voice_id: str, out_path: Path) -> None:
    import edge_tts

    async def _synth() -> None:
        comm = edge_tts.Communicate(text=text, voice=voice_id)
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


def _openai_tts_fallback(text: str, voice_id: str, out_path: Path, api_key: str) -> None:
    openai_voice = "onyx" if "Ahmet" in voice_id or "Andrew" in voice_id else "nova"
    resp = requests.post(
        "https://api.openai.com/v1/audio/speech",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        json={
            "model": "tts-1",
            "input": text,
            "voice": openai_voice,
            "response_format": "mp3",
        },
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
        _run_edge_tts_sync(clean, voice_id, out_path)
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
    proc = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=60,
        creationflags=_subprocess_flags(),
    )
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
) -> None:
    """Mux voiceover and/or background music/ambient into an MP4 (stream-copying video)."""
    ffmpeg_exe = _get_ffmpeg_exe()
    vid_dur = target_duration or probe_media_duration(video_path) or 5.0
    fade_out_start = max(0.2, vid_dur - 1.2)

    tmp_ambient: Path | None = None
    bg_path: Path | None = music_path
    if bg_path is None and ambient_id and ambient_id != "none":
        tmp_ambient = out_path.parent / f"_amb_{uuid.uuid4().hex[:8]}.wav"
        bg_path = generate_ambient_wav(ambient_id, vid_dur + 0.5, tmp_ambient)

    has_voice = voice_path is not None and voice_path.is_file()
    has_bg = bg_path is not None and bg_path.is_file()

    if not has_voice and not has_bg:
        if out_path != video_path:
            shutil.copy2(video_path, out_path)
        return

    cmd: list[str] = [ffmpeg_exe, "-y", "-i", str(video_path)]
    try:
        if has_voice and has_bg:
            cmd += [
                "-i",
                str(voice_path),
                "-stream_loop",
                "-1",
                "-i",
                str(bg_path),
                "-filter_complex",
                (
                    f"[1:a]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={vid_dur:.2f}[vo];"
                    f"[2:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.18,"
                    f"atrim=0:{vid_dur:.2f},afade=t=out:st={fade_out_start:.2f}:d=1.2[bg];"
                    f"[vo][bg]amix=inputs=2:duration=first:normalize=0,atrim=0:{vid_dur:.2f}[aout]"
                ),
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
            ]
        elif has_voice:
            cmd += [
                "-i",
                str(voice_path),
                "-filter_complex",
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={vid_dur:.2f},atrim=0:{vid_dur:.2f}[aout]",
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
            ]
        else:
            cmd += [
                "-stream_loop",
                "-1",
                "-i",
                str(bg_path),
                "-filter_complex",
                (
                    f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.45,"
                    f"atrim=0:{vid_dur:.2f},afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.2f}:d=1.2[aout]"
                ),
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
            ]

        cmd += [
            "-c:v",
            "copy",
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
        proc = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=180,
            creationflags=_subprocess_flags(),
        )
        if proc.returncode != 0 or not out_path.is_file() or out_path.stat().st_size < 1024:
            err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-280:]
            raise APIError(f"Ses birleştirme hatası: {err_txt}", code="AUDIO_FAILED")
    finally:
        if tmp_ambient is not None:
            tmp_ambient.unlink(missing_ok=True)

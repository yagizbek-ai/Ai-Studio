"""Audio & Music Studio (MOD-02B) bridge mixin."""

from __future__ import annotations

import base64
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import webview

from audio_engine import AUDIO_DIR, AUDIO_EXTENSIONS, probe_media_info
from audio_studio import (
    _generate_waveform_png as _build_audio_waveform_png,
    delete_audio as _delete_audio,
    enhance_audio as _enhance_audio,
    generate_music as _generate_music,
    generate_sfx as _generate_sfx,
    get_audio_engines as _get_audio_engines,
    get_aura_speakers as _get_aura_speakers,
    get_sfx_presets as _get_sfx_presets,
    list_audio_library as _list_audio_library,
    synthesize_speech as _synthesize_speech,
    transcribe_audio as _transcribe_audio,
)
from generators import _slugify
from vault import Vault


class AudioAPIMixin:
    """Bridge methods for MOD-02B speech, music, SFX, enhancement, and transcription."""

    _vault: Vault
    _window: Any
    _media_server: Any

    def get_audio_engines(self) -> dict[str, list[dict[str, Any]]]:
        return _get_audio_engines(self._vault)

    def get_sfx_presets(self) -> list[dict[str, str]]:
        return _get_sfx_presets()

    def get_aura_speakers(self) -> list[dict[str, str]]:
        return _get_aura_speakers()

    def import_dropped_audio(self, filename: str, b64_data: str) -> dict[str, Any]:
        """Decode and store a drag-and-dropped audio file (<=25 MB) inside ./outputs/audio/."""
        ext = Path(filename or "").suffix.lower()
        if ext not in AUDIO_EXTENSIONS:
            return {"ok": False, "error": "Lütfen geçerli bir ses dosyası (MP3, WAV, M4A, OGG, AAC, FLAC) bırakın."}
        if not b64_data:
            return {"ok": False, "error": "Ses verisi boş."}
        payload = b64_data.split(",", 1)[1] if "," in b64_data and b64_data.lstrip().startswith("data:") else b64_data
        try:
            raw = base64.b64decode(payload, validate=False)
        except Exception as exc:
            return {"ok": False, "error": f"Ses çözümlenemedi: {exc}"}
        if len(raw) < 128:
            return {"ok": False, "error": "Seçilen dosya geçerli bir ses değil."}
        if len(raw) > 25 * 1024 * 1024:
            return {"ok": False, "error": "Ses dosyası çok büyük (en fazla 25 MB)."}

        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        slug = _slugify(Path(filename or "audio").stem, max_len=24)
        out_name = f"s01_drop_{slug}_{ts}_{uuid.uuid4().hex[:5]}{ext}"
        dest = AUDIO_DIR / out_name
        dest.write_bytes(raw)
        info = probe_media_info(dest)
        return {
            "ok": True,
            "media_type": "audio",
            "kind": "upload",
            "model_label": "Yüklenen Ses",
            "filename": out_name,
            "rel_path": f"outputs/audio/{out_name}",
            "abs_path": str(dest),
            "duration": round(float(info.get("duration") or 0.0), 2),
            "size_kb": round(len(raw) / 1024, 1),
            "audio_url": self._media_server.url_for(dest),
            "waveform_data_url": _build_audio_waveform_png(dest),
        }

    def upload_audio_file(self) -> dict[str, Any]:
        """Open native file dialog to import an audio file into ./outputs/audio/."""
        if self._window is None:
            return {"ok": False, "error": "Pencere bağlantısı hazır değil."}
        try:
            selected = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=("Ses Dosyaları (*.mp3;*.wav;*.m4a;*.ogg;*.aac;*.flac)", "Tüm Dosyalar (*.*)"),
            )
            if not selected:
                return {"ok": False, "cancelled": True}
            src = Path(selected[0])
            if not src.is_file() or src.suffix.lower() not in AUDIO_EXTENSIONS:
                return {"ok": False, "error": "Geçerli bir ses dosyası (MP3/WAV/M4A/OGG/AAC/FLAC) seçin."}
            AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            slug = _slugify(src.stem, max_len=28)
            dst = AUDIO_DIR / f"s01_up_{slug}_{ts}_{uuid.uuid4().hex[:5]}{src.suffix.lower()}"
            dst.write_bytes(src.read_bytes())
            info = probe_media_info(dst)
            return {
                "ok": True,
                "media_type": "audio",
                "kind": "upload",
                "model_label": "Yüklenen Ses",
                "filename": dst.name,
                "abs_path": str(dst),
                "rel_path": f"outputs/audio/{dst.name}",
                "duration": round(float(info.get("duration") or 0.0), 2),
                "size_kb": round(dst.stat().st_size / 1024, 1),
                "audio_url": self._media_server.url_for(dst),
                "waveform_data_url": _build_audio_waveform_png(dst),
            }
        except Exception as exc:
            return {"ok": False, "error": f"Ses yükleme hatası: {exc}"}

    def synthesize_speech(
        self,
        text: str,
        engine_id: str = "edge_tts",
        voice_id: str = "tr-TR-AhmetNeural",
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
    ) -> dict[str, Any]:
        res = _synthesize_speech(
            text=text,
            engine_id=engine_id,
            voice_id=voice_id,
            rate=rate,
            pitch=pitch,
            style_instruction=style_instruction,
            ref_audio_path=ref_audio_path,
            exaggeration=exaggeration,
            speed=speed,
            volume_pct=volume_pct,
            intensity=intensity,
            target_duration=target_duration,
            fade_in=fade_in,
            fade_out=fade_out,
            vault=self._vault,
        )
        if res.get("ok") and res.get("abs_path"):
            res["audio_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    def generate_music(
        self,
        prompt: str = "",
        engine_id: str = "local_music",
        ambient_id: str = "cinematic_drone",
        duration: float = 15.0,
        auto_translate: bool = True,
        volume_pct: int = 100,
        intensity: str = "normal",
        fade_in: float = 0.0,
        fade_out: float = 0.0,
        lyrics: str = "",
    ) -> dict[str, Any]:
        res = _generate_music(
            prompt=prompt,
            engine_id=engine_id,
            ambient_id=ambient_id,
            duration=duration,
            auto_translate=auto_translate,
            volume_pct=volume_pct,
            intensity=intensity,
            fade_in=fade_in,
            fade_out=fade_out,
            vault=self._vault,
            lyrics=lyrics,
        )
        if res.get("ok") and res.get("abs_path"):
            res["audio_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    def generate_sfx(
        self,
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
    ) -> dict[str, Any]:
        res = _generate_sfx(
            prompt=prompt,
            engine_id=engine_id,
            sfx_id=sfx_id,
            duration=duration,
            source_video_path=source_video_path,
            auto_translate=auto_translate,
            volume_pct=volume_pct,
            intensity=intensity,
            fade_in=fade_in,
            fade_out=fade_out,
            vault=self._vault,
        )
        if res.get("ok") and res.get("abs_path"):
            url = self._media_server.url_for(Path(res["abs_path"]))
            if res.get("media_type") == "video":
                res["video_url"] = url
            else:
                res["audio_url"] = url
        return res

    def enhance_audio(
        self,
        path_str: str,
        denoise: bool = True,
        normalize: bool = True,
    ) -> dict[str, Any]:
        res = _enhance_audio(path_str=path_str, denoise=denoise, normalize=normalize)
        if res.get("ok") and res.get("abs_path"):
            res["audio_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    def transcribe_audio(self, path_str: str, language: str = "") -> dict[str, Any]:
        return _transcribe_audio(path_str=path_str, language=language, vault=self._vault)

    def list_audio_library(self) -> list[dict[str, Any]]:
        items = _list_audio_library()
        for item in items:
            if item.get("abs_path"):
                try:
                    item["audio_url"] = self._media_server.url_for(Path(item["abs_path"]))
                except ValueError:
                    item["audio_url"] = ""
        return items

    def delete_audio(self, path_str: str) -> dict[str, Any]:
        return _delete_audio(path_str)

"""PyWebView entry point and JS bridge for STUDIO-01."""

from __future__ import annotations

import base64
import os
import subprocess
import sys
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import webview

from audio_engine import (
    AUDIO_DIR,
    AUDIO_EXTENSIONS,
    get_ambient_presets as _get_ambient_presets,
    get_voice_presets as _get_voice_presets,
    probe_media_info,
)
from audio_studio import (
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
    _generate_waveform_png as _build_audio_waveform_png,
)
from characters import (
    delete_character as _delete_character,
    list_characters as _list_characters,
    save_character as _save_character,
)
from generators import (
    DEFAULT_CF_PROXY_URL,
    IMAGES_DIR,
    OUTPUTS_DIR,
    _detect_image_format,
    _slugify,
    apply_image_adjustments as _apply_image_adjustments,
    enhance_prompt as _enhance_prompt,
    extract_cloudflare_account_id,
    generate_image as _generate_image,
    get_models as _get_models,
    get_platforms as _get_platforms,
    get_styles as _get_styles,
    test_provider_connection,
    verify_cloudflare_direct_credentials,
)
from media_server import LocalMediaServer
from photo_tools import (
    apply_background_color as _apply_background_color,
    extract_pose_map as _extract_pose_map,
    generate_image_batch as _generate_image_batch,
    outpaint_image as _outpaint_image,
    remove_background as _remove_background,
    upscale_image as _upscale_image,
)
from projects_store import (
    delete_project as _delete_project,
    delete_prompt_preset as _delete_prompt_preset,
    list_projects as _list_projects,
    list_prompt_presets as _list_prompt_presets,
    load_project as _load_project,
    save_project as _save_project,
    save_prompt_preset as _save_prompt_preset,
)
from timeline_fx import get_fx_presets as _get_fx_presets
from timeline_studio import (
    generate_audio_waveform as _generate_audio_waveform,
    get_timeline_transitions as _get_timeline_transitions,
    render_timeline as _render_timeline,
)
from usage_tracker import (
    get_usage_summary as _get_usage_summary,
    reset_usage as _reset_usage,
)
from vault import Vault
from video_tools import (
    lipsync_video as _lipsync_video,
    upscale_video as _upscale_video,
)
from video_generators import (
    THUMBS_DIR,
    VIDEOS_DIR,
    ensure_video_thumbnail,
    enhance_video_prompt as _enhance_video_prompt,
    generate_video as _generate_video,
    get_video_models as _get_video_models,
    get_video_motions as _get_video_motions,
)
from youtube_session import (
    get_youtube_session as _get_youtube_session,
    reassemble_youtube_session as _reassemble_youtube_session,
    rerender_youtube_scene as _rerender_youtube_scene,
)
from youtube_studio import (
    get_youtube_progress as _get_youtube_progress,
    plan_youtube_storyboard as _plan_youtube_storyboard,
    render_youtube_video as _render_youtube_video,
)


BASE_DIR = Path(__file__).resolve().parent
UI_FILE = BASE_DIR / "ui" / "index.html"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}
_SAFE_EXTERNAL_HOSTS = {
    "dash.cloudflare.com",
    "developers.cloudflare.com",
    "aistudio.google.com",
    "platform.openai.com",
    "huggingface.co",
    "github.com",
    "app.klingai.com",
    "enter.pollinations.ai",
    "pollinations.ai",
}


class StudioAPI:
    """Bridge methods exposed safely to the frontend via pywebview."""

    def __init__(self, vault: Vault | None = None) -> None:
        self._vault = vault or Vault()
        self._window: Any = None
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        self._media_server = LocalMediaServer(OUTPUTS_DIR)

    def shutdown(self) -> None:
        if hasattr(self, "_media_server") and self._media_server is not None:
            self._media_server.close()

    def attach_window(self, window: Any) -> None:
        self._window = window

    def upload_image(self) -> dict[str, Any]:
        """Open a native file dialog, import the chosen image into ./outputs/images/, and return it."""
        if self._window is None:
            return {"ok": False, "error": "Pencere bağlantısı hazır değil."}
        try:
            selected = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=("Görsel Dosyaları (*.png;*.jpg;*.jpeg;*.webp)", "Tüm Dosyalar (*.*)"),
            )
        except Exception as exc:
            return {"ok": False, "error": f"Dosya seçici açılamadı: {exc}"}

        if not selected:
            return {"ok": False, "cancelled": True}

        src = Path(selected[0])
        if not src.is_file() or src.suffix.lower() not in IMAGE_EXTENSIONS:
            return {"ok": False, "error": "Lütfen geçerli bir PNG, JPG veya WEBP dosyası seçin."}

        try:
            raw = src.read_bytes()
        except OSError as exc:
            return {"ok": False, "error": f"Dosya okunamadı: {exc}"}

        if len(raw) < 64:
            return {"ok": False, "error": "Seçilen dosya geçerli bir görsel değil."}

        ext, mime_type = _detect_image_format(raw)
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_upload_{_slugify(src.stem, max_len=24)}_{uuid.uuid4().hex[:4]}.{ext}"
        dest = IMAGES_DIR / filename
        dest.write_bytes(raw)

        width, height = 0, 0
        try:
            import io
            from PIL import Image

            with Image.open(io.BytesIO(raw)) as im:
                width, height = im.size
        except Exception:
            pass

        b64 = base64.b64encode(raw).decode("ascii")
        return {
            "ok": True,
            "filename": filename,
            "rel_path": f"outputs/images/{filename}",
            "abs_path": str(dest),
            "image_url": self._media_server.url_for(dest),
            "data_url": f"data:{mime_type};base64,{b64}",
            "width": width,
            "height": height,
            "model": "upload",
            "model_label": "Yüklenen Fotoğraf",
            "elapsed_ms": 0,
            "size_kb": round(len(raw) / 1024, 1),
            "edited": False,
            "masked": False,
            "translated": False,
        }

    def upload_video(self) -> dict[str, Any]:
        """Open a native file dialog, import the chosen video into ./outputs/videos/, and return it."""
        if self._window is None:
            return {"ok": False, "error": "Pencere bağlantısı hazır değil."}
        try:
            selected = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=("Video Dosyaları (*.mp4;*.webm;*.mov)", "Tüm Dosyalar (*.*)"),
            )
        except Exception as exc:
            return {"ok": False, "error": f"Video seçici açılamadı: {exc}"}

        if not selected:
            return {"ok": False, "cancelled": True}

        src = Path(selected[0])
        ext = src.suffix.lower()
        if not src.is_file() or ext not in {".mp4", ".webm", ".mov"}:
            return {"ok": False, "error": "Lütfen geçerli bir MP4, WEBM veya MOV dosyası seçin."}

        try:
            size_bytes = src.stat().st_size
        except OSError as exc:
            return {"ok": False, "error": f"Video bilgisi okunamadı: {exc}"}

        if size_bytes < 1024:
            return {"ok": False, "error": "Seçilen video geçerli değil veya boş."}
        if size_bytes > 150 * 1024 * 1024:
            return {"ok": False, "error": "Video dosyası çok büyük (en fazla 150 MB)."}

        VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_upload_{_slugify(src.stem, max_len=24)}_{uuid.uuid4().hex[:4]}{ext}"
        dest = VIDEOS_DIR / filename
        try:
            import shutil

            shutil.copy2(src, dest)
        except OSError as exc:
            return {"ok": False, "error": f"Video kopyalanamadı: {exc}"}

        thumb_url = ensure_video_thumbnail(dest)
        info = probe_media_info(dest)
        return {
            "ok": True,
            "media_type": "video",
            "filename": filename,
            "rel_path": f"outputs/videos/{filename}",
            "abs_path": str(dest),
            "video_url": self._media_server.url_for(dest),
            "thumb_data_url": thumb_url,
            "width": int(info["width"]),
            "height": int(info["height"]),
            "duration": round(float(info["duration"]), 1) if info["duration"] > 0 else 0,
            "has_audio": bool(info["has_audio"]),
            "model": "upload",
            "model_label": "Yüklenen Video",
            "elapsed_ms": 0,
            "size_kb": round(size_bytes / 1024, 1),
            "size_mb": round(size_bytes / (1024 * 1024), 2),
        }

    def import_dropped_image(self, filename: str, data_url: str) -> dict[str, Any]:
        """Decode and store a drag-and-dropped image inside ./outputs/images/."""
        if not data_url:
            return {"ok": False, "error": "Görsel verisi boş."}
        payload = data_url.split(",", 1)[1] if "," in data_url and data_url.lstrip().startswith("data:") else data_url
        try:
            raw = base64.b64decode(payload, validate=False)
        except Exception as exc:
            return {"ok": False, "error": f"Görsel çözümlenemedi: {exc}"}

        if len(raw) < 64:
            return {"ok": False, "error": "Seçilen dosya geçerli bir görsel değil."}
        if len(raw) > 25 * 1024 * 1024:
            return {"ok": False, "error": "Fotoğraf dosyası çok büyük (en fazla 25 MB)."}

        width, height = 0, 0
        try:
            import io
            from PIL import Image

            with Image.open(io.BytesIO(raw)) as im:
                width, height = im.size
        except Exception:
            return {"ok": False, "error": "Desteklenen bir fotoğraf (PNG, JPG, WEBP) bırakın."}

        ext, mime_type = _detect_image_format(raw)
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        stem = Path(filename or "drop").stem
        out_name = f"{timestamp}_drop_{_slugify(stem, max_len=24)}_{uuid.uuid4().hex[:4]}.{ext}"
        dest = IMAGES_DIR / out_name
        dest.write_bytes(raw)

        b64 = base64.b64encode(raw).decode("ascii")
        return {
            "ok": True,
            "filename": out_name,
            "rel_path": f"outputs/images/{out_name}",
            "abs_path": str(dest),
            "image_url": self._media_server.url_for(dest),
            "data_url": f"data:{mime_type};base64,{b64}",
            "width": width,
            "height": height,
            "model": "upload",
            "model_label": "Yüklenen Fotoğraf",
            "elapsed_ms": 0,
            "size_kb": round(len(raw) / 1024, 1),
            "edited": False,
            "masked": False,
            "translated": False,
        }

    def import_dropped_video(self, filename: str, b64_data: str) -> dict[str, Any]:
        """Decode and store a drag-and-dropped video (<=35 MB) inside ./outputs/videos/."""
        ext = Path(filename or "").suffix.lower()
        if ext not in VIDEO_EXTENSIONS:
            return {"ok": False, "error": "Lütfen geçerli bir MP4, WEBM veya MOV dosyası bırakın."}
        if not b64_data:
            return {"ok": False, "error": "Video verisi boş."}

        payload = b64_data.split(",", 1)[1] if "," in b64_data and b64_data.lstrip().startswith("data:") else b64_data
        try:
            raw = base64.b64decode(payload, validate=False)
        except Exception as exc:
            return {"ok": False, "error": f"Video çözümlenemedi: {exc}"}

        if len(raw) < 1024:
            return {"ok": False, "error": "Seçilen video geçerli değil veya boş."}
        if len(raw) > 35 * 1024 * 1024:
            return {"ok": False, "error": "Video 35 MB üstünde — lütfen ↑ Video Yükle butonunu kullanın."}

        VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        stem = Path(filename or "video").stem
        out_name = f"{timestamp}_drop_{_slugify(stem, max_len=24)}_{uuid.uuid4().hex[:4]}{ext}"
        dest = VIDEOS_DIR / out_name
        dest.write_bytes(raw)

        thumb_url = ensure_video_thumbnail(dest)
        info = probe_media_info(dest)
        size_bytes = len(raw)
        return {
            "ok": True,
            "media_type": "video",
            "filename": out_name,
            "rel_path": f"outputs/videos/{out_name}",
            "abs_path": str(dest),
            "video_url": self._media_server.url_for(dest),
            "thumb_data_url": thumb_url,
            "width": int(info["width"]),
            "height": int(info["height"]),
            "duration": round(float(info["duration"]), 1) if info["duration"] > 0 else 0,
            "has_audio": bool(info["has_audio"]),
            "model": "upload",
            "model_label": "Yüklenen Video",
            "elapsed_ms": 0,
            "size_kb": round(size_bytes / 1024, 1),
            "size_mb": round(size_bytes / (1024 * 1024), 2),
        }

    def adjust_image(
        self,
        path_str: str,
        brightness: float = 1.0,
        contrast: float = 1.0,
        saturation: float = 1.0,
        warmth: float = 0.0,
    ) -> dict[str, Any]:
        return _apply_image_adjustments(path_str, brightness, contrast, saturation, warmth)

    def _get_cloudflare_mode(self) -> str:
        raw = (self._vault.get_raw_key("cloudflare") or "").strip()
        if not raw or raw.rstrip("/").lower() == DEFAULT_CF_PROXY_URL.rstrip("/").lower():
            return "shared_pool"
        if raw.lower().startswith(("https://", "http://")):
            return "personal_proxy"
        return "personal_direct"

    def get_status(self) -> dict[str, Any]:
        masked = self._vault.list_masked_keys()
        configured_count = sum(1 for item in masked.values() if item["configured"])
        cf_mode = self._get_cloudflare_mode()
        return {
            "app_name": "Prometheus",
            "version": "0.1.0",
            "vault": self._vault.get_backend_info(),
            "configured_count": configured_count,
            "outputs_dir": str(IMAGES_DIR),
            "cloudflare_mode": cf_mode,
            "cloudflare_personal": cf_mode != "shared_pool",
        }

    def open_external_url(self, url: str) -> dict[str, Any]:
        clean_url = (url or "").strip()
        parsed = urlparse(clean_url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or host not in _SAFE_EXTERNAL_HOSTS:
            return {"ok": False, "error": "Yalnızca güvenilir resmi bağlantılar açılabilir."}
        try:
            webbrowser.open(clean_url, new=2)
            return {"ok": True, "url": clean_url}
        except Exception as exc:
            return {"ok": False, "error": f"Tarayıcı açılamadı: {exc}"}

    def connect_cloudflare_wizard(self, account_id: str, api_token: str) -> dict[str, Any]:
        """Validate, verify Workers AI permissions, and save a user's personal Cloudflare account."""
        clean_acct = extract_cloudflare_account_id(account_id or "")
        if not clean_acct:
            return {
                "ok": False,
                "error_code": "ACCOUNT_FORMAT",
                "error": "Geçerli bir 32 karakterlik Cloudflare Account ID girin (veya Cloudflare panel URL'sini yapıştırın).",
            }
        clean_tok = (api_token or "").strip()
        if (
            len(clean_tok) < 20
            or any(ch.isspace() for ch in clean_tok)
            or clean_tok.lower().startswith(("http://", "https://"))
        ):
            return {
                "ok": False,
                "error_code": "TOKEN_FORMAT",
                "error": "Geçerli bir Cloudflare API Token girin (boşluksuz, en az 20 karakter).",
            }
        try:
            check = verify_cloudflare_direct_credentials(clean_acct, clean_tok)
        except Exception as exc:
            return {
                "ok": False,
                "error_code": "NETWORK_ERROR",
                "error": f"Cloudflare'e bağlanılamadı: {exc}",
            }
        if not check.get("ok"):
            return {
                "ok": False,
                "error_code": str(check.get("error_code") or "VERIFY_FAILED"),
                "error": str(check.get("message") or "Cloudflare doğrulaması başarısız."),
                "token_ok": bool(check.get("token_ok")),
                "ai_ok": bool(check.get("ai_ok")),
            }

        save_res = self._vault.set_key("cloudflare", f"{clean_acct}:{clean_tok}")
        if not save_res.get("ok"):
            return {
                "ok": False,
                "error_code": "VAULT_ERROR",
                "error": str(save_res.get("error") or "Anahtar yerel kasaya kaydedilemedi."),
            }

        return {
            "ok": True,
            "account_id_masked": f"{clean_acct[:4]}••••{clean_acct[-4:]}",
            "message": str(check.get("message") or ""),
            "token_ok": True,
            "ai_ok": True,
            "keys": self._vault.list_masked_keys(),
            "models": _get_models(self._vault),
            "video_models": _get_video_models(self._vault),
            "audio_engines": _get_audio_engines(self._vault),
            "status": self.get_status(),
        }

    def get_models(self) -> list[dict[str, Any]]:
        return _get_models(self._vault)

    def get_video_models(self) -> list[dict[str, Any]]:
        return _get_video_models(self._vault)

    def get_video_motions(self) -> list[dict[str, str]]:
        return _get_video_motions()

    def get_voice_presets(self) -> list[dict[str, str]]:
        return _get_voice_presets()

    def get_ambient_presets(self) -> list[dict[str, str]]:
        return _get_ambient_presets()

    def upload_audio(self) -> dict[str, Any]:
        """Open native file dialog to import custom background music into ./outputs/audio/."""
        if self._window is None:
            return {"ok": False, "error": "Pencere bağlantısı hazır değil."}
        try:
            selected = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=("Ses Dosyaları (*.mp3;*.wav;*.m4a;*.ogg;*.aac)", "Tüm Dosyalar (*.*)"),
            )
        except Exception as exc:
            return {"ok": False, "error": f"Ses seçici açılamadı: {exc}"}

        if not selected:
            return {"ok": False, "cancelled": True}

        src = Path(selected[0])
        ext = src.suffix.lower()
        if not src.is_file() or ext not in AUDIO_EXTENSIONS:
            return {"ok": False, "error": "Lütfen geçerli bir MP3, WAV, M4A veya OGG dosyası seçin."}

        size_bytes = src.stat().st_size
        if size_bytes < 256 or size_bytes > 50 * 1024 * 1024:
            return {"ok": False, "error": "Ses dosyası boyutu geçersiz (en fazla 50 MB)."}

        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{_slugify(src.stem, max_len=24)}_{uuid.uuid4().hex[:4]}{ext}"
        dest = AUDIO_DIR / filename
        import shutil

        shutil.copy2(src, dest)
        return {
            "ok": True,
            "filename": filename,
            "abs_path": str(dest),
            "size_mb": round(size_bytes / (1024 * 1024), 2),
        }

    def plan_youtube_storyboard(
        self,
        topic: str,
        target_seconds: int = 60,
        lang: str = "tr",
        style_id: str = "cinematic",
    ) -> dict[str, Any]:
        return _plan_youtube_storyboard(
            topic=topic,
            target_seconds=target_seconds,
            lang=lang,
            style_id=style_id,
            vault=self._vault,
        )

    def get_youtube_progress(self) -> dict[str, Any]:
        return _get_youtube_progress()

    def list_characters(self) -> list[dict[str, Any]]:
        return _list_characters()

    def save_character(
        self,
        name: str,
        description: str = "",
        image_path: str = "",
        video_path: str = "",
        seed: int = 0,
    ) -> dict[str, Any]:
        return _save_character(
            name=name,
            description=description,
            image_path=image_path,
            video_path=video_path,
            seed=seed or None,
        )

    def delete_character(self, char_id: str) -> dict[str, Any]:
        return _delete_character(char_id)

    def _attach_scene_urls(self, scene_clips: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for sc in scene_clips or []:
            if not isinstance(sc, dict):
                continue
            item = dict(sc)
            cp = str(item.get("clip_path") or "")
            if cp and Path(cp).is_file():
                try:
                    item["video_url"] = self._media_server.url_for(Path(cp))
                except ValueError:
                    item["video_url"] = ""
            else:
                item["video_url"] = ""
            out.append(item)
        return out

    def get_youtube_session(self, session_id: str) -> dict[str, Any]:
        res = _get_youtube_session(session_id)
        if res.get("ok"):
            res["scene_clips"] = self._attach_scene_urls(res.get("scene_clips") or [])
        return res

    def rerender_youtube_scene(
        self,
        session_id: str,
        scene_index: int,
        scene_override: dict[str, Any] | None = None,
        model_id: str = "",
        new_seed: bool = True,
        auto_reassemble: bool = True,
    ) -> dict[str, Any]:
        res = _rerender_youtube_scene(
            session_id=session_id,
            scene_index=scene_index,
            scene_override=scene_override,
            model_id=model_id,
            new_seed=bool(new_seed),
            auto_reassemble=bool(auto_reassemble),
            vault=self._vault,
        )
        if res.get("scene_clip"):
            res["scene_clip"] = self._attach_scene_urls([res["scene_clip"]])[0]
        if res.get("scene_clips"):
            res["scene_clips"] = self._attach_scene_urls(res["scene_clips"])
        if isinstance(res.get("video"), dict) and res["video"].get("abs_path"):
            res["video"]["video_url"] = self._media_server.url_for(Path(res["video"]["abs_path"]))
            if res["video"].get("scene_clips"):
                res["video"]["scene_clips"] = self._attach_scene_urls(res["video"]["scene_clips"])
        return res

    def reassemble_youtube_session(
        self,
        session_id: str,
        ambient_id: str = "",
        music_path: str = "",
    ) -> dict[str, Any]:
        res = _reassemble_youtube_session(
            session_id=session_id,
            ambient_id=ambient_id,
            music_path=music_path,
            vault=self._vault,
        )
        if res.get("ok"):
            if res.get("abs_path"):
                res["video_url"] = self._media_server.url_for(Path(res["abs_path"]))
            if res.get("scene_clips"):
                res["scene_clips"] = self._attach_scene_urls(res["scene_clips"])
        return res

    def render_youtube_video(
        self,
        scenes: list[dict[str, Any]],
        title: str = "",
        model_id: str = "local_motion",
        aspect_ratio: str = "16:9",
        resolution: str = "1080p",
        style_id: str = "cinematic",
        voice_id: str = "tr-TR-AhmetNeural",
        ambient_id: str = "cinematic_drone",
        music_path: str = "",
        burn_subtitles: bool = True,
        auto_translate: bool = True,
        character_id: str = "",
        chain_prev_frame: bool = True,
        master_seed: int = 0,
    ) -> dict[str, Any]:
        res = _render_youtube_video(
            scenes=scenes,
            title=title,
            model_id=model_id,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            style_id=style_id,
            voice_id=voice_id,
            ambient_id=ambient_id,
            music_path=music_path,
            burn_subtitles=burn_subtitles,
            auto_translate=auto_translate,
            character_id=character_id,
            chain_prev_frame=chain_prev_frame,
            master_seed=master_seed or None,
            vault=self._vault,
        )
        if res.get("ok"):
            if res.get("abs_path"):
                res["video_url"] = self._media_server.url_for(Path(res["abs_path"]))
            if res.get("scene_clips"):
                res["scene_clips"] = self._attach_scene_urls(res["scene_clips"])
        return res

    def get_styles(self) -> list[dict[str, str]]:
        return _get_styles()

    def get_platforms(self) -> list[dict[str, Any]]:
        return _get_platforms()

    def enhance_prompt(self, prompt: str, style_id: str = "none") -> dict[str, Any]:
        return _enhance_prompt(prompt, style_id, self._vault)

    def enhance_video_prompt(self, prompt: str, style_id: str = "cinematic") -> dict[str, Any]:
        return _enhance_video_prompt(prompt, style_id, self._vault)

    def generate_video(
        self,
        prompt: str,
        mode: str = "t2v",
        model_id: str = "hf_ltx25_free",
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
        seed: int = 0,
    ) -> dict[str, Any]:
        res = _generate_video(
            prompt=prompt,
            mode=mode,
            model_id=model_id,
            aspect_ratio=aspect_ratio,
            duration=duration,
            resolution=resolution,
            motion_id=motion_id,
            style_id=style_id,
            auto_translate=auto_translate,
            start_frame_path=start_frame_path,
            end_frame_path=end_frame_path,
            source_video_path=source_video_path,
            generate_audio=generate_audio,
            voice_id=voice_id,
            narration_text=narration_text,
            ambient_id=ambient_id,
            music_path=music_path,
            character_id=character_id,
            seed=seed or None,
            vault=self._vault,
        )
        if res.get("ok") and res.get("abs_path"):
            res["video_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    def delete_video(self, path_str: str) -> dict[str, Any]:
        if not path_str:
            return {"ok": False, "error": "Silinecek video yolu belirtilmedi."}
        outputs_root = OUTPUTS_DIR.resolve()
        try:
            candidate = Path(path_str).resolve()
            candidate.relative_to(outputs_root)
        except (ValueError, OSError):
            return {"ok": False, "error": "Geçersiz dosya yolu."}

        if not candidate.is_file() or candidate.suffix.lower() not in VIDEO_EXTENSIONS:
            return {"ok": False, "error": "Video dosyası bulunamadı."}

        try:
            candidate.unlink()
            thumb = THUMBS_DIR / f"{candidate.stem}.jpg"
            thumb.unlink(missing_ok=True)
            return {"ok": True, "deleted": candidate.name, "abs_path": str(candidate)}
        except OSError as exc:
            return {"ok": False, "error": f"Silme hatası: {exc}"}

    def generate_image(
        self,
        prompt: str,
        aspect_ratio: str = "1:1",
        model_id: str = "pollinations",
        auto_translate: bool = True,
        resolution: str = "medium",
        reference_image_path: str = "",
        style_id: str = "none",
        mask_data_url: str = "",
        platform_id: str = "custom",
    ) -> dict[str, Any]:
        return _generate_image(
            prompt,
            aspect_ratio,
            model_id,
            self._vault,
            auto_translate=auto_translate,
            resolution=resolution,
            reference_image_path=reference_image_path,
            style_id=style_id,
            mask_data_url=mask_data_url,
            platform_id=platform_id,
        )

    def delete_image(self, path_str: str) -> dict[str, Any]:
        if not path_str:
            return {"ok": False, "error": "Silinecek dosya yolu belirtilmedi."}
        outputs_root = OUTPUTS_DIR.resolve()
        try:
            candidate = Path(path_str).resolve()
            # Security: only allow deleting image files inside ./outputs/
            candidate.relative_to(outputs_root)
        except (ValueError, OSError):
            return {"ok": False, "error": "Geçersiz dosya yolu."}

        if not candidate.is_file() or candidate.suffix.lower() not in IMAGE_EXTENSIONS:
            return {"ok": False, "error": "Görsel dosyası bulunamadı."}

        try:
            candidate.unlink()
            return {"ok": True, "deleted": candidate.name, "abs_path": str(candidate)}
        except OSError as exc:
            return {"ok": False, "error": f"Silme hatası: {exc}"}

    def list_videos(self) -> list[dict[str, Any]]:
        """Fast video-only listing (no image base64 reads) with duration/dims for Timeline Media Bin."""
        if not OUTPUTS_DIR.exists():
            return []

        items: list[tuple[float, Path]] = []
        for path in OUTPUTS_DIR.rglob("*"):
            if ".thumbs" in path.parts or ".characters" in path.parts or ".projects" in path.parts:
                continue
            if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS:
                try:
                    mtime = path.stat().st_mtime
                except OSError:
                    continue
                items.append((mtime, path))

        items.sort(key=lambda pair: pair[0], reverse=True)
        videos: list[dict[str, Any]] = []
        for mtime, path in items[:80]:
            try:
                stat = path.stat()
                rel = path.relative_to(BASE_DIR).as_posix()
                created_at = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
                info = probe_media_info(path)
                videos.append(
                    {
                        "media_type": "video",
                        "filename": path.name,
                        "rel_path": rel,
                        "abs_path": str(path),
                        "duration": round(float(info.get("duration") or 0.0), 2),
                        "width": int(info.get("width") or 0),
                        "height": int(info.get("height") or 0),
                        "has_audio": bool(info.get("has_audio")),
                        "size_kb": round(stat.st_size / 1024, 1),
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "created_at": created_at,
                        "video_url": self._media_server.url_for(path),
                        "thumb_data_url": ensure_video_thumbnail(path),
                    }
                )
            except OSError:
                continue
        return videos

    def list_images(self) -> list[dict[str, Any]]:
        """Fast image-only listing with local HTTP URLs for the Timeline Photo Bin."""
        if not OUTPUTS_DIR.exists():
            return []

        items: list[tuple[float, Path]] = []
        for path in OUTPUTS_DIR.rglob("*"):
            if ".thumbs" in path.parts or ".characters" in path.parts or ".projects" in path.parts:
                continue
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                try:
                    mtime = path.stat().st_mtime
                except OSError:
                    continue
                items.append((mtime, path))

        items.sort(key=lambda pair: pair[0], reverse=True)
        images: list[dict[str, Any]] = []
        for mtime, path in items[:80]:
            try:
                stat = path.stat()
                rel = path.relative_to(BASE_DIR).as_posix()
                w, h = 0, 0
                try:
                    with Image.open(path) as im:
                        w, h = im.size
                except Exception:
                    pass
                images.append(
                    {
                        "media_type": "image",
                        "filename": path.name,
                        "rel_path": rel,
                        "abs_path": str(path),
                        "width": int(w),
                        "height": int(h),
                        "size_kb": round(stat.st_size / 1024, 1),
                        "created_at": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"),
                        "image_url": self._media_server.url_for(path),
                    }
                )
            except OSError:
                continue
        return images

    def list_gallery(self) -> list[dict[str, Any]]:
        if not OUTPUTS_DIR.exists():
            return []

        items: list[tuple[float, Path]] = []
        allowed = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
        for path in OUTPUTS_DIR.rglob("*"):
            if ".thumbs" in path.parts or ".characters" in path.parts or ".projects" in path.parts:
                continue
            if path.is_file() and path.suffix.lower() in allowed:
                try:
                    mtime = path.stat().st_mtime
                except OSError:
                    continue
                items.append((mtime, path))

        items.sort(key=lambda pair: pair[0], reverse=True)
        gallery: list[dict[str, Any]] = []

        for mtime, path in items:
            ext = path.suffix.lower()
            try:
                stat = path.stat()
                rel = path.relative_to(BASE_DIR).as_posix()
                created_at = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
                if ext in VIDEO_EXTENSIONS:
                    gallery.append(
                        {
                            "media_type": "video",
                            "filename": path.name,
                            "rel_path": rel,
                            "abs_path": str(path),
                            "size_kb": round(stat.st_size / 1024, 1),
                            "size_mb": round(stat.st_size / (1024 * 1024), 2),
                            "created_at": created_at,
                            "video_url": self._media_server.url_for(path),
                            "thumb_data_url": ensure_video_thumbnail(path),
                        }
                    )
                else:
                    raw = path.read_bytes()
                    ext_name = ext.lstrip(".")
                    mime = "image/jpeg" if ext_name in ("jpg", "jpeg") else f"image/{ext_name}"
                    b64 = base64.b64encode(raw).decode("ascii")
                    gallery.append(
                        {
                            "media_type": "image",
                            "filename": path.name,
                            "rel_path": rel,
                            "abs_path": str(path),
                            "size_kb": round(len(raw) / 1024, 1),
                            "created_at": created_at,
                            "data_url": f"data:{mime};base64,{b64}",
                        }
                    )
            except OSError:
                continue

        return gallery

    def open_in_folder(self, path_str: str = "") -> dict[str, Any]:
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        outputs_root = OUTPUTS_DIR.resolve()
        target = IMAGES_DIR.resolve()
        select_file = False

        if path_str == "videos":
            target = VIDEOS_DIR.resolve()
            select_file = False
        elif path_str == "audio":
            target = AUDIO_DIR.resolve()
            select_file = False
        elif path_str:
            try:
                candidate = Path(path_str).resolve()
                # Security: prevent path traversal outside ./outputs/
                candidate.relative_to(outputs_root)
                if candidate.exists():
                    target = candidate
                    select_file = candidate.is_file()
            except (ValueError, OSError):
                target = IMAGES_DIR.resolve()
                select_file = False

        try:
            if sys.platform == "win32":
                if select_file:
                    subprocess.Popen(["explorer", f"/select,{target}"])
                else:
                    os.startfile(str(target))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                args = ["open", "-R", str(target)] if select_file else ["open", str(target)]
                subprocess.Popen(args)
            else:
                open_target = target.parent if select_file else target
                subprocess.Popen(["xdg-open", str(open_target)])
            return {"ok": True, "path": str(target)}
        except OSError as exc:
            return {"ok": False, "error": str(exc)}

    def get_keys(self) -> dict[str, dict[str, Any]]:
        return self._vault.list_masked_keys()

    def save_key(self, provider: str, api_key: str) -> dict[str, Any]:
        res = self._vault.set_key(provider, api_key)
        res["keys"] = self._vault.list_masked_keys()
        res["models"] = _get_models(self._vault)
        res["video_models"] = _get_video_models(self._vault)
        res["audio_engines"] = _get_audio_engines(self._vault)
        res["status"] = self.get_status()
        return res

    def delete_key(self, provider: str) -> dict[str, Any]:
        res = self._vault.delete_key(provider)
        res["keys"] = self._vault.list_masked_keys()
        res["models"] = _get_models(self._vault)
        res["video_models"] = _get_video_models(self._vault)
        res["audio_engines"] = _get_audio_engines(self._vault)
        res["status"] = self.get_status()
        return res

    def test_key(self, provider: str) -> dict[str, Any]:
        return test_provider_connection(provider, self._vault)

    # --- Pro Photo Tools ---

    def generate_image_batch(
        self,
        prompt: str,
        aspect_ratio: str = "1:1",
        model_id: str = "cloudflare_flux",
        count: int = 4,
        auto_translate: bool = True,
        resolution: str = "medium",
        style_id: str = "none",
        platform_id: str = "custom",
        pose_ref_path: str = "",
    ) -> dict[str, Any]:
        return _generate_image_batch(
            prompt=prompt,
            aspect_ratio=aspect_ratio,
            model_id=model_id,
            vault=self._vault,
            count=count,
            auto_translate=auto_translate,
            resolution=resolution,
            style_id=style_id,
            platform_id=platform_id,
            pose_ref_path=pose_ref_path,
        )

    def remove_background(self, path_str: str, prefer_ai: bool = True) -> dict[str, Any]:
        return _remove_background(path_str, vault=self._vault, prefer_ai=prefer_ai)

    def apply_background_color(self, path_str: str, bg_mode: str = "white") -> dict[str, Any]:
        return _apply_background_color(path_str, bg_mode=bg_mode)

    def upscale_image(self, path_str: str, scale: int = 2, mode: str = "studio") -> dict[str, Any]:
        return _upscale_image(path_str, scale=scale, mode=mode, vault=self._vault)

    def outpaint_image(
        self,
        path_str: str,
        direction: str = "all",
        expand_pct: int = 25,
        prompt: str = "",
        model_id: str = "cloudflare_flux",
    ) -> dict[str, Any]:
        return _outpaint_image(
            path_str,
            direction=direction,
            expand_pct=expand_pct,
            prompt=prompt,
            model_id=model_id,
            vault=self._vault,
        )

    def extract_pose_map(self, path_str: str) -> dict[str, Any]:
        return _extract_pose_map(path_str)

    # --- Multi-Track Timeline Editor ---

    def get_timeline_transitions(self) -> list[dict[str, str]]:
        return _get_timeline_transitions()

    def get_timeline_presets(self) -> dict[str, Any]:
        return {"transitions": _get_timeline_transitions(), **_get_fx_presets()}

    def generate_audio_waveform(self, path_str: str) -> dict[str, Any]:
        return _generate_audio_waveform(path_str)

    def render_timeline(
        self,
        clips: list[dict[str, Any]],
        captions: list[dict[str, Any]] | None = None,
        audio_cfg: dict[str, Any] | None = None,
        aspect_ratio: str = "16:9",
        resolution: str = "1080p",
        title: str = "",
        audio_tracks: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        res = _render_timeline(
            clips=clips,
            captions=captions,
            audio_cfg=audio_cfg,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            title=title,
            vault=self._vault,
            audio_tracks=audio_tracks,
        )
        if res.get("ok") and res.get("abs_path"):
            res["video_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    # --- Advanced Video Tools ---

    def upscale_video(self, path_str: str, target: str = "4k", fps_mode: str = "keep") -> dict[str, Any]:
        res = _upscale_video(path_str, target=target, fps_mode=fps_mode, vault=self._vault)
        if res.get("ok") and res.get("abs_path"):
            res["video_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    def lipsync_video(
        self,
        source_path: str,
        voice_id: str = "tr-TR-AhmetNeural",
        speech_text: str = "",
        audio_path: str = "",
        fallback_local: bool = True,
    ) -> dict[str, Any]:
        res = _lipsync_video(
            source_path=source_path,
            voice_id=voice_id,
            speech_text=speech_text,
            audio_path=audio_path,
            fallback_local=fallback_local,
            vault=self._vault,
        )
        if res.get("ok") and res.get("abs_path"):
            res["video_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    # --- Projects & Prompt Library ---

    def list_projects(self) -> list[dict[str, Any]]:
        return _list_projects()

    def save_project(
        self,
        name: str,
        kind: str,
        payload: dict[str, Any],
        project_id: str = "",
    ) -> dict[str, Any]:
        return _save_project(name=name, kind=kind, payload=payload, project_id=project_id)

    def load_project(self, project_id: str) -> dict[str, Any]:
        return _load_project(project_id)

    def delete_project(self, project_id: str) -> dict[str, Any]:
        return _delete_project(project_id)

    def list_prompt_presets(self, kind: str = "all") -> list[dict[str, Any]]:
        return _list_prompt_presets(kind=kind)

    def save_prompt_preset(
        self,
        title: str,
        prompt: str,
        kind: str = "photo",
        style_id: str = "none",
        meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return _save_prompt_preset(title=title, prompt=prompt, kind=kind, style_id=style_id, meta=meta)

    def delete_prompt_preset(self, preset_id: str) -> dict[str, Any]:
        return _delete_prompt_preset(preset_id)

    # --- Usage & Quota Tracker ---

    def get_usage_summary(self) -> dict[str, Any]:
        return _get_usage_summary()

    def reset_usage(self) -> dict[str, Any]:
        return _reset_usage()

    # --- Audio & Music Studio ---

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


def main() -> None:
    if not UI_FILE.exists():
        raise FileNotFoundError(f"Arayüz dosyası bulunamadı: {UI_FILE}")

    api = StudioAPI()
    window = webview.create_window(
        "Prometheus — Yerel AI Stüdyo",
        url=str(UI_FILE),
        js_api=api,
        width=1360,
        height=860,
        min_size=(1024, 680),
        background_color="#111111",
    )
    api.attach_window(window)
    try:
        webview.start(debug=False)
    finally:
        api.shutdown()


if __name__ == "__main__":
    main()

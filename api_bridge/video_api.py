"""Video generation, character vault, YouTube Studio, and video tools bridge mixin."""

from __future__ import annotations

import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import webview

from audio_engine import (
    AUDIO_DIR,
    AUDIO_EXTENSIONS,
    get_ambient_presets as _get_ambient_presets,
    get_voice_presets as _get_voice_presets,
)
from characters import (
    delete_character as _delete_character,
    list_characters as _list_characters,
    save_character as _save_character,
)
from generators import OUTPUTS_DIR, _slugify
from vault import Vault
from video_generators import (
    THUMBS_DIR,
    enhance_video_prompt as _enhance_video_prompt,
    generate_video as _generate_video,
    get_video_models as _get_video_models,
    get_video_motions as _get_video_motions,
)
from video_tools import (
    lipsync_video as _lipsync_video,
    upscale_video as _upscale_video,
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

VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}


class VideoAPIMixin:
    """Bridge methods for MOD-02 video generation, YouTube Studio, and characters."""

    _vault: Vault
    _window: Any
    _media_server: Any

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

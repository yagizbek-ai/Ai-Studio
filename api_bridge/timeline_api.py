"""Multi-track timeline editor, job cancellation, and project/prompt store bridge mixin."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from process_manager import process_manager
from projects_store import (
    delete_project as _delete_project,
    delete_prompt_preset as _delete_prompt_preset,
    list_projects as _list_projects,
    list_prompt_presets as _list_prompt_presets,
    load_project as _load_project,
    save_project as _save_project,
    save_prompt_preset as _save_prompt_preset,
)
from timeline_autocaption import auto_caption_timeline as _auto_caption_timeline
from timeline_fx import get_fx_presets as _get_fx_presets
from timeline_studio import (
    generate_audio_waveform as _generate_audio_waveform,
    get_timeline_transitions as _get_timeline_transitions,
    render_timeline as _render_timeline,
)
from vault import Vault


class TimelineAPIMixin:
    """Bridge methods for MOD-02T timeline editor, active job management, and saved projects."""

    _vault: Vault
    _media_server: Any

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
        overlays: list[dict[str, Any]] | None = None,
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
            overlays=overlays,
        )
        if res.get("ok") and res.get("abs_path"):
            res["video_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    def auto_caption_timeline(
        self,
        clips: list[dict[str, Any]],
        audio_tracks: list[dict[str, Any]] | None = None,
        source_mode: str = "auto",
        language: str = "",
        max_words: int = 6,
        template_id: str = "studio_bar",
    ) -> dict[str, Any]:
        return _auto_caption_timeline(
            clips=clips,
            audio_tracks=audio_tracks,
            source_mode=source_mode,
            language=language,
            max_words=max_words,
            template_id=template_id,
            vault=self._vault,
        )

    def cancel_active_jobs(self, category: str = "") -> dict[str, Any]:
        return process_manager.cancel_category(category) if category else process_manager.cancel_all()

    def get_active_jobs(self) -> list[dict[str, Any]]:
        return process_manager.list_active()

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

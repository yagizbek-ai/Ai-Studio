"""Photo generation and pro image tool bridge mixin."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from generators import (
    OUTPUTS_DIR,
    apply_image_adjustments as _apply_image_adjustments,
    enhance_prompt as _enhance_prompt,
    generate_image as _generate_image,
    get_models as _get_models,
    get_platforms as _get_platforms,
    get_styles as _get_styles,
)
from photo_tools import (
    apply_background_color as _apply_background_color,
    extract_pose_map as _extract_pose_map,
    generate_image_batch as _generate_image_batch,
    outpaint_image as _outpaint_image,
    remove_background as _remove_background,
    upscale_image as _upscale_image,
)
from vault import Vault

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


class PhotoAPIMixin:
    """Bridge methods for MOD-01 photo generation, editing, and pro tools."""

    _vault: Vault
    _media_server: Any

    def get_models(self) -> list[dict[str, Any]]:
        return _get_models(self._vault)

    def get_styles(self) -> list[dict[str, str]]:
        return _get_styles()

    def get_platforms(self) -> list[dict[str, Any]]:
        return _get_platforms()

    def enhance_prompt(self, prompt: str, style_id: str = "none") -> dict[str, Any]:
        return _enhance_prompt(prompt, style_id, self._vault)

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

    def adjust_image(
        self,
        path_str: str,
        brightness: float = 1.0,
        contrast: float = 1.0,
        saturation: float = 1.0,
        warmth: float = 0.0,
    ) -> dict[str, Any]:
        return _apply_image_adjustments(path_str, brightness, contrast, saturation, warmth)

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
        res = _remove_background(path_str, vault=self._vault, prefer_ai=prefer_ai)
        if res.get("ok") and res.get("abs_path") and getattr(self, "_media_server", None):
            res["image_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

    def apply_background_color(self, path_str: str, bg_mode: str = "white") -> dict[str, Any]:
        res = _apply_background_color(path_str, bg_mode=bg_mode)
        if res.get("ok") and res.get("abs_path") and getattr(self, "_media_server", None):
            res["image_url"] = self._media_server.url_for(Path(res["abs_path"]))
        return res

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

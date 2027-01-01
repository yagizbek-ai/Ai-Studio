"""PyWebView entry point and JS bridge for STUDIO-01."""

from __future__ import annotations

import base64
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import webview

from generators import (
    IMAGES_DIR,
    OUTPUTS_DIR,
    enhance_prompt as _enhance_prompt,
    generate_image as _generate_image,
    get_models as _get_models,
    get_styles as _get_styles,
    test_provider_connection,
)
from vault import Vault


BASE_DIR = Path(__file__).resolve().parent
UI_FILE = BASE_DIR / "ui" / "index.html"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


class StudioAPI:
    """Bridge methods exposed safely to the frontend via pywebview."""

    def __init__(self, vault: Vault | None = None) -> None:
        self._vault = vault or Vault()
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    def get_status(self) -> dict[str, Any]:
        masked = self._vault.list_masked_keys()
        configured_count = sum(1 for item in masked.values() if item["configured"])
        return {
            "app_name": "STUDIO-01",
            "version": "0.1.0",
            "vault": self._vault.get_backend_info(),
            "configured_count": configured_count,
            "outputs_dir": str(IMAGES_DIR),
        }

    def get_models(self) -> list[dict[str, Any]]:
        return _get_models(self._vault)

    def get_styles(self) -> list[dict[str, str]]:
        return _get_styles()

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

    def list_gallery(self) -> list[dict[str, Any]]:
        if not OUTPUTS_DIR.exists():
            return []

        items: list[tuple[float, Path]] = []
        for path in OUTPUTS_DIR.rglob("*"):
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                try:
                    mtime = path.stat().st_mtime
                except OSError:
                    continue
                items.append((mtime, path))

        items.sort(key=lambda pair: pair[0], reverse=True)
        gallery: list[dict[str, Any]] = []

        for mtime, path in items:
            try:
                raw = path.read_bytes()
                ext = path.suffix.lower().lstrip(".")
                mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
                b64 = base64.b64encode(raw).decode("ascii")
                rel = path.relative_to(BASE_DIR).as_posix()
                gallery.append(
                    {
                        "filename": path.name,
                        "rel_path": rel,
                        "abs_path": str(path),
                        "size_kb": round(len(raw) / 1024, 1),
                        "created_at": datetime.fromtimestamp(mtime).strftime(
                            "%Y-%m-%d %H:%M"
                        ),
                        "data_url": f"data:{mime};base64,{b64}",
                    }
                )
            except OSError:
                continue

        return gallery

    def open_in_folder(self, path_str: str = "") -> dict[str, Any]:
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        outputs_root = OUTPUTS_DIR.resolve()
        target = IMAGES_DIR.resolve()
        select_file = False

        if path_str:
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
        res["status"] = self.get_status()
        return res

    def delete_key(self, provider: str) -> dict[str, Any]:
        res = self._vault.delete_key(provider)
        res["keys"] = self._vault.list_masked_keys()
        res["models"] = _get_models(self._vault)
        res["status"] = self.get_status()
        return res

    def test_key(self, provider: str) -> dict[str, Any]:
        return test_provider_connection(provider, self._vault)


def main() -> None:
    if not UI_FILE.exists():
        raise FileNotFoundError(f"Arayüz dosyası bulunamadı: {UI_FILE}")

    api = StudioAPI()
    webview.create_window(
        "STUDIO-01 — Yerel AI Stüdyo",
        url=str(UI_FILE),
        js_api=api,
        width=1360,
        height=860,
        min_size=(1024, 680),
        background_color="#111111",
    )
    webview.start(debug=False)


if __name__ == "__main__":
    main()

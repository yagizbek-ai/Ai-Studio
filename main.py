"""PyWebView entry point and modular JS bridge host for Prometheus (STUDIO-01)."""

from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import webview

from api_bridge import (
    BASE_DIR,
    IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
    AudioAPIMixin,
    MediaIOMixin,
    PhotoAPIMixin,
    SettingsAPIMixin,
    TimelineAPIMixin,
    VideoAPIMixin,
)
from audio_engine import AUDIO_DIR
from generators import IMAGES_DIR, OUTPUTS_DIR
from media_server import LocalMediaServer
from process_manager import process_manager
from vault import Vault
from video_generators import VIDEOS_DIR

UI_FILE = BASE_DIR / "ui" / "index.html"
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


class StudioAPI(
    MediaIOMixin,
    PhotoAPIMixin,
    VideoAPIMixin,
    TimelineAPIMixin,
    AudioAPIMixin,
    SettingsAPIMixin,
):
    """Bridge methods exposed safely to the frontend via pywebview."""

    def __init__(self, vault: Vault | None = None) -> None:
        self._vault = vault or Vault()
        self._window: Any = None
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        self._media_server = LocalMediaServer(OUTPUTS_DIR)

    def shutdown(self) -> None:
        """Cancel any active background FFmpeg jobs and close the local media server."""
        process_manager.cancel_all()
        if hasattr(self, "_media_server") and self._media_server is not None:
            self._media_server.close()

    def attach_window(self, window: Any) -> None:
        self._window = window

    def open_external_url(self, url: str) -> dict[str, Any]:
        """Open only allowlisted official HTTPS links in the user's browser."""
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
        background_color="#13151A",
    )
    api.attach_window(window)
    try:
        webview.start(debug=False)
    finally:
        api.shutdown()


if __name__ == "__main__":
    main()

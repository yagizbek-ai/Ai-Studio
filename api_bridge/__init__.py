"""Domain-scoped PyWebView bridge mixins for Prometheus (STUDIO-01)."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}

from api_bridge.audio_api import AudioAPIMixin
from api_bridge.media_io import MediaIOMixin
from api_bridge.photo_api import PhotoAPIMixin
from api_bridge.settings_api import SettingsAPIMixin
from api_bridge.timeline_api import TimelineAPIMixin
from api_bridge.video_api import VideoAPIMixin

__all__ = [
    "BASE_DIR",
    "IMAGE_EXTENSIONS",
    "VIDEO_EXTENSIONS",
    "AudioAPIMixin",
    "MediaIOMixin",
    "PhotoAPIMixin",
    "SettingsAPIMixin",
    "TimelineAPIMixin",
    "VideoAPIMixin",
]

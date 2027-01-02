"""File dialog upload, drag-drop import, gallery listing, and OS folder opener mixin."""

from __future__ import annotations

import base64
import io
import os
import shutil
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import webview
from PIL import Image

from audio_engine import AUDIO_DIR, probe_media_info
from generators import IMAGES_DIR, OUTPUTS_DIR, _detect_image_format, _slugify
from video_generators import VIDEOS_DIR, ensure_video_thumbnail

BASE_DIR = Path(__file__).resolve().parent.parent
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}


class MediaIOMixin:
    """Bridge methods for importing, listing, and revealing local media files."""

    _window: Any
    _media_server: Any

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
        """Fast image-only listing with local HTTP URLs and real dimensions for Timeline Photo Bin."""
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

"""Persistent Character Vault & Visual Consistency helpers for STUDIO-01.

Stores locked character portraits and metadata under ./outputs/.characters/
so they remain gitignored automatically and hidden from the Gallery.
"""

from __future__ import annotations

import base64
import io
import json
import random
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from generators import OUTPUTS_DIR, _load_reference_image

CHARACTERS_DIR = OUTPUTS_DIR / ".characters"
CHARACTERS_DB = CHARACTERS_DIR / "characters.json"

_LOCK = threading.Lock()


def _load_db_unlocked() -> list[dict[str, Any]]:
    if not CHARACTERS_DB.is_file():
        return []
    try:
        raw = json.loads(CHARACTERS_DB.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [item for item in raw if isinstance(item, dict)]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def _save_db_unlocked(entries: list[dict[str, Any]]) -> None:
    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CHARACTERS_DIR / "characters.json.tmp"
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CHARACTERS_DB)


def _image_to_thumb_data_url(path: Path, max_side: int = 256) -> str:
    try:
        from PIL import Image

        with Image.open(path) as im:
            rgb = im.convert("RGB")
            rgb.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=82)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return ""


def _save_normalized_portrait(img_bytes: bytes, dest: Path) -> None:
    from PIL import Image

    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    with Image.open(io.BytesIO(img_bytes)) as im:
        rgb = im.convert("RGB")
        rgb.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        rgb.save(dest, format="PNG")


def _decorate_entry(entry: dict[str, Any]) -> dict[str, Any] | None:
    img_path_str = str(entry.get("image_path") or "").strip()
    if not img_path_str:
        return None
    img_path = Path(img_path_str)
    if not img_path.is_file():
        return None
    return {
        "id": str(entry.get("id") or ""),
        "name": str(entry.get("name") or ""),
        "description": str(entry.get("description") or ""),
        "seed": int(entry.get("seed") or 0),
        "image_path": str(img_path),
        "thumb_data_url": _image_to_thumb_data_url(img_path),
        "created_at": str(entry.get("created_at") or ""),
    }


def list_characters() -> list[dict[str, Any]]:
    """Return saved characters newest-first, skipping missing portrait files."""
    with _LOCK:
        entries = _load_db_unlocked()
    result: list[dict[str, Any]] = []
    for entry in reversed(entries):
        decorated = _decorate_entry(entry)
        if decorated:
            result.append(decorated)
    return result


def get_character(char_id: str) -> dict[str, Any] | None:
    """Return a single character entry by ID if its portrait file still exists."""
    clean_id = (char_id or "").strip()
    if not clean_id:
        return None
    with _LOCK:
        entries = _load_db_unlocked()
    for entry in entries:
        if str(entry.get("id") or "") == clean_id:
            return _decorate_entry(entry)
    return None


def _extract_character_frame_from_video(video_path: Path) -> bytes:
    """Extract a clean early frame (-ss 0.5, falling back to first frame) from a video."""
    import subprocess
    import sys

    from video_generators import _extract_video_frame, _get_ffmpeg_exe

    if not video_path.is_file():
        raise FileNotFoundError("Kaynak video dosyası bulunamadı.")

    CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_jpg = CHARACTERS_DIR / f"_tmp_{uuid.uuid4().hex[:8]}.jpg"
    flags = int(getattr(subprocess, "CREATE_NO_WINDOW", 0)) if sys.platform == "win32" else 0
    from process_manager import run_managed

    try:
        ffmpeg_exe = _get_ffmpeg_exe()
        proc = run_managed(
            [
                ffmpeg_exe,
                "-y",
                "-ss",
                "0.5",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(tmp_jpg),
            ],
            category="video",
            label="char_frame",
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            creationflags=flags,
            temp_paths=[tmp_jpg],
        )
        if proc.returncode == 0 and tmp_jpg.is_file() and tmp_jpg.stat().st_size > 256:
            return tmp_jpg.read_bytes()
    except Exception:
        pass
    finally:
        tmp_jpg.unlink(missing_ok=True)

    frame_bytes, _ = _extract_video_frame(video_path, "first")
    return frame_bytes


def save_character(
    name: str,
    description: str = "",
    image_path: str = "",
    video_path: str = "",
    seed: int | None = None,
) -> dict[str, Any]:
    """Save a reusable locked character from a photo or video frame."""
    clean_name = (name or "").strip()[:60]
    if not clean_name:
        return {"ok": False, "error": "Lütfen karakter için bir ad girin."}

    clean_desc = (description or "").strip()[:600]
    img_bytes: bytes | None = None
    try:
        if image_path and str(image_path).strip():
            img_bytes, _ = _load_reference_image(str(image_path).strip())
        elif video_path and str(video_path).strip():
            from video_generators import _load_reference_video

            safe_video = _load_reference_video(str(video_path).strip())
            img_bytes = _extract_character_frame_from_video(safe_video)
        else:
            return {
                "ok": False,
                "error": "Karakter oluşturmak için bir fotoğraf veya video seçin.",
            }
    except Exception as exc:
        return {"ok": False, "error": f"Karakter görseli alınamadı: {exc}"}

    char_id = f"char_{uuid.uuid4().hex[:8]}"
    portrait_path = CHARACTERS_DIR / f"{char_id}.png"
    try:
        _save_normalized_portrait(img_bytes, portrait_path)
    except Exception as exc:
        portrait_path.unlink(missing_ok=True)
        return {"ok": False, "error": f"Karakter görseli kaydedilemedi: {exc}"}

    try:
        seed_val = int(seed) if seed is not None and int(seed) > 0 else 0
    except (TypeError, ValueError):
        seed_val = 0
    eff_seed = seed_val if seed_val > 0 else random.randint(100000, 999999999)

    entry = {
        "id": char_id,
        "name": clean_name,
        "description": clean_desc,
        "seed": eff_seed,
        "image_path": str(portrait_path),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

    with _LOCK:
        entries = _load_db_unlocked()
        entries.append(entry)
        _save_db_unlocked(entries)

    decorated = _decorate_entry(entry) or entry
    return {
        "ok": True,
        "character": decorated,
        "characters": list_characters(),
    }


def delete_character(char_id: str) -> dict[str, Any]:
    """Delete a saved character metadata entry and portrait image."""
    clean_id = (char_id or "").strip()
    if not clean_id:
        return {"ok": False, "error": "Silinecek karakter kimliği belirtilmedi."}

    removed_path: Path | None = None
    found = False
    with _LOCK:
        entries = _load_db_unlocked()
        kept: list[dict[str, Any]] = []
        for entry in entries:
            if str(entry.get("id") or "") == clean_id:
                found = True
                p_str = str(entry.get("image_path") or "")
                if p_str:
                    removed_path = Path(p_str)
            else:
                kept.append(entry)
        if found:
            _save_db_unlocked(kept)

    if removed_path is not None:
        try:
            removed_path.resolve().relative_to(CHARACTERS_DIR.resolve())
            removed_path.unlink(missing_ok=True)
        except (ValueError, OSError):
            pass

    if not found:
        return {"ok": False, "error": "Karakter bulunamadı.", "characters": list_characters()}

    return {"ok": True, "deleted": clean_id, "characters": list_characters()}


def build_consistency_prompt(
    base_prompt: str,
    character_desc: str = "",
    scene_bible: str = "",
) -> str:
    """Prepend visual identity and continuity directives to a generation prompt."""
    parts: list[str] = []
    clean_char = (character_desc or "").strip().rstrip(".")
    clean_bible = (scene_bible or "").strip().rstrip(".")
    clean_base = (base_prompt or "").strip()

    if clean_char:
        parts.append(
            "Consistent character identity (same face, hair, clothing, and proportions across every frame): "
            f"{clean_char}."
        )
    if clean_bible:
        parts.append(f"Visual continuity: {clean_bible}.")
    if clean_base:
        parts.append(clean_base)
    return " ".join(parts)

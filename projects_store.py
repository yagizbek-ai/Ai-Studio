"""Persistent project save/load store and favorite prompt/template library."""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from generators import OUTPUTS_DIR


PROJECTS_ROOT = OUTPUTS_DIR / ".projects"
PROJECTS_DIR = PROJECTS_ROOT / "projects"
PROMPTS_FILE = PROJECTS_ROOT / "prompts.json"

_LOCK = threading.Lock()
_SAFE_ID_RE = re.compile(r"^[a-z0-9_-]{1,48}$")

BUILTIN_PRESETS: list[dict[str, Any]] = [
    {
        "id": "starter_photo_product",
        "title": "Ürün Stüdyo Çekimi",
        "kind": "photo",
        "style_id": "product",
        "prompt": "mat siyah minimalist kablosuz kulaklık, koyu antrasit beton yüzey, yumuşak yan stüdyo ışığı, ince turuncu kenar yansıması, keskin makro ürün fotoğrafı",
        "builtin": True,
    },
    {
        "id": "starter_photo_portrait",
        "title": "Sinematik Portre",
        "kind": "photo",
        "style_id": "cinematic",
        "prompt": "dramatik stüdyo ışığında genç mimar portresi, koyu sıcak arka plan, 85mm lens sığ alan derinliği, doğal cilt dokusu, film tonları",
        "builtin": True,
    },
    {
        "id": "starter_photo_yt",
        "title": "YouTube Yüksek Tıklama Kapağı",
        "kind": "photo",
        "style_id": "yt_click",
        "prompt": "parlayan fütüristik bilgisayar masası ve şaşırmış teknoloji içerik üreticisi, yüksek kontrastlı kenar ışığı, solda başlık yazısı için temiz boşluk",
        "builtin": True,
    },
    {
        "id": "starter_photo_arch",
        "title": "Mimari Brutalist Konsept",
        "kind": "photo",
        "style_id": "architecture",
        "prompt": "gün batımında brütalist beton ve geniş cam cepheli dağ evi, keskin geometrik gölgeler, mimari fotoğrafçılık, ultra net detay",
        "builtin": True,
    },
    {
        "id": "starter_video_car",
        "title": "Yağmurlu Gece Araba Takibi",
        "kind": "video",
        "style_id": "cinematic",
        "prompt": "yağmurlu ıslak asfaltta yavaşça ilerleyen mat siyah spor otomobil, turuncu sokak lambası yansımaları, alçak açı sinematik kamera takibi",
        "builtin": True,
    },
    {
        "id": "starter_video_product",
        "title": "Ürün Tanıtım Döner Çekim",
        "kind": "video",
        "style_id": "product",
        "prompt": "koyu stüdyo platformunda ağır çekim dönen lüks kronograf saat, dramatik tepe ışığı, cam üzerinde keskin parlamalar",
        "builtin": True,
    },
    {
        "id": "starter_video_yt60",
        "title": "60sn YouTube Belgesel Akışı",
        "kind": "video",
        "style_id": "cinematic",
        "prompt": "Yapay zekanın günlük hayatımızı ve yaratıcı meslekleri 5 yılda nasıl dönüştürdüğünü anlatan sürükleyici 60 saniyelik belgesel videosu",
        "builtin": True,
    },
    {
        "id": "starter_video_coffee",
        "title": "Reels Kahve Buharı",
        "kind": "video",
        "style_id": "ig_editorial",
        "prompt": "sabah güneşi vuran meşe masada seramik fincandan yavaşça yükselen kahve buharı, sıcak gölgeler, yumuşak kamera yaklaşması",
        "builtin": True,
    },
]


def _sanitize_id(raw: str, prefix: str = "item") -> str:
    cleaned = re.sub(r"[^a-z0-9_-]+", "_", (raw or "").strip().lower()).strip("_")[:48]
    if cleaned and _SAFE_ID_RE.match(cleaned):
        return cleaned
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def _validate_id(raw: str) -> str:
    val = (raw or "").strip().lower()
    if not val or not _SAFE_ID_RE.match(val):
        raise ValueError("Geçersiz kimlik (ID).")
    return val


def _project_path(project_id: str) -> Path:
    pid = _validate_id(project_id)
    root = PROJECTS_DIR.resolve()
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    target = (PROJECTS_DIR / f"{pid}.json").resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("Geçersiz proje yolu.") from exc
    return target


def list_projects() -> list[dict[str, Any]]:
    """Return metadata for all saved YouTube & Timeline projects sorted by newest first."""
    if not PROJECTS_DIR.is_dir():
        return []
    items: list[dict[str, Any]] = []
    with _LOCK:
        files = list(PROJECTS_DIR.glob("*.json"))
    for fp in files:
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
            payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
            kind = str(data.get("kind") or "youtube")
            if kind == "timeline":
                count = len(payload.get("clips") or [])
            else:
                count = len(payload.get("scenes") or [])
            items.append(
                {
                    "id": str(data.get("id") or fp.stem),
                    "name": str(data.get("name") or fp.stem),
                    "kind": kind,
                    "scene_count": count,
                    "updated_at": str(data.get("updated_at") or ""),
                }
            )
        except (OSError, json.JSONDecodeError):
            continue
    items.sort(key=lambda x: x["updated_at"], reverse=True)
    return items


def save_project(
    name: str,
    kind: str,
    payload: dict[str, Any],
    project_id: str = "",
) -> dict[str, Any]:
    """Create or update a saved project JSON inside ./outputs/.projects/projects/."""
    clean_name = (name or "").strip()[:120]
    if not clean_name:
        return {"ok": False, "error": "Proje adı boş olamaz."}
    clean_kind = (kind or "youtube").strip().lower()
    if clean_kind not in ("youtube", "timeline"):
        return {"ok": False, "error": "Geçersiz proje türü."}
    if not isinstance(payload, dict):
        return {"ok": False, "error": "Proje verisi geçersiz."}

    if project_id:
        try:
            pid = _validate_id(project_id)
        except ValueError:
            pid = _sanitize_id(clean_name, prefix=clean_kind[:2])
    else:
        pid = _sanitize_id(f"{clean_kind[:2]}_{datetime.now().strftime('%Y%m%d_%H%M')}_{uuid.uuid4().hex[:4]}", prefix="pj")

    record = {
        "version": 1,
        "id": pid,
        "name": clean_name,
        "kind": clean_kind,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "payload": payload,
    }
    target = _project_path(pid)
    with _LOCK:
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "id": pid,
        "name": clean_name,
        "kind": clean_kind,
        "updated_at": record["updated_at"],
    }


def load_project(project_id: str) -> dict[str, Any]:
    try:
        target = _project_path(project_id)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    if not target.is_file():
        return {"ok": False, "error": "Proje bulunamadı."}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"ok": False, "error": "Proje dosyası okunamadı."}
        return {"ok": True, "project": data}
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": f"Proje yüklenemedi: {exc}"}


def delete_project(project_id: str) -> dict[str, Any]:
    try:
        target = _project_path(project_id)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    if not target.is_file():
        return {"ok": False, "error": "Proje bulunamadı."}
    try:
        with _LOCK:
            target.unlink()
        return {"ok": True, "deleted": project_id}
    except OSError as exc:
        return {"ok": False, "error": f"Silme hatası: {exc}"}


def _load_user_presets() -> list[dict[str, Any]]:
    if not PROMPTS_FILE.is_file():
        return []
    try:
        data = json.loads(PROMPTS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [p for p in data if isinstance(p, dict)]
    except (OSError, json.JSONDecodeError):
        return []
    return []


def _save_user_presets(items: list[dict[str, Any]]) -> None:
    PROJECTS_ROOT.mkdir(parents=True, exist_ok=True)
    PROMPTS_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def list_prompt_presets(kind: str = "all") -> list[dict[str, Any]]:
    filt = (kind or "all").strip().lower()
    with _LOCK:
        user_items = _load_user_presets()
    combined = [dict(p, builtin=False) for p in reversed(user_items)] + [dict(p) for p in BUILTIN_PRESETS]
    if filt in ("photo", "video"):
        return [p for p in combined if p.get("kind") == filt]
    return combined


def save_prompt_preset(
    title: str,
    prompt: str,
    kind: str = "photo",
    style_id: str = "none",
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    clean_title = (title or "").strip()[:80]
    clean_prompt = (prompt or "").strip()[:2000]
    if not clean_title or not clean_prompt:
        return {"ok": False, "error": "Şablon başlığı ve prompt metni gerekli."}
    clean_kind = "video" if (kind or "").strip().lower() == "video" else "photo"
    pid = _sanitize_id(f"fav_{uuid.uuid4().hex[:8]}", prefix="fav")
    item = {
        "id": pid,
        "title": clean_title,
        "prompt": clean_prompt,
        "kind": clean_kind,
        "style_id": str(style_id or "none"),
        "meta": meta if isinstance(meta, dict) else {},
        "builtin": False,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    with _LOCK:
        items = _load_user_presets()
        items.append(item)
        _save_user_presets(items[-120:])
    return {"ok": True, "preset": item}


def delete_prompt_preset(preset_id: str) -> dict[str, Any]:
    try:
        pid = _validate_id(preset_id)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    if pid.startswith("starter_"):
        return {"ok": False, "error": "Yerleşik şablonlar silinemez."}
    with _LOCK:
        items = _load_user_presets()
        kept = [p for p in items if str(p.get("id") or "") != pid]
        if len(kept) == len(items):
            return {"ok": False, "error": "Şablon bulunamadı."}
        _save_user_presets(kept)
    return {"ok": True, "deleted": pid}

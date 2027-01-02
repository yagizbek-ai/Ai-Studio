"""Local usage ledger, Cloudflare daily Neuron tracker, and BYOK cost estimator."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from generators import OUTPUTS_DIR


PROJECTS_ROOT = OUTPUTS_DIR / ".projects"
USAGE_FILE = PROJECTS_ROOT / "usage_log.json"
CF_DAILY_NEURONS_LIMIT = 10000
CF_FLUX1_NEURONS_PER_IMG = 173  # 1024x1024 @ 4 steps (~172.8 Neurons)
CF_FREE_DAILY_IMAGE_LIMIT = 10
_CF_PHOTO_OPS = {"generate", "edit", "outpaint"}

_LOCK = threading.Lock()

# Approximate per-operation BYOK USD estimates (official list prices vary by resolution/duration).
_MODEL_USD_EST: dict[str, float] = {
    "gemini_nb3": 0.04,
    "gemini_nb21": 0.02,
    "gemini_omni_video": 0.25,
    "openai_gpt_image": 0.06,
    "openai_gpt_image_fast": 0.03,
    "openai_sora2_pro": 0.50,
    "openai_sora2": 0.20,
    "kling_direct": 0.28,
    "kling_v26": 0.14,
    "pollinations": 0.0,
    "cloudflare_flux": 0.0,
    "hf_flux": 0.0,
    "hf_ltx_free": 0.0,
    "hf_ltx23_free": 0.0,
    "hf_ltx25_free": 0.0,
    "hf_hunyuan15_free": 0.0,
    "hf_minimax_h3_free": 0.0,
    "hf_wan_free": 0.0,
    "pol_wan22_fast": 0.05,
    "pol_happywan": 0.125,
    "pol_ltx25_fast": 0.15,
    "pol_seedance_fast": 0.105,
    "pol_veo31_fast": 0.40,
    "local_motion": 0.0,
    "local": 0.0,
    "timeline_editor": 0.0,
    "openai_tts": 0.015,
    "gemini_tts": 0.01,
    "gemini_lyria4": 0.10,
    "edge_tts": 0.0,
    "cf_aura": 0.0,
    "cf_whisper": 0.0,
    "hf_chatterbox": 0.0,
    "hf_chatterbox_multi": 0.0,
    "hf_qwen3_tts": 0.0,
    "hf_musicgen": 0.0,
    "hf_acemusic_flash": 0.0,
    "hf_mmaudio": 0.0,
    "local_music": 0.0,
    "local_sfx": 0.0,
}

# Approximate Cloudflare Workers AI Neuron consumption per operation.
_CF_NEURONS_EST: dict[str, int] = {
    "generate": 173,
    "edit": 126,
    "outpaint": 126,
    "enhance": 12,
    "tts": 250,
    "transcribe": 47,
}


def _utc_day() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _utc_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _load_entries() -> list[dict[str, Any]]:
    if not USAGE_FILE.is_file():
        return []
    try:
        data = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [e for e in data if isinstance(e, dict)]
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return [e for e in data["entries"] if isinstance(e, dict)]
    except (OSError, json.JSONDecodeError):
        return []
    return []


def _save_entries(entries: list[dict[str, Any]]) -> None:
    PROJECTS_ROOT.mkdir(parents=True, exist_ok=True)
    # Cap ledger size at the most recent 2,000 events.
    trimmed = entries[-2000:]
    payload = {"version": 1, "entries": trimmed}
    USAGE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _estimate_neurons(provider: str, model_id: str, operation: str, count: int) -> int:
    prov = (provider or "").strip().lower()
    mid = (model_id or "").strip().lower()
    if prov == "cloudflare" or mid in ("cloudflare_flux", "cf_aura", "cf_whisper"):
        per = _CF_NEURONS_EST.get((operation or "generate").strip().lower(), 173)
        return max(0, per * max(1, int(count)))
    return 0


def _estimate_usd(model_id: str, count: int) -> float:
    mid = (model_id or "").strip().lower()
    unit = _MODEL_USD_EST.get(mid, 0.0)
    return round(unit * max(1, int(count)), 4)


def record_usage(
    provider: str,
    model_id: str,
    operation: str,
    *,
    count: int = 1,
    neurons: int | None = None,
    cost_usd: float | None = None,
) -> dict[str, Any]:
    """Append one completed operation to the local usage ledger."""
    safe_count = max(1, int(count or 1))
    prov = (provider or "local").strip().lower()
    mid = (model_id or "local").strip().lower()
    op = (operation or "generate").strip().lower()
    now_utc = datetime.now(timezone.utc)
    n_val = int(neurons) if neurons is not None else _estimate_neurons(prov, mid, op, safe_count)
    c_val = round(float(cost_usd), 4) if cost_usd is not None else _estimate_usd(mid, safe_count)

    entry = {
        "ts": now_utc.isoformat(timespec="seconds"),
        "day": now_utc.strftime("%Y-%m-%d"),
        "provider": prov,
        "model_id": mid,
        "operation": op,
        "count": safe_count,
        "neurons": max(0, n_val),
        "cost_usd": max(0.0, c_val),
    }

    with _LOCK:
        entries = _load_entries()
        entries.append(entry)
        _save_entries(entries)
    return entry


def get_usage_summary() -> dict[str, Any]:
    """Aggregate daily Cloudflare Neurons and estimated BYOK USD totals."""
    today = _utc_day()
    month = _utc_month()

    with _LOCK:
        entries = _load_entries()

    cf_neurons_today = 0
    cf_images_today = 0
    today_usd = 0.0
    month_usd = 0.0
    total_usd = 0.0
    today_ops = 0
    total_ops = 0
    by_provider: dict[str, dict[str, Any]] = {}

    for e in entries:
        day = str(e.get("day") or str(e.get("ts") or "")[:10])
        prov = str(e.get("provider") or "local").lower()
        op = str(e.get("operation") or "").lower()
        cnt = max(1, int(e.get("count") or 1))
        nrn = max(0, int(e.get("neurons") or 0))
        usd = max(0.0, float(e.get("cost_usd") or 0.0))

        total_ops += cnt
        total_usd += usd
        if day.startswith(month):
            month_usd += usd
        if day == today:
            today_ops += cnt
            today_usd += usd
            cf_neurons_today += nrn
            if prov == "cloudflare" and op in _CF_PHOTO_OPS:
                cf_images_today += cnt

        bucket = by_provider.setdefault(prov, {"ops": 0, "cost_usd": 0.0, "neurons": 0})
        bucket["ops"] += cnt
        bucket["cost_usd"] = round(bucket["cost_usd"] + usd, 4)
        bucket["neurons"] += nrn

    pct = min(100, round((cf_neurons_today / CF_DAILY_NEURONS_LIMIT) * 100)) if CF_DAILY_NEURONS_LIMIT > 0 else 0
    rem_imgs = max(0, (CF_DAILY_NEURONS_LIMIT - cf_neurons_today) // CF_FLUX1_NEURONS_PER_IMG)
    img_pct = min(100, round((cf_images_today / CF_FREE_DAILY_IMAGE_LIMIT) * 100)) if CF_FREE_DAILY_IMAGE_LIMIT > 0 else 0

    return {
        "ok": True,
        "utc_day": today,
        "cf_neurons_today": cf_neurons_today,
        "cf_neurons_limit": CF_DAILY_NEURONS_LIMIT,
        "cf_neurons_pct": pct,
        "cf_images_remaining_est": rem_imgs,
        "cf_images_today": cf_images_today,
        "cf_images_limit": CF_FREE_DAILY_IMAGE_LIMIT,
        "cf_images_remaining": max(0, CF_FREE_DAILY_IMAGE_LIMIT - cf_images_today),
        "cf_images_pct": img_pct,
        "today_usd": round(today_usd, 4),
        "month_usd": round(month_usd, 4),
        "total_usd": round(total_usd, 4),
        "today_ops": today_ops,
        "total_ops": total_ops,
        "by_provider": by_provider,
        "recent": list(reversed(entries[-12:])),
    }


def check_cf_free_photo_limit(is_personal: bool = False) -> tuple[bool, int, int]:
    """Return (allowed, used_today, daily_limit) for the shared free Cloudflare tier."""
    if is_personal:
        return True, 0, CF_FREE_DAILY_IMAGE_LIMIT
    today = _utc_day()
    with _LOCK:
        entries = _load_entries()
    used = 0
    for e in entries:
        day = str(e.get("day") or str(e.get("ts") or "")[:10])
        if day != today:
            continue
        prov = str(e.get("provider") or "").lower()
        op = str(e.get("operation") or "").lower()
        if prov == "cloudflare" and op in _CF_PHOTO_OPS:
            used += max(1, int(e.get("count") or 1))
    return used < CF_FREE_DAILY_IMAGE_LIMIT, used, CF_FREE_DAILY_IMAGE_LIMIT


def reset_usage() -> dict[str, Any]:
    """Clear the local usage ledger and return an empty summary."""
    with _LOCK:
        _save_entries([])
    return get_usage_summary()

"""Live Hugging Face ZeroGPU quota & account tier connector for Prometheus (STUDIO-01)."""

from __future__ import annotations

import hashlib
import threading
import time
from typing import Any

import requests

from generators import USER_AGENT
from vault import Vault


HF_ZEROGPU_QUOTA_URL = "https://huggingface.co/api/spaces/zero-gpu/quota"
HF_WHOAMI_URL = "https://huggingface.co/api/whoami-v2"
_CACHE_TTL_SEC = 20.0

_LOCK = threading.Lock()
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


def _token_fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]


def invalidate_hf_quota_cache() -> None:
    """Drop cached Hugging Face quota data (called when token changes)."""
    with _LOCK:
        _CACHE.clear()


def _unconfigured_payload() -> dict[str, Any]:
    return {
        "ok": True,
        "configured": False,
        "username": "",
        "is_pro": False,
        "plan_label": "Anonim",
        "base_sec": 300,
        "current_sec": 0.0,
        "used_sec": 0.0,
        "pct_used": 0,
        "pct_remaining": 0,
        "resets_at": None,
        "overquota_used": 0,
        "runs_used": 0,
        "runs_limit": 8,
        "runs_remaining": 0,
        "runs_resets_at": None,
        "error": "",
        "fetched_at": int(time.time()),
    }


def get_hf_quota(vault: Vault | None = None, *, force: bool = False) -> dict[str, Any]:
    """Fetch live ZeroGPU remaining seconds, daily runs, and account tier for the saved HF token."""
    v = vault or Vault()
    token = (v.get_raw_key("huggingface") or "").strip()
    if not token:
        return _unconfigured_payload()

    fp = _token_fingerprint(token)
    now = time.monotonic()
    if not force:
        with _LOCK:
            cached = _CACHE.get(fp)
            if cached and (now - cached[0]) < _CACHE_TTL_SEC:
                return dict(cached[1])

    headers = {
        "Authorization": f"Bearer {token}",
        "User-Agent": USER_AGENT,
    }

    username = ""
    is_pro = False
    base_sec = 300.0
    current_sec = 0.0
    resets_at: str | None = None
    overquota_used = 0.0
    runs_used = 0
    runs_limit = 0
    runs_remaining = 0
    runs_resets_at: str | None = None
    errors: list[str] = []

    # 1. Account tier & username
    try:
        r_who = requests.get(HF_WHOAMI_URL, headers=headers, timeout=8)
        if r_who.status_code == 200:
            who = r_who.json()
            if isinstance(who, dict):
                username = str(who.get("name") or "").strip()
                is_pro = bool(who.get("isPro"))
        elif r_who.status_code in (401, 403):
            errors.append("Hugging Face token geçersiz veya yetkisiz.")
        else:
            errors.append(f"Hesap bilgisi alınamadı (HTTP {r_who.status_code}).")
    except (requests.RequestException, ValueError) as exc:
        errors.append(f"Hesap sorgusu başarısız: {exc}")

    # 2. Live ZeroGPU quota (seconds + daily runs)
    try:
        r_q = requests.get(HF_ZEROGPU_QUOTA_URL, headers=headers, timeout=8)
        if r_q.status_code == 200:
            q = r_q.json()
            if isinstance(q, dict):
                base_sec = max(0.0, float(q.get("base") or 0.0))
                current_sec = max(0.0, float(q.get("current") or 0.0))
                resets_at = str(q["resetsAt"]) if q.get("resetsAt") else None
                overquota_used = max(0.0, float(q.get("overquotaUsed") or 0.0))
                runs = q.get("runs")
                if isinstance(runs, dict):
                    runs_used = max(0, int(runs.get("used") or 0))
                    runs_limit = max(0, int(runs.get("limit") or 0))
                    runs_remaining = max(0, int(runs.get("remaining") or 0))
                    runs_resets_at = str(runs["resetsAt"]) if runs.get("resetsAt") else None
        elif r_q.status_code in (401, 403):
            errors.append("ZeroGPU kotası için token yetkisi reddedildi.")
        else:
            errors.append(f"ZeroGPU kota yanıtı alınamadı (HTTP {r_q.status_code}).")
    except (requests.RequestException, ValueError) as exc:
        errors.append(f"Kota sorgusu başarısız: {exc}")

    used_sec = round(max(0.0, base_sec - current_sec), 1)
    pct_used = min(100, round((used_sec / base_sec) * 100)) if base_sec > 0 else 0
    pct_remaining = max(0, 100 - pct_used)

    result: dict[str, Any] = {
        "ok": True,
        "configured": True,
        "username": username,
        "is_pro": is_pro,
        "plan_label": "PRO" if is_pro else "Ücretsiz",
        "base_sec": round(base_sec, 1),
        "current_sec": round(current_sec, 1),
        "used_sec": used_sec,
        "pct_used": pct_used,
        "pct_remaining": pct_remaining,
        "resets_at": resets_at,
        "overquota_used": round(overquota_used, 1),
        "runs_used": runs_used,
        "runs_limit": runs_limit,
        "runs_remaining": runs_remaining,
        "runs_resets_at": runs_resets_at,
        "error": " · ".join(dict.fromkeys(errors)),
        "fetched_at": int(time.time()),
    }

    if not errors:
        with _LOCK:
            _CACHE[fp] = (now, dict(result))
    return result

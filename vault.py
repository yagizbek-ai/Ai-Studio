"""Secure BYOK API key vault using OS keyring with local JSON fallback."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

try:
    import keyring
    from keyring.errors import KeyringError, PasswordDeleteError
except ImportError:  # pragma: no cover - fallback when keyring is missing
    keyring = None  # type: ignore[assignment]
    KeyringError = Exception  # type: ignore[misc,assignment]
    PasswordDeleteError = Exception  # type: ignore[misc,assignment]


SERVICE_NAME = "studio01_byok_vault"
PROVIDERS = ("gemini", "openai", "fal", "huggingface", "cloudflare", "kling", "runway", "replicate")
FALLBACK_FILE = Path(__file__).resolve().parent / ".vault_secret.json"


def mask_key(key: str) -> str:
    """Return a masked representation of an API key (e.g. sk-••••1234)."""
    cleaned = (key or "").strip()
    if not cleaned:
        return ""
    if cleaned.startswith(("http://", "https://")):
        if len(cleaned) <= 42:
            return cleaned
        return f"{cleaned[:24]}…{cleaned[-14:]}"
    if ":" in cleaned:
        left, right = cleaned.split(":", 1)
        if len(left) >= 4 and len(right) >= 4:
            return f"{left[:4]}••••:••••{right[-4:]}"
    if len(cleaned) <= 8:
        return f"••••{cleaned[-2:]}"
    return f"{cleaned[:3]}••••{cleaned[-4:]}"


class Vault:
    """Manages provider API keys via OS keyring, falling back to local JSON."""

    def __init__(
        self,
        service_name: str = SERVICE_NAME,
        fallback_file: Path = FALLBACK_FILE,
    ) -> None:
        self.service_name = service_name
        self.fallback_file = Path(fallback_file)
        self._use_keyring = self._probe_keyring()

    def _probe_keyring(self) -> bool:
        if keyring is None:
            return False
        try:
            keyring.get_password(self.service_name, "__probe__")
            return True
        except (KeyringError, OSError, RuntimeError):
            return False

    def _read_fallback(self) -> dict[str, str]:
        if not self.fallback_file.exists():
            return {}
        try:
            data = json.loads(self.fallback_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items() if k in PROVIDERS and v}
        except (OSError, json.JSONDecodeError):
            pass
        return {}

    def _write_fallback(self, data: dict[str, str]) -> None:
        self.fallback_file.parent.mkdir(parents=True, exist_ok=True)
        self.fallback_file.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        try:
            os.chmod(self.fallback_file, 0o600)
        except OSError:
            pass

    def get_backend_info(self) -> dict[str, str]:
        if self._use_keyring:
            return {
                "backend": "keyring",
                "label": "OS Şifreli Kasa (Keyring)",
            }
        return {
            "backend": "json_fallback",
            "label": "Yerel Yedek Kasa (JSON)",
        }

    def set_key(self, provider: str, api_key: str) -> dict[str, Any]:
        provider = (provider or "").strip().lower()
        if provider not in PROVIDERS:
            return {"ok": False, "error": f"Geçersiz sağlayıcı: {provider}"}

        cleaned = (api_key or "").strip()
        if not cleaned:
            return {"ok": False, "error": "API anahtarı boş olamaz."}

        if self._use_keyring and keyring is not None:
            try:
                keyring.set_password(self.service_name, provider, cleaned)
            except (KeyringError, OSError, RuntimeError):
                self._use_keyring = False
                data = self._read_fallback()
                data[provider] = cleaned
                self._write_fallback(data)
        else:
            data = self._read_fallback()
            data[provider] = cleaned
            self._write_fallback(data)

        return {
            "ok": True,
            "provider": provider,
            "masked": mask_key(cleaned),
            "backend": self.get_backend_info()["backend"],
        }

    def get_raw_key(self, provider: str) -> str | None:
        """Internal server-side helper. NEVER expose return value to JS UI."""
        provider = (provider or "").strip().lower()
        if provider not in PROVIDERS:
            return None

        if self._use_keyring and keyring is not None:
            try:
                value = keyring.get_password(self.service_name, provider)
                if value:
                    return value.strip()
                return None
            except (KeyringError, OSError, RuntimeError):
                self._use_keyring = False

        data = self._read_fallback()
        value = data.get(provider)
        return value.strip() if value else None

    def delete_key(self, provider: str) -> dict[str, Any]:
        provider = (provider or "").strip().lower()
        if provider not in PROVIDERS:
            return {"ok": False, "error": f"Geçersiz sağlayıcı: {provider}"}

        if self._use_keyring and keyring is not None:
            try:
                keyring.delete_password(self.service_name, provider)
            except PasswordDeleteError:
                pass
            except (KeyringError, OSError, RuntimeError):
                self._use_keyring = False

        # Also clean fallback file if present
        data = self._read_fallback()
        if provider in data:
            del data[provider]
            if data:
                self._write_fallback(data)
            else:
                try:
                    self.fallback_file.unlink(missing_ok=True)
                except OSError:
                    pass

        return {"ok": True, "provider": provider}

    def list_masked_keys(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for provider in PROVIDERS:
            raw = self.get_raw_key(provider)
            result[provider] = {
                "configured": bool(raw),
                "masked": mask_key(raw) if raw else "",
            }
        return result

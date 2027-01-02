"""Settings, BYOK vault, Cloudflare wizard, and quota tracking bridge mixin."""

from __future__ import annotations

from typing import Any

from audio_studio import get_audio_engines as _get_audio_engines
from generators import (
    DEFAULT_CF_PROXY_URL,
    IMAGES_DIR,
    extract_cloudflare_account_id,
    get_models as _get_models,
    test_provider_connection,
    verify_cloudflare_direct_credentials,
)
from hf_quota import (
    get_hf_quota as _get_hf_quota,
    invalidate_hf_quota_cache as _invalidate_hf_quota_cache,
)
from usage_tracker import (
    get_usage_summary as _get_usage_summary,
    reset_usage as _reset_usage,
)
from vault import Vault
from video_generators import get_video_models as _get_video_models


class SettingsAPIMixin:
    """Bridge methods for app status, API keys, Cloudflare wizard, and usage quotas."""

    _vault: Vault

    def _get_cloudflare_mode(self) -> str:
        raw = (self._vault.get_raw_key("cloudflare") or "").strip()
        if not raw or raw.rstrip("/").lower() == DEFAULT_CF_PROXY_URL.rstrip("/").lower():
            return "shared_pool"
        if raw.lower().startswith(("https://", "http://")):
            return "personal_proxy"
        return "personal_direct"

    def get_status(self) -> dict[str, Any]:
        masked = self._vault.list_masked_keys()
        configured_count = sum(1 for item in masked.values() if item["configured"])
        cf_mode = self._get_cloudflare_mode()
        return {
            "app_name": "Prometheus",
            "version": "0.1.0",
            "vault": self._vault.get_backend_info(),
            "configured_count": configured_count,
            "outputs_dir": str(IMAGES_DIR),
            "cloudflare_mode": cf_mode,
            "cloudflare_personal": cf_mode != "shared_pool",
            "hf_configured": bool(self._vault.get_raw_key("huggingface")),
        }

    def connect_cloudflare_wizard(self, account_id: str, api_token: str) -> dict[str, Any]:
        """Validate, verify Workers AI permissions, and save a user's personal Cloudflare account."""
        clean_acct = extract_cloudflare_account_id(account_id or "")
        if not clean_acct:
            return {
                "ok": False,
                "error_code": "ACCOUNT_FORMAT",
                "error": "Geçerli bir 32 karakterlik Cloudflare Account ID girin (veya Cloudflare panel URL'sini yapıştırın).",
            }
        clean_tok = (api_token or "").strip()
        if (
            len(clean_tok) < 20
            or any(ch.isspace() for ch in clean_tok)
            or clean_tok.lower().startswith(("http://", "https://"))
        ):
            return {
                "ok": False,
                "error_code": "TOKEN_FORMAT",
                "error": "Geçerli bir Cloudflare API Token girin (boşluksuz, en az 20 karakter).",
            }
        try:
            check = verify_cloudflare_direct_credentials(clean_acct, clean_tok)
        except Exception as exc:
            return {
                "ok": False,
                "error_code": "NETWORK_ERROR",
                "error": f"Cloudflare'e bağlanılamadı: {exc}",
            }
        if not check.get("ok"):
            return {
                "ok": False,
                "error_code": str(check.get("error_code") or "VERIFY_FAILED"),
                "error": str(check.get("message") or "Cloudflare doğrulaması başarısız."),
                "token_ok": bool(check.get("token_ok")),
                "ai_ok": bool(check.get("ai_ok")),
            }

        save_res = self._vault.set_key("cloudflare", f"{clean_acct}:{clean_tok}")
        if not save_res.get("ok"):
            return {
                "ok": False,
                "error_code": "VAULT_ERROR",
                "error": str(save_res.get("error") or "Anahtar yerel kasaya kaydedilemedi."),
            }

        return {
            "ok": True,
            "account_id_masked": f"{clean_acct[:4]}••••{clean_acct[-4:]}",
            "message": str(check.get("message") or ""),
            "token_ok": True,
            "ai_ok": True,
            "keys": self._vault.list_masked_keys(),
            "models": _get_models(self._vault),
            "video_models": _get_video_models(self._vault),
            "audio_engines": _get_audio_engines(self._vault),
            "status": self.get_status(),
        }

    def get_keys(self) -> dict[str, dict[str, Any]]:
        return self._vault.list_masked_keys()

    def save_key(self, provider: str, api_key: str) -> dict[str, Any]:
        res = self._vault.set_key(provider, api_key)
        if str(provider or "").strip().lower() == "huggingface":
            _invalidate_hf_quota_cache()
        res["keys"] = self._vault.list_masked_keys()
        res["models"] = _get_models(self._vault)
        res["video_models"] = _get_video_models(self._vault)
        res["audio_engines"] = _get_audio_engines(self._vault)
        res["status"] = self.get_status()
        return res

    def delete_key(self, provider: str) -> dict[str, Any]:
        res = self._vault.delete_key(provider)
        if str(provider or "").strip().lower() == "huggingface":
            _invalidate_hf_quota_cache()
        res["keys"] = self._vault.list_masked_keys()
        res["models"] = _get_models(self._vault)
        res["video_models"] = _get_video_models(self._vault)
        res["audio_engines"] = _get_audio_engines(self._vault)
        res["status"] = self.get_status()
        return res

    def test_key(self, provider: str) -> dict[str, Any]:
        return test_provider_connection(provider, self._vault)

    def get_usage_summary(self) -> dict[str, Any]:
        return _get_usage_summary()

    def get_hf_quota(self, force: bool = False) -> dict[str, Any]:
        return _get_hf_quota(self._vault, force=bool(force))

    def reset_usage(self) -> dict[str, Any]:
        return _reset_usage()

"""Image generation backends and API connection testers for STUDIO-01."""

from __future__ import annotations

import base64
import random
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

from vault import Vault


BASE_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = BASE_DIR / "outputs"
IMAGES_DIR = OUTPUTS_DIR / "images"

ASPECT_RATIOS: dict[str, tuple[int, int]] = {
    "1:1": (1024, 1024),
    "16:9": (1280, 720),
    "9:16": (720, 1280),
}

MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "pollinations",
        "label": "Pollinations.ai — Flux (Ücretsiz)",
        "provider": None,
        "requires_key": False,
    },
    {
        "id": "openai_dalle3",
        "label": "OpenAI — DALL-E 3",
        "provider": "openai",
        "requires_key": True,
    },
    {
        "id": "gemini_imagen",
        "label": "Google Gemini — Imagen 3",
        "provider": "gemini",
        "requires_key": True,
    },
    {
        "id": "fal_flux",
        "label": "Fal.ai — FLUX.1 Schnell",
        "provider": "fal",
        "requires_key": True,
    },
    {
        "id": "hf_flux",
        "label": "HuggingFace — FLUX.1 Schnell",
        "provider": "huggingface",
        "requires_key": True,
    },
]

MODEL_MAP: dict[str, dict[str, Any]] = {m["id"]: m for m in MODEL_CATALOG}

USER_AGENT = "STUDIO-01/0.1.0 (Local BYOK Desktop Studio)"
REQUEST_TIMEOUT = 60
TEST_TIMEOUT = 10


def _slugify(text: str, max_len: int = 32) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    if not slug:
        slug = "render"
    return slug[:max_len].strip("-") or "render"


def _detect_image_format(data: bytes, content_type: str = "") -> tuple[str, str]:
    """Return (extension, mime_type) from magic bytes or content-type header."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"

    ct = (content_type or "").lower()
    if "jpeg" in ct or "jpg" in ct:
        return "jpg", "image/jpeg"
    if "webp" in ct:
        return "webp", "image/webp"
    return "png", "image/png"


def get_models(vault: Vault) -> list[dict[str, Any]]:
    """Return model catalog annotated with whether each model is enabled."""
    models: list[dict[str, Any]] = []
    for entry in MODEL_CATALOG:
        provider = entry["provider"]
        enabled = (not entry["requires_key"]) or bool(
            provider and vault.get_raw_key(provider)
        )
        models.append(
            {
                "id": entry["id"],
                "label": entry["label"],
                "provider": provider,
                "requires_key": entry["requires_key"],
                "enabled": enabled,
            }
        )
    return models


def _call_pollinations(prompt: str, width: int, height: int) -> tuple[bytes, str]:
    seed = random.randint(1, 2_147_483_647)
    encoded_prompt = quote(prompt, safe="")
    url = (
        f"https://image.pollinations.ai/prompt/{encoded_prompt}"
        f"?width={width}&height={height}&nologo=true&seed={seed}"
    )
    resp = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Pollinations.ai HTTP {resp.status_code} hatası döndürdü."
        )
    return resp.content, resp.headers.get("Content-Type", "")


def _call_openai_dalle3(
    prompt: str, aspect_ratio: str, api_key: str
) -> tuple[bytes, str]:
    size_map = {
        "1:1": "1024x1024",
        "16:9": "1792x1024",
        "9:16": "1024x1792",
    }
    resp = requests.post(
        "https://api.openai.com/v1/images/generations",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        json={
            "model": "dall-e-3",
            "prompt": prompt,
            "n": 1,
            "size": size_map.get(aspect_ratio, "1024x1024"),
            "response_format": "b64_json",
        },
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        detail = _extract_error(resp)
        raise RuntimeError(f"OpenAI HTTP {resp.status_code}: {detail}")

    payload = resp.json()
    b64 = payload["data"][0]["b64_json"]
    return base64.b64decode(b64), "image/png"


def _call_gemini_imagen(
    prompt: str, aspect_ratio: str, api_key: str
) -> tuple[bytes, str]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"imagen-3.0-generate-002:predict?key={api_key}"
    )
    resp = requests.post(
        url,
        headers={
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        json={
            "instances": [{"prompt": prompt}],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": aspect_ratio,
            },
        },
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        detail = _extract_error(resp)
        raise RuntimeError(f"Gemini Imagen HTTP {resp.status_code}: {detail}")

    payload = resp.json()
    preds = payload.get("predictions") or []
    if not preds or "bytesBase64Encoded" not in preds[0]:
        raise RuntimeError("Gemini yanıtında görsel verisi bulunamadı.")
    mime = preds[0].get("mimeType", "image/png")
    return base64.b64decode(preds[0]["bytesBase64Encoded"]), mime


def _call_fal_flux(
    prompt: str, aspect_ratio: str, api_key: str
) -> tuple[bytes, str]:
    size_map = {
        "1:1": "square_hd",
        "16:9": "landscape_16_9",
        "9:16": "portrait_16_9",
    }
    resp = requests.post(
        "https://fal.run/fal-ai/flux/schnell",
        headers={
            "Authorization": f"Key {api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        json={
            "prompt": prompt,
            "image_size": size_map.get(aspect_ratio, "square_hd"),
            "num_images": 1,
        },
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        detail = _extract_error(resp)
        raise RuntimeError(f"Fal.ai HTTP {resp.status_code}: {detail}")

    payload = resp.json()
    images = payload.get("images") or []
    if not images or "url" not in images[0]:
        raise RuntimeError("Fal.ai yanıtında görsel bağlantısı bulunamadı.")

    img_resp = requests.get(
        images[0]["url"],
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    if img_resp.status_code != 200:
        raise RuntimeError(
            f"Fal.ai görsel indirme hatası (HTTP {img_resp.status_code})."
        )
    return img_resp.content, img_resp.headers.get("Content-Type", "")


def _call_hf_flux(prompt: str, api_key: str) -> tuple[bytes, str]:
    url = (
        "https://router.huggingface.co/hf-inference/models/"
        "black-forest-labs/FLUX.1-schnell"
    )
    resp = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        json={"inputs": prompt},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        detail = _extract_error(resp)
        raise RuntimeError(f"HuggingFace HTTP {resp.status_code}: {detail}")
    return resp.content, resp.headers.get("Content-Type", "")


def _extract_error(resp: requests.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or err)
            if err:
                return str(err)
            if data.get("message"):
                return str(data["message"])
            if data.get("detail"):
                return str(data["detail"])
    except ValueError:
        pass
    text = (resp.text or "").strip()
    return text[:220] if text else "Bilinmeyen API hatası"


def generate_image(
    prompt: str,
    aspect_ratio: str,
    model_id: str,
    vault: Vault,
) -> dict[str, Any]:
    """Generate an image via the selected model and save it to ./outputs/images/."""
    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        return {"ok": False, "error": "Lütfen bir prompt girin."}

    if aspect_ratio not in ASPECT_RATIOS:
        return {
            "ok": False,
            "error": f"Desteklenmeyen en-boy oranı: {aspect_ratio}",
        }

    model = MODEL_MAP.get(model_id)
    if not model:
        return {"ok": False, "error": f"Geçersiz model: {model_id}"}

    provider = model["provider"]
    api_key: str | None = None
    if model["requires_key"]:
        api_key = vault.get_raw_key(provider)
        if not api_key:
            return {
                "ok": False,
                "error": f"Bu model için {provider.upper()} API anahtarı gerekli. Ayarlar sekmesinden ekleyebilirsiniz.",
            }

    width, height = ASPECT_RATIOS[aspect_ratio]
    start = time.perf_counter()

    try:
        if model_id == "pollinations":
            img_bytes, content_type = _call_pollinations(
                clean_prompt, width, height
            )
        elif model_id == "openai_dalle3":
            img_bytes, content_type = _call_openai_dalle3(
                clean_prompt, aspect_ratio, api_key or ""
            )
        elif model_id == "gemini_imagen":
            img_bytes, content_type = _call_gemini_imagen(
                clean_prompt, aspect_ratio, api_key or ""
            )
        elif model_id == "fal_flux":
            img_bytes, content_type = _call_fal_flux(
                clean_prompt, aspect_ratio, api_key or ""
            )
        elif model_id == "hf_flux":
            img_bytes, content_type = _call_hf_flux(
                clean_prompt, api_key or ""
            )
        else:
            return {"ok": False, "error": "Model henüz desteklenmiyor."}
    except requests.Timeout:
        return {
            "ok": False,
            "error": "İstek zaman aşımına uğradı (60s). Lütfen tekrar deneyin.",
        }
    except requests.ConnectionError:
        return {
            "ok": False,
            "error": "İnternet bağlantısı veya servis erişimi sağlanamadı.",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    if not img_bytes or len(img_bytes) < 64:
        return {
            "ok": False,
            "error": "Servisten geçerli bir görsel verisi alınamadı.",
        }

    ext, mime_type = _detect_image_format(img_bytes, content_type)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_hex = uuid.uuid4().hex[:4]
    filename = f"{timestamp}_{_slugify(clean_prompt)}_{short_hex}.{ext}"
    output_path = IMAGES_DIR / filename
    output_path.write_bytes(img_bytes)

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    b64_data = base64.b64encode(img_bytes).decode("ascii")

    return {
        "ok": True,
        "filename": filename,
        "rel_path": f"outputs/images/{filename}",
        "abs_path": str(output_path),
        "data_url": f"data:{mime_type};base64,{b64_data}",
        "width": width,
        "height": height,
        "aspect_ratio": aspect_ratio,
        "model": model_id,
        "model_label": model["label"],
        "elapsed_ms": elapsed_ms,
        "size_kb": round(len(img_bytes) / 1024, 1),
    }


def test_provider_connection(provider: str, vault: Vault) -> dict[str, Any]:
    """Run a lightweight auth check against the configured provider API."""
    provider = (provider or "").strip().lower()
    api_key = vault.get_raw_key(provider)
    if not api_key:
        return {"ok": False, "message": "API anahtarı kayıtlı değil."}

    try:
        if provider == "openai":
            resp = requests.get(
                "https://api.openai.com/v1/models",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "User-Agent": USER_AGENT,
                },
                timeout=TEST_TIMEOUT,
            )
            if resp.status_code == 200:
                return {"ok": True, "message": "Bağlantı başarılı (OpenAI aktif)."}
            return {
                "ok": False,
                "message": f"Doğrulama başarısız (HTTP {resp.status_code}).",
            }

        if provider == "gemini":
            resp = requests.get(
                f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}",
                headers={"User-Agent": USER_AGENT},
                timeout=TEST_TIMEOUT,
            )
            if resp.status_code == 200:
                return {"ok": True, "message": "Bağlantı başarılı (Gemini aktif)."}
            return {
                "ok": False,
                "message": f"Doğrulama başarısız (HTTP {resp.status_code}).",
            }

        if provider == "fal":
            resp = requests.get(
                "https://api.fal.ai/v1/models",
                headers={
                    "Authorization": f"Key {api_key}",
                    "User-Agent": USER_AGENT,
                },
                timeout=TEST_TIMEOUT,
            )
            if resp.status_code == 200:
                return {"ok": True, "message": "Bağlantı başarılı (Fal.ai aktif)."}
            if resp.status_code in (401, 403):
                return {"ok": False, "message": "Geçersiz Fal.ai API anahtarı."}
            return {
                "ok": False,
                "message": f"Beklenmeyen yanıt (HTTP {resp.status_code}).",
            }

        if provider == "huggingface":
            resp = requests.get(
                "https://huggingface.co/api/whoami-v2",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "User-Agent": USER_AGENT,
                },
                timeout=TEST_TIMEOUT,
            )
            if resp.status_code == 200:
                name = ""
                try:
                    name = resp.json().get("name", "")
                except ValueError:
                    pass
                suffix = f" ({name})" if name else ""
                return {"ok": True, "message": f"Bağlantı başarılı{suffix}."}
            return {
                "ok": False,
                "message": f"Doğrulama başarısız (HTTP {resp.status_code}).",
            }

        return {"ok": False, "message": f"Desteklenmeyen sağlayıcı: {provider}"}
    except requests.Timeout:
        return {"ok": False, "message": "Bağlantı zaman aşımına uğradı (10s)."}
    except requests.ConnectionError:
        return {"ok": False, "message": "Ağ bağlantısı kurulamadı."}
    except Exception as exc:
        return {"ok": False, "message": f"Test hatası: {exc}"}

"""Image generation backends and API connection testers for STUDIO-01."""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import os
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
DEFAULT_CF_PROXY_URL = os.environ.get(
    "STUDIO_CF_PROXY_URL",
    "https://studio01-free-proxy.yagizbek-ai.workers.dev",
).strip()
KLING_API_BASE = os.environ.get(
    "STUDIO_KLING_BASE_URL",
    "https://api-singapore.klingai.com",
).rstrip("/")


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def build_kling_auth_token(api_key: str) -> str:
    """Return Bearer token for Kling AI API.

    Supports both 'ACCESS_KEY:SECRET_KEY' (pure-stdlib HS256 JWT)
    and single unified API key strings.
    """
    cleaned = (api_key or "").strip()
    if ":" not in cleaned:
        return cleaned
    ak, sk = cleaned.split(":", 1)
    ak = ak.strip()
    sk = sk.strip()
    if not ak or not sk:
        return cleaned
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64url(
        json.dumps({"iss": ak, "exp": now + 1800, "nbf": now - 5}, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url(hmac.new(sk.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"

RESOLUTION_PRESETS: dict[str, dict[str, tuple[int, int]]] = {
    "low": {
        "1:1": (512, 512),
        "16:9": (640, 384),
        "9:16": (384, 640),
    },
    "medium": {
        "1:1": (768, 768),
        "16:9": (960, 544),
        "9:16": (544, 960),
    },
    "high": {
        "1:1": (1024, 1024),
        "16:9": (1280, 720),
        "9:16": (720, 1280),
    },
    "fhd": {
        "1:1": (1920, 1920),
        "16:9": (1920, 1080),
        "9:16": (1080, 1920),
    },
}

ASPECT_RATIOS: dict[str, tuple[int, int]] = RESOLUTION_PRESETS["high"]

MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "pollinations",
        "label": "Pollinations.ai — Flux (Ücretsiz)",
        "provider": None,
        "requires_key": False,
    },
    {
        "id": "cloudflare_flux",
        "label": "Cloudflare Workers AI — FLUX.1 Schnell (Ücretsiz · Filigransız)",
        "provider": "cloudflare",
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
        "label": "Google Gemini — 3.1 Flash Image (Nano Banana 2)",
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

STYLE_PRESETS: list[dict[str, str]] = [
    {"id": "none", "label": "Ham", "suffix": ""},
    {
        "id": "cinematic",
        "label": "Sinematik",
        "suffix": "cinematic film still, anamorphic lens, dramatic volumetric lighting, rich contrast, 35mm film texture",
    },
    {
        "id": "product",
        "label": "Ürün Stüdyo",
        "suffix": "commercial studio product photography, clean matte backdrop, crisp rim lighting, sharp macro focus",
    },
    {
        "id": "render3d",
        "label": "3D Render",
        "suffix": "high-end 3D studio render, softbox global illumination, subsurface scattering, clean industrial materials",
    },
    {
        "id": "architecture",
        "label": "Mimari",
        "suffix": "architectural photography, minimalist brutalist geometry, natural daylight, sharp perspective",
    },
    {
        "id": "analog",
        "label": "Analog Film",
        "suffix": "Kodak Portra 400 analog 35mm film photography, authentic organic grain, warm natural tones",
    },
    {
        "id": "anime",
        "label": "İllüstrasyon",
        "suffix": "refined editorial anime key visual, crisp linework, atmospheric cel lighting, rich color harmony",
    },
    {
        "id": "mono",
        "label": "Siyah-Beyaz",
        "suffix": "high-contrast monochrome Leica M11 photography, dramatic chiaroscuro lighting, deep blacks",
    },
    {
        "id": "ig_editorial",
        "label": "IG Estetik",
        "suffix": "editorial Instagram aesthetic photography, warm sunlit shadows, clean minimalist framing, authentic film tones",
    },
    {
        "id": "yt_click",
        "label": "YouTube Kapak",
        "suffix": "high-contrast YouTube thumbnail style, dramatic studio key light and rim glow, ultra-sharp focal subject, punchy vivid colors",
    },
]

STYLE_MAP: dict[str, dict[str, str]] = {s["id"]: s for s in STYLE_PRESETS}

PLATFORM_PRESETS: list[dict[str, Any]] = [
    {
        "id": "custom",
        "label": "Özel",
        "width": None,
        "height": None,
        "aspect_ratio": None,
        "req_size": None,
        "prompt_hint": "",
        "default_style": "",
    },
    {
        "id": "ig_post",
        "label": "IG Post (4:5)",
        "width": 1080,
        "height": 1350,
        "aspect_ratio": "1:1",
        "req_size": (768, 960),
        "prompt_hint": "balanced 4:5 vertical social media framing, centered clean focal subject",
        "default_style": "ig_editorial",
    },
    {
        "id": "ig_story",
        "label": "IG Story / Reels",
        "width": 1080,
        "height": 1920,
        "aspect_ratio": "9:16",
        "req_size": (720, 1280),
        "prompt_hint": "vertical 9:16 mobile-first framing with clean safe margin at top and bottom",
        "default_style": "ig_editorial",
    },
    {
        "id": "ig_square",
        "label": "IG Kare (1:1)",
        "width": 1080,
        "height": 1080,
        "aspect_ratio": "1:1",
        "req_size": (1024, 1024),
        "prompt_hint": "clean square social media composition",
        "default_style": "ig_editorial",
    },
    {
        "id": "yt_thumb",
        "label": "YouTube Kapak",
        "width": 1280,
        "height": 720,
        "aspect_ratio": "16:9",
        "req_size": (1280, 720),
        "prompt_hint": "high-impact YouTube thumbnail composition, expressive focal subject with clean negative space on one side for title text",
        "default_style": "yt_click",
    },
    {
        "id": "yt_banner",
        "label": "YouTube Banner",
        "width": 2560,
        "height": 1440,
        "aspect_ratio": "16:9",
        "req_size": (1280, 720),
        "prompt_hint": "wide panoramic channel banner composition with main visual elements safely centered horizontally",
        "default_style": "",
    },
    {
        "id": "phone_wall",
        "label": "Telefon Ekranı",
        "width": 1170,
        "height": 2532,
        "aspect_ratio": "9:16",
        "req_size": (576, 1248),
        "prompt_hint": "tall edge-to-edge smartphone wallpaper composition with clean upper space for lock-screen clock",
        "default_style": "",
    },
    {
        "id": "x_banner",
        "label": "X / LinkedIn Kapak",
        "width": 1500,
        "height": 500,
        "aspect_ratio": "16:9",
        "req_size": (1200, 400),
        "prompt_hint": "ultra-wide panoramic header banner composition, clean minimal framing",
        "default_style": "",
    },
]

PLATFORM_MAP: dict[str, dict[str, Any]] = {p["id"]: p for p in PLATFORM_PRESETS}


def get_platforms() -> list[dict[str, Any]]:
    """Return the built-in social media / platform preset catalog."""
    return [
        {
            "id": p["id"],
            "label": p["label"],
            "width": p["width"],
            "height": p["height"],
            "aspect_ratio": p["aspect_ratio"],
            "default_style": p["default_style"],
        }
        for p in PLATFORM_PRESETS
    ]


def get_styles() -> list[dict[str, str]]:
    """Return the built-in style preset catalog."""
    return [{"id": s["id"], "label": s["label"]} for s in STYLE_PRESETS]


def enhance_prompt(prompt: str, style_id: str, vault: Vault) -> dict[str, Any]:
    """Enhance a short prompt using the free Cloudflare Gemma 4 endpoint (with local fallback)."""
    clean = (prompt or "").strip()
    if not clean:
        return {"ok": False, "error": "Güçlendirmek için önce kısa bir prompt yazın."}

    style = STYLE_MAP.get(style_id or "none", STYLE_PRESETS[0])
    style_label = style["label"] if style["id"] != "none" else ""
    cf_raw = (vault.get_raw_key("cloudflare") or DEFAULT_CF_PROXY_URL).strip()

    if cf_raw.startswith(("http://", "https://")):
        proxy_url = cf_raw.rstrip("/")
        try:
            resp = requests.post(
                f"{proxy_url}/enhance",
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": USER_AGENT,
                },
                json={"prompt": clean, "style": style_label},
                timeout=25,
            )
            if resp.status_code == 200:
                enhanced = str(resp.json().get("enhanced") or "").strip()
                if enhanced:
                    return {"ok": True, "enhanced": enhanced, "source": "ai"}
        except Exception:
            pass

    # Clean local fallback if AI enhancer is offline or rate-limited
    detail = style["suffix"] or "natural studio lighting, balanced composition, sharp focus, rich surface detail"
    return {
        "ok": True,
        "enhanced": f"{clean}, {detail}",
        "source": "local",
    }

USER_AGENT = "STUDIO-01/0.1.0 (Local BYOK Desktop Studio)"
REQUEST_TIMEOUT = 60
TEST_TIMEOUT = 10
TRANSLATE_TIMEOUT = 8


class RateLimitError(RuntimeError):
    """Raised when an upstream free tier or API enforces a cooldown window."""

    def __init__(self, message: str, retry_after: int = 45, code: str = "HTTP_429") -> None:
        super().__init__(message)
        self.retry_after = max(1, int(retry_after))
        self.code = code


class APIError(RuntimeError):
    """Structured API error carrying a short machine-readable error code."""

    def __init__(self, message: str, code: str = "API_ERROR") -> None:
        super().__init__(message)
        self.code = code


def _classify_error_code(status_code: int, detail: str) -> str:
    lower = (detail or "").lower()
    if "3030" in lower or "flagged" in lower:
        return "CF_3030"
    if status_code:
        return f"HTTP_{status_code}"
    return "API_ERROR"


def translate_prompt_to_english(prompt: str) -> tuple[str, str, bool]:
    """Translate non-English prompts to English via Google Translate public endpoint.

    Returns (effective_prompt, detected_lang, was_translated).
    Fails open (returns original prompt) if translation fails or times out.
    """
    clean = (prompt or "").strip()
    if not clean:
        return "", "unknown", False

    try:
        resp = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={
                "client": "gtx",
                "sl": "auto",
                "tl": "en",
                "dt": "t",
                "q": clean,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=TRANSLATE_TIMEOUT,
        )
        if resp.status_code != 200:
            return clean, "unknown", False
        data = resp.json()
        if not isinstance(data, list) or not data or not isinstance(data[0], list):
            return clean, "unknown", False
        translated = "".join(
            str(part[0]) for part in data[0] if isinstance(part, list) and part and part[0]
        ).strip()
        detected_lang = str(data[2] if len(data) > 2 and data[2] else "unknown").lower()
        if not translated or detected_lang == "en" or translated.lower() == clean.lower():
            return clean, detected_lang or "en", False
        return translated, detected_lang, True
    except Exception:
        return clean, "unknown", False


def _parse_retry_after(resp: requests.Response, default: int = 45) -> int:
    header_val = (resp.headers.get("Retry-After") or "").strip()
    if header_val.isdigit():
        return max(1, min(120, int(header_val)))
    match = re.search(r"Retry after\s+(\d+)s", resp.text or "", flags=re.IGNORECASE)
    if match:
        return max(1, min(120, int(match.group(1))))
    return max(1, min(120, int(default)))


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


def _resize_image_exact(
    img_bytes: bytes,
    target_w: int,
    target_h: int,
    mime_type: str,
) -> tuple[bytes, str]:
    """Scale/crop image cleanly to exact target dimensions using Lanczos."""
    try:
        from PIL import Image, ImageFilter, ImageOps
    except ImportError:
        return img_bytes, mime_type

    with Image.open(io.BytesIO(img_bytes)) as im:
        has_alpha = im.mode in ("RGBA", "LA", "P")
        if has_alpha:
            im = im.convert("RGBA")
        else:
            im = im.convert("RGB")

        fitted = ImageOps.fit(
            im,
            (target_w, target_h),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
        # Subtle sharpen after upscaling to keep crisp studio edges
        if target_w > im.width or target_h > im.height:
            fitted = fitted.filter(
                ImageFilter.UnsharpMask(radius=1.0, percent=70, threshold=2)
            )

        buf = io.BytesIO()
        if mime_type == "image/png" or has_alpha:
            fitted.save(buf, format="PNG", optimize=True)
            return buf.getvalue(), "image/png"
        fitted.save(buf, format="JPEG", quality=94, subsampling=0)
        return buf.getvalue(), "image/jpeg"


def _resize_for_flux2_input(img_bytes: bytes) -> tuple[bytes, str]:
    """FLUX.2 Klein 4B requires input images <= 512x512."""
    from PIL import Image

    with Image.open(io.BytesIO(img_bytes)) as im:
        im = im.convert("RGB")
        im.thumbnail((512, 512), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=90)
        return buf.getvalue(), "image/jpeg"


def _decode_mask_data_url(mask_data_url: str) -> bytes | None:
    raw = (mask_data_url or "").strip()
    if not raw:
        return None
    if "," in raw:
        raw = raw.split(",", 1)[1]
    try:
        decoded = base64.b64decode(raw)
        return decoded if len(decoded) >= 32 else None
    except Exception:
        return None


def _describe_mask_region(mask_bytes: bytes) -> str:
    """Return a concise English spatial description of the painted mask bbox."""
    try:
        from PIL import Image

        with Image.open(io.BytesIO(mask_bytes)) as m:
            gray = m.convert("L")
            bbox = gray.point(lambda p: 255 if p > 30 else 0).getbbox()
            if not bbox:
                return ""
            w, h = gray.size
            cx = (bbox[0] + bbox[2]) / (2.0 * max(1, w))
            cy = (bbox[1] + bbox[3]) / (2.0 * max(1, h))
            vert = "upper" if cy < 0.36 else ("lower" if cy > 0.64 else "middle")
            horiz = "left" if cx < 0.36 else ("right" if cx > 0.64 else "center")
            if vert == "middle" and horiz == "center":
                return "center region"
            if vert == "middle":
                return f"{horiz} side"
            if horiz == "center":
                return f"{vert} area"
            return f"{vert}-{horiz} area"
    except Exception:
        return ""


def _make_openai_rgba_mask(mask_bytes: bytes, target_size: tuple[int, int]) -> bytes:
    """Convert white=edit/black=keep mask into OpenAI RGBA PNG (alpha=0 editable)."""
    from PIL import Image

    with Image.open(io.BytesIO(mask_bytes)) as m:
        gray = m.convert("L").resize(target_size, Image.Resampling.BILINEAR)
        alpha = gray.point(lambda p: 0 if p > 30 else 255)
        rgba = Image.new("RGBA", target_size, (0, 0, 0, 255))
        rgba.putalpha(alpha)
        buf = io.BytesIO()
        rgba.save(buf, format="PNG")
        return buf.getvalue()


def _composite_masked_edit(
    orig_bytes: bytes,
    edited_bytes: bytes,
    mask_bytes: bytes,
    mime_type: str,
) -> tuple[bytes, str]:
    """Blend edited pixels onto original strictly inside the painted mask (feathered)."""
    try:
        from PIL import Image, ImageFilter, ImageOps

        with Image.open(io.BytesIO(orig_bytes)) as orig_im, \
             Image.open(io.BytesIO(edited_bytes)) as edit_im, \
             Image.open(io.BytesIO(mask_bytes)) as mask_im:
            orig_rgb = orig_im.convert("RGB")
            edit_fit = ImageOps.fit(
                edit_im.convert("RGB"),
                orig_rgb.size,
                method=Image.Resampling.LANCZOS,
            )
            gray_mask = mask_im.convert("L").resize(orig_rgb.size, Image.Resampling.BILINEAR)
            binary_mask = gray_mask.point(lambda p: 255 if p > 25 else 0)
            feather = max(4, min(14, orig_rgb.width // 90))
            soft_mask = binary_mask.filter(ImageFilter.GaussianBlur(radius=feather))
            blended = Image.composite(edit_fit, orig_rgb, soft_mask)
            buf = io.BytesIO()
            if mime_type == "image/png":
                blended.save(buf, format="PNG", optimize=True)
                return buf.getvalue(), "image/png"
            blended.save(buf, format="JPEG", quality=94, subsampling=0)
            return buf.getvalue(), "image/jpeg"
    except Exception:
        return edited_bytes, mime_type


def apply_image_adjustments(
    path_str: str,
    brightness: float = 1.0,
    contrast: float = 1.0,
    saturation: float = 1.0,
    warmth: float = 0.0,
) -> dict[str, Any]:
    """Apply non-destructive exposure/color adjustments via Pillow and save a copy."""
    from PIL import Image, ImageEnhance

    try:
        orig_bytes, _ = _load_reference_image(path_str)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    def _clamp(v: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, float(v)))

    b = _clamp(brightness, 0.4, 1.8)
    c = _clamp(contrast, 0.4, 1.8)
    s = _clamp(saturation, 0.0, 2.0)
    w = _clamp(warmth, -1.0, 1.0)

    try:
        with Image.open(io.BytesIO(orig_bytes)) as im:
            img = im.convert("RGB")
            if abs(b - 1.0) > 0.005:
                img = ImageEnhance.Brightness(img).enhance(b)
            if abs(c - 1.0) > 0.005:
                img = ImageEnhance.Contrast(img).enhance(c)
            if abs(s - 1.0) > 0.005:
                img = ImageEnhance.Color(img).enhance(s)
            if abs(w) > 0.01:
                r, g, bl = img.split()
                r_shift = 1.0 + w * 0.16
                b_shift = 1.0 - w * 0.16
                r = r.point(lambda p: max(0, min(255, int(p * r_shift))))
                bl = bl.point(lambda p: max(0, min(255, int(p * b_shift))))
                img = Image.merge("RGB", (r, g, bl))

            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=94, subsampling=0)
            out_bytes = buf.getvalue()
            out_w, out_h = img.size
    except Exception as exc:
        return {"ok": False, "error": f"Düzenleme hatası: {exc}"}

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    stem = _slugify(Path(path_str).stem, max_len=24)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{stem}_adj_{uuid.uuid4().hex[:4]}.jpg"
    out_path = IMAGES_DIR / filename
    out_path.write_bytes(out_bytes)
    b64_data = base64.b64encode(out_bytes).decode("ascii")

    return {
        "ok": True,
        "filename": filename,
        "rel_path": f"outputs/images/{filename}",
        "abs_path": str(out_path),
        "data_url": f"data:image/jpeg;base64,{b64_data}",
        "width": out_w,
        "height": out_h,
        "model": "adjust",
        "model_label": "Pozlama & Renk",
        "elapsed_ms": 0,
        "size_kb": round(len(out_bytes) / 1024, 1),
        "edited": True,
        "masked": False,
        "translated": False,
    }


def _load_reference_image(path_str: str) -> tuple[bytes, str]:
    """Safely load a reference image from inside ./outputs/."""
    outputs_root = OUTPUTS_DIR.resolve()
    candidate = Path(path_str).resolve()
    try:
        candidate.relative_to(outputs_root)
    except ValueError as exc:
        raise ValueError("Referans görsel yalnızca outputs klasöründen seçilebilir.") from exc
    if not candidate.is_file():
        raise ValueError("Seçilen referans görsel bulunamadı.")
    raw = candidate.read_bytes()
    if len(raw) < 64:
        raise ValueError("Seçilen referans görsel geçersiz.")
    _, mime_type = _detect_image_format(raw)
    return raw, mime_type


def get_models(vault: Vault) -> list[dict[str, Any]]:
    """Return model catalog annotated with whether each model is enabled."""
    models: list[dict[str, Any]] = []
    for entry in MODEL_CATALOG:
        provider = entry["provider"]
        if entry["id"] == "cloudflare_flux":
            enabled = bool(DEFAULT_CF_PROXY_URL or vault.get_raw_key("cloudflare"))
        else:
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
        f"?width={width}&height={height}&model=flux&nologo=true&seed={seed}"
    )
    resp = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code == 503:
        wait = _parse_retry_after(resp, default=10)
        if wait <= 6:
            time.sleep(wait)
            resp = requests.get(
                url,
                headers={"User-Agent": USER_AGENT},
                timeout=REQUEST_TIMEOUT,
            )
        if resp.status_code == 503:
            wait = _parse_retry_after(resp, default=10)
            raise RateLimitError(
                f"Pollinations.ai ücretsiz sunucusu şu an yoğun. {wait} saniye sonra tekrar deneyin.",
                retry_after=wait,
                code="HTTP_503",
            )

    if resp.status_code in (402, 429):
        wait = _parse_retry_after(resp, default=45)
        raise RateLimitError(
            f"Pollinations.ai ücretsiz kullanım limiti doldu (ağ başına 45 saniyede 1 görsel). "
            f"{wait} saniye sonra tekrar deneyebilir veya Ayarlar sekmesinden API anahtarı ekleyebilirsiniz.",
            retry_after=wait,
            code=f"HTTP_{resp.status_code}",
        )

    if resp.status_code != 200:
        detail = _extract_error(resp)
        raise RuntimeError(f"Pollinations.ai HTTP {resp.status_code}: {detail}")

    content_type = resp.headers.get("Content-Type", "")
    if content_type and not content_type.lower().startswith("image/"):
        detail = _extract_error(resp)
        raise RuntimeError(f"Pollinations.ai geçersiz yanıt döndürdü: {detail}")

    return resp.content, content_type


def _parse_cloudflare_config(raw: str) -> tuple[str, str, str]:
    """Parse Cloudflare setting as either proxy URL or ACCOUNT_ID:API_TOKEN."""
    cleaned = (raw or "").strip()
    if cleaned.startswith(("http://", "https://")):
        return "proxy", cleaned.rstrip("/"), ""
    if ":" in cleaned:
        account_id, api_token = cleaned.split(":", 1)
        account_id = account_id.strip()
        api_token = api_token.strip()
        if account_id and api_token:
            return "direct", account_id, api_token
    raise ValueError(
        "Cloudflare ayarı 'https://...workers.dev' (Proxy URL) veya "
        "'ACCOUNT_ID:API_TOKEN' formatında olmalıdır."
    )


def _call_cloudflare_flux(
    prompt: str,
    resolution: str,
    raw_cred: str,
    width: int = 768,
    height: int = 768,
    ref_image: tuple[bytes, str] | None = None,
) -> tuple[bytes, str]:
    steps = {"low": 4, "medium": 6, "high": 8, "fhd": 8}.get(resolution, 6)
    mode, first, second = _parse_cloudflare_config(raw_cred)

    if ref_image is not None:
        small_bytes, small_mime = _resize_for_flux2_input(ref_image[0])
        ew = max(512, min(1024, round(width / 16) * 16))
        eh = max(512, min(1024, round(height / 16) * 16))

        if mode == "proxy":
            b64_in = base64.b64encode(small_bytes).decode("ascii")
            resp = requests.post(
                f"{first}/edit",
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": USER_AGENT,
                },
                json={
                    "prompt": prompt,
                    "image_base64": b64_in,
                    "mime_type": small_mime,
                    "width": ew,
                    "height": eh,
                },
                timeout=REQUEST_TIMEOUT,
            )
            if resp.status_code == 429:
                wait = _parse_retry_after(resp, default=60)
                raise RateLimitError(
                    _extract_error(resp)
                    or "Günlük ücretsiz Cloudflare görsel limitine ulaşıldı.",
                    retry_after=wait,
                    code="HTTP_429",
                )
            if resp.status_code != 200:
                detail = _extract_error(resp)
                code = _classify_error_code(resp.status_code, detail)
                try:
                    jcode = resp.json().get("error_code")
                    if jcode:
                        code = str(jcode)
                except ValueError:
                    pass
                raise APIError(detail, code=code)
            payload = resp.json()
            b64 = payload.get("image") if isinstance(payload, dict) else None
            if not b64:
                raise RuntimeError("Cloudflare düzenleme yanıtında görsel verisi bulunamadı.")
            return base64.b64decode(b64), str(payload.get("mime_type") or "image/jpeg")

        url = (
            f"https://api.cloudflare.com/client/v4/accounts/{first}"
            "/ai/run/@cf/black-forest-labs/flux-2-klein-4b"
        )
        resp = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {second}",
                "User-Agent": USER_AGENT,
            },
            data={"prompt": prompt, "width": str(ew), "height": str(eh)},
            files={"input_image_0": ("input.jpg", small_bytes, small_mime)},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 429:
            wait = _parse_retry_after(resp, default=60)
            raise RateLimitError(
                "Cloudflare Workers AI günlük ücretsiz kotası veya hız limiti doldu (HTTP 429).",
                retry_after=wait,
                code="HTTP_429",
            )
        if resp.status_code != 200:
            detail = _extract_cf_error(resp)
            raise APIError(detail, code=_classify_error_code(resp.status_code, detail))
        payload = resp.json()
        if not payload.get("success"):
            raise RuntimeError(f"Cloudflare hatası: {_extract_cf_error(resp)}")
        b64 = (payload.get("result") or {}).get("image")
        if not b64:
            raise RuntimeError("Cloudflare yanıtında görsel verisi bulunamadı.")
        return base64.b64decode(b64), "image/jpeg"

    if mode == "proxy":
        resp = requests.post(
            f"{first}/generate",
            headers={
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            json={"prompt": prompt, "steps": steps},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 429:
            wait = _parse_retry_after(resp, default=60)
            raise RateLimitError(
                _extract_error(resp)
                or "Günlük ücretsiz Cloudflare görsel limitine ulaşıldı.",
                retry_after=wait,
                code="HTTP_429",
            )
        if resp.status_code != 200:
            detail = _extract_error(resp)
            code = _classify_error_code(resp.status_code, detail)
            try:
                jcode = resp.json().get("error_code")
                if jcode:
                    code = str(jcode)
            except ValueError:
                pass
            raise APIError(detail, code=code)
        ct = (resp.headers.get("Content-Type") or "").lower()
        if ct.startswith("image/"):
            return resp.content, ct
        payload = resp.json()
        b64 = payload.get("image") if isinstance(payload, dict) else None
        if not b64:
            raise RuntimeError("Cloudflare Proxy yanıtında görsel verisi bulunamadı.")
        mime = str(payload.get("mime_type") or "image/jpeg")
        return base64.b64decode(b64), mime

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{first}"
        "/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )
    resp = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {second}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        json={"prompt": prompt, "steps": steps},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code == 429:
        wait = _parse_retry_after(resp, default=60)
        raise RateLimitError(
            "Cloudflare Workers AI günlük ücretsiz kotası veya hız limiti doldu (HTTP 429).",
            retry_after=wait,
        )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Cloudflare Workers AI HTTP {resp.status_code}: {_extract_cf_error(resp)}"
        )
    payload = resp.json()
    if not payload.get("success"):
        raise RuntimeError(f"Cloudflare hatası: {_extract_cf_error(resp)}")
    b64 = (payload.get("result") or {}).get("image")
    if not b64:
        raise RuntimeError("Cloudflare yanıtında görsel verisi bulunamadı.")
    return base64.b64decode(b64), "image/jpeg"


def _extract_cf_error(resp: requests.Response) -> str:
    try:
        data = resp.json()
        errors = data.get("errors") if isinstance(data, dict) else None
        if isinstance(errors, list) and errors:
            first = errors[0]
            if isinstance(first, dict) and first.get("message"):
                return str(first["message"])
            return str(first)
    except ValueError:
        pass
    return _extract_error(resp)


def _call_openai_dalle3(
    prompt: str,
    aspect_ratio: str,
    api_key: str,
    resolution: str = "medium",
    ref_image: tuple[bytes, str] | None = None,
    mask_bytes: bytes | None = None,
) -> tuple[bytes, str]:
    size_map = {
        "1:1": "1024x1024",
        "16:9": "1792x1024",
        "9:16": "1024x1792",
    }
    if ref_image is not None:
        ref_bytes, ref_mime = ref_image
        ext = "jpg" if ref_mime == "image/jpeg" else ("webp" if ref_mime == "image/webp" else "png")
        files_payload: dict[str, tuple[str, bytes, str]] = {
            "image": (f"input.{ext}", ref_bytes, ref_mime)
        }
        if mask_bytes:
            try:
                from PIL import Image

                with Image.open(io.BytesIO(ref_bytes)) as im:
                    rgba_mask = _make_openai_rgba_mask(mask_bytes, im.size)
                files_payload["mask"] = ("mask.png", rgba_mask, "image/png")
            except Exception:
                pass
        resp = requests.post(
            "https://api.openai.com/v1/images/edits",
            headers={
                "Authorization": f"Bearer {api_key}",
                "User-Agent": USER_AGENT,
            },
            data={
                "model": "gpt-image-1",
                "prompt": prompt,
                "n": "1",
            },
            files=files_payload,
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            detail = _extract_error(resp)
            raise RuntimeError(f"OpenAI düzenleme HTTP {resp.status_code}: {detail}")
        payload = resp.json()
        item = payload["data"][0]
        if item.get("b64_json"):
            return base64.b64decode(item["b64_json"]), "image/png"
        if item.get("url"):
            img_resp = requests.get(
                item["url"],
                headers={"User-Agent": USER_AGENT},
                timeout=REQUEST_TIMEOUT,
            )
            if img_resp.status_code != 200:
                raise RuntimeError(f"OpenAI görsel indirme hatası (HTTP {img_resp.status_code}).")
            return img_resp.content, img_resp.headers.get("Content-Type", "image/png")
        raise RuntimeError("OpenAI düzenleme yanıtında görsel verisi bulunamadı.")

    quality = "hd" if resolution == "high" else "standard"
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
            "quality": quality,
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
    prompt: str,
    aspect_ratio: str,
    api_key: str,
    resolution: str = "medium",
    ref_image: tuple[bytes, str] | None = None,
) -> tuple[bytes, str]:
    model_name = "gemini-3.1-flash-lite-image" if resolution == "low" else "gemini-3.1-flash-image"
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_name}:generateContent?key={api_key}"
    )
    parts_in: list[dict[str, Any]] = []
    if ref_image is not None:
        ref_bytes, ref_mime = ref_image
        parts_in.append(
            {
                "inlineData": {
                    "mimeType": ref_mime,
                    "data": base64.b64encode(ref_bytes).decode("ascii"),
                }
            }
        )
    parts_in.append({"text": prompt})

    resp = requests.post(
        url,
        headers={
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        json={
            "contents": [{"parts": parts_in}],
            "generationConfig": {
                "responseModalities": ["IMAGE"],
                "imageConfig": {"aspectRatio": aspect_ratio},
            },
        },
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code == 429:
        raise RuntimeError(
            "Gemini görsel üretim kotası doldu veya ücretsiz katmanda kapalı (HTTP 429). "
            "Google AI Studio'da faturalandırma (billing) etkinleştirmeniz gerekir."
        )
    if resp.status_code != 200:
        detail = _extract_error(resp)
        raise RuntimeError(f"Gemini HTTP {resp.status_code}: {detail}")

    payload = resp.json()
    candidates = payload.get("candidates") or []
    parts = (
        candidates[0].get("content", {}).get("parts", [])
        if candidates and isinstance(candidates[0], dict)
        else []
    )
    for part in parts:
        inline = part.get("inlineData") if isinstance(part, dict) else None
        if inline and inline.get("data"):
            mime = inline.get("mimeType", "image/png")
            return base64.b64decode(inline["data"]), mime

    raise RuntimeError("Gemini yanıtında görsel verisi bulunamadı.")


def _call_fal_flux(
    prompt: str,
    aspect_ratio: str,
    api_key: str,
    width: int = 1024,
    height: int = 1024,
    ref_image: tuple[bytes, str] | None = None,
) -> tuple[bytes, str]:
    if ref_image is not None:
        ref_bytes, ref_mime = ref_image
        data_url = f"data:{ref_mime};base64,{base64.b64encode(ref_bytes).decode('ascii')}"
        endpoint = "https://fal.run/fal-ai/flux/dev/image-to-image"
        body: dict[str, Any] = {
            "image_url": data_url,
            "prompt": prompt,
            "strength": 0.72,
            "image_size": {"width": width, "height": height},
            "num_images": 1,
        }
    else:
        endpoint = "https://fal.run/fal-ai/flux/schnell"
        body = {
            "prompt": prompt,
            "image_size": {"width": width, "height": height},
            "num_images": 1,
        }

    resp = requests.post(
        endpoint,
        headers={
            "Authorization": f"Key {api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        json=body,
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


def _call_hf_flux(
    prompt: str,
    api_key: str,
    width: int = 1024,
    height: int = 1024,
) -> tuple[bytes, str]:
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
        json={"inputs": prompt, "parameters": {"width": width, "height": height}},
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
    auto_translate: bool = True,
    resolution: str = "medium",
    reference_image_path: str = "",
    style_id: str = "none",
    mask_data_url: str = "",
    platform_id: str = "custom",
) -> dict[str, Any]:
    """Generate or edit an image via the selected model and save it to ./outputs/images/."""
    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        return {"ok": False, "error": "Lütfen bir prompt girin."}

    platform = PLATFORM_MAP.get(platform_id or "custom", PLATFORM_MAP["custom"])
    res_key = resolution if resolution in RESOLUTION_PRESETS else "medium"
    ratio_table = RESOLUTION_PRESETS[res_key]
    if aspect_ratio not in ratio_table:
        return {
            "ok": False,
            "error": f"Desteklenmeyen en-boy oranı: {aspect_ratio}",
        }

    model = MODEL_MAP.get(model_id)
    if not model:
        return {"ok": False, "error": f"Geçersiz model: {model_id}"}

    provider = model["provider"]
    api_key: str | None = None
    if model_id == "cloudflare_flux":
        api_key = vault.get_raw_key("cloudflare") or DEFAULT_CF_PROXY_URL
        if not api_key:
            return {
                "ok": False,
                "error": "Cloudflare Workers AI için Ayarlar sekmesinden Proxy URL ('https://...workers.dev') veya 'ACCOUNT_ID:API_TOKEN' girin. Hazır worker dosyaları cloudflare-worker/ klasöründedir.",
            }
    elif model["requires_key"]:
        api_key = vault.get_raw_key(provider)
        if not api_key:
            return {
                "ok": False,
                "error": f"Bu model için {provider.upper()} API anahtarı gerekli. Ayarlar sekmesinden ekleyebilirsiniz.",
            }

    ref_image: tuple[bytes, str] | None = None
    mask_bytes: bytes | None = None
    if reference_image_path:
        try:
            ref_image = _load_reference_image(reference_image_path)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

        if model_id == "pollinations":
            return {
                "ok": False,
                "error": "Ücretsiz Pollinations servisi yerel görsel yükleyerek düzenlemeyi desteklemiyor. Ücretsiz düzenleme için Cloudflare Workers AI veya Ayarlar'dan Gemini / OpenAI / Fal.ai seçebilirsiniz.",
            }
        if model_id == "hf_flux":
            return {
                "ok": False,
                "error": "HuggingFace FLUX.1 Schnell bu sürümde görsel düzenlemeyi desteklemiyor. Ücretsiz Cloudflare Workers AI veya Gemini / OpenAI / Fal.ai seçebilirsiniz.",
            }
        mask_bytes = _decode_mask_data_url(mask_data_url)

    if platform["id"] != "custom":
        width = int(platform["width"])
        height = int(platform["height"])
        effective_aspect = str(platform["aspect_ratio"])
        req_width, req_height = platform["req_size"]
        need_exact_resize = True
    else:
        width, height = ratio_table[aspect_ratio]
        effective_aspect = aspect_ratio
        # Keep API request within native model dimensions for fhd (upscale locally to exact 1080p)
        req_width, req_height = (
            RESOLUTION_PRESETS["high"][aspect_ratio]
            if res_key == "fhd"
            else (width, height)
        )
        need_exact_resize = res_key == "fhd"
    start = time.perf_counter()

    effective_prompt = clean_prompt
    detected_lang = "unknown"
    was_translated = False
    if auto_translate:
        effective_prompt, detected_lang, was_translated = translate_prompt_to_english(
            clean_prompt
        )

    style_key = style_id if style_id in STYLE_MAP else "none"
    style_suffix = STYLE_MAP[style_key]["suffix"]
    if style_suffix:
        effective_prompt = f"{effective_prompt}, {style_suffix}"

    if platform["id"] != "custom" and platform["prompt_hint"] and not mask_bytes:
        effective_prompt = f"{effective_prompt}, {platform['prompt_hint']}"

    if mask_bytes and ref_image is not None and model_id != "openai_dalle3":
        region = _describe_mask_region(mask_bytes)
        where = f" in the {region}" if region else ""
        effective_prompt = (
            f"Keep every other part, object, lighting, and background of image 0 completely identical and untouched. "
            f"Modify ONLY the selected area{where}: {effective_prompt}"
        )

    try:
        if model_id == "pollinations":
            img_bytes, content_type = _call_pollinations(
                effective_prompt, req_width, req_height
            )
        elif model_id == "cloudflare_flux":
            img_bytes, content_type = _call_cloudflare_flux(
                effective_prompt,
                res_key,
                api_key or "",
                width=req_width,
                height=req_height,
                ref_image=ref_image,
            )
        elif model_id == "openai_dalle3":
            img_bytes, content_type = _call_openai_dalle3(
                effective_prompt,
                effective_aspect,
                api_key or "",
                resolution=res_key,
                ref_image=ref_image,
                mask_bytes=mask_bytes,
            )
        elif model_id == "gemini_imagen":
            img_bytes, content_type = _call_gemini_imagen(
                effective_prompt,
                effective_aspect,
                api_key or "",
                resolution=res_key,
                ref_image=ref_image,
            )
        elif model_id == "fal_flux":
            img_bytes, content_type = _call_fal_flux(
                effective_prompt,
                effective_aspect,
                api_key or "",
                width=req_width,
                height=req_height,
                ref_image=ref_image,
            )
        elif model_id == "hf_flux":
            img_bytes, content_type = _call_hf_flux(
                effective_prompt,
                api_key or "",
                width=req_width,
                height=req_height,
            )
        else:
            return {"ok": False, "error": "Model henüz desteklenmiyor."}
    except RateLimitError as exc:
        return {
            "ok": False,
            "error": str(exc),
            "error_code": exc.code,
            "retry_after": exc.retry_after,
        }
    except APIError as exc:
        return {
            "ok": False,
            "error": str(exc),
            "error_code": exc.code,
        }
    except requests.Timeout:
        return {
            "ok": False,
            "error": "İstek zaman aşımına uğradı (60s). Lütfen tekrar deneyin.",
            "error_code": "TIMEOUT",
        }
    except requests.ConnectionError:
        return {
            "ok": False,
            "error": "İnternet bağlantısı veya servis erişimi sağlanamadı.",
            "error_code": "NETWORK",
        }
    except Exception as exc:
        msg = str(exc)
        return {
            "ok": False,
            "error": msg,
            "error_code": _classify_error_code(0, msg),
        }

    if not img_bytes or len(img_bytes) < 64:
        return {
            "ok": False,
            "error": "Servisten geçerli bir görsel verisi alınamadı.",
        }

    ext, mime_type = _detect_image_format(img_bytes, content_type)
    if mask_bytes and ref_image is not None:
        img_bytes, mime_type = _composite_masked_edit(
            ref_image[0], img_bytes, mask_bytes, mime_type
        )
        ext, mime_type = _detect_image_format(img_bytes, mime_type)

    if need_exact_resize:
        img_bytes, mime_type = _resize_image_exact(img_bytes, width, height, mime_type)
        ext, mime_type = _detect_image_format(img_bytes, mime_type)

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
        "resolution": res_key,
        "platform": platform["id"],
        "platform_label": platform["label"],
        "style": style_key,
        "edited": ref_image is not None,
        "masked": mask_bytes is not None,
        "model": model_id,
        "model_label": model["label"],
        "elapsed_ms": elapsed_ms,
        "size_kb": round(len(img_bytes) / 1024, 1),
        "original_prompt": clean_prompt,
        "used_prompt": effective_prompt,
        "translated": was_translated,
        "detected_lang": detected_lang,
    }


def test_provider_connection(provider: str, vault: Vault) -> dict[str, Any]:
    """Run a lightweight auth check against the configured provider API."""
    provider = (provider or "").strip().lower()
    api_key = vault.get_raw_key(provider)
    if provider == "cloudflare" and not api_key:
        api_key = DEFAULT_CF_PROXY_URL
    if not api_key:
        return {"ok": False, "message": "API anahtarı kayıtlı değil."}

    try:
        if provider == "cloudflare":
            try:
                mode, first, second = _parse_cloudflare_config(api_key)
            except ValueError as exc:
                return {"ok": False, "message": str(exc)}
            if mode == "proxy":
                resp = requests.get(
                    f"{first}/health",
                    headers={"User-Agent": USER_AGENT},
                    timeout=TEST_TIMEOUT,
                )
                if resp.status_code == 200:
                    try:
                        if resp.json().get("ok"):
                            return {
                                "ok": True,
                                "message": "Bağlantı başarılı (Cloudflare Proxy aktif).",
                            }
                    except ValueError:
                        pass
                return {
                    "ok": False,
                    "message": f"Proxy doğrulanamadı (HTTP {resp.status_code}).",
                }
            resp = requests.get(
                "https://api.cloudflare.com/client/v4/user/tokens/verify",
                headers={
                    "Authorization": f"Bearer {second}",
                    "User-Agent": USER_AGENT,
                },
                timeout=TEST_TIMEOUT,
            )
            if resp.status_code == 200:
                try:
                    if resp.json().get("success"):
                        return {
                            "ok": True,
                            "message": "Bağlantı başarılı (Cloudflare Workers AI aktif).",
                        }
                except ValueError:
                    pass
            return {
                "ok": False,
                "message": f"Doğrulama başarısız (HTTP {resp.status_code}).",
            }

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

        if provider == "kling":
            token = build_kling_auth_token(api_key)
            bases = [KLING_API_BASE]
            if KLING_API_BASE != "https://api.klingai.com":
                bases.append("https://api.klingai.com")
            last_err = ""
            for idx, base_url in enumerate(bases):
                try:
                    resp = requests.get(
                        f"{base_url}/v1/videos/text2video",
                        params={"pageNum": 1, "pageSize": 1},
                        headers={
                            "Authorization": f"Bearer {token}",
                            "User-Agent": USER_AGENT,
                        },
                        timeout=TEST_TIMEOUT,
                    )
                except requests.ConnectionError as exc:
                    last_err = str(exc)
                    if idx + 1 < len(bases):
                        continue
                    raise
                code = None
                msg = ""
                try:
                    data = resp.json()
                    if isinstance(data, dict):
                        code = data.get("code")
                        msg = str(data.get("message") or "")
                except ValueError:
                    msg = resp.text[:160]
                lower_msg = msg.lower()
                if resp.status_code == 200 and code == 0:
                    return {"ok": True, "message": "Bağlantı başarılı (Kling AI doğrudan API aktif)."}
                if code in (1100, 1101, 1102) or "balance" in lower_msg or "resource pack" in lower_msg:
                    return {
                        "ok": True,
                        "message": "Anahtar doğrulandı ancak Kling API kredisi (Resource Pack) boş görünüyor.",
                    }
                if (resp.status_code in (401, 403) or code in (1000, 1001, 1002, 1003, 1004)) and idx + 1 < len(bases):
                    last_err = msg
                    continue
                if resp.status_code in (401, 403) or code in (1000, 1001, 1002, 1003, 1004):
                    return {
                        "ok": False,
                        "message": "Geçersiz Kling AI anahtarı. Access Key + Secret Key varsa 'ACCESS_KEY:SECRET_KEY' formatında girin.",
                    }
                return {
                    "ok": False,
                    "message": f"Doğrulama başarısız (HTTP {resp.status_code}): {msg or last_err}",
                }
            return {
                "ok": False,
                "message": f"Kling AI bağlantısı kurulamadı: {last_err}",
            }

        if provider == "runway":
            resp = requests.get(
                "https://api.dev.runwayml.com/v1/organization",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "X-Runway-Version": "2024-11-06",
                    "User-Agent": USER_AGENT,
                },
                timeout=TEST_TIMEOUT,
            )
            if resp.status_code == 200:
                return {"ok": True, "message": "Bağlantı başarılı (Runway Gen-4 aktif)."}
            if resp.status_code in (401, 403):
                return {"ok": False, "message": "Geçersiz Runway API anahtarı."}
            return {
                "ok": False,
                "message": f"Doğrulama başarısız (HTTP {resp.status_code}).",
            }

        if provider == "replicate":
            resp = requests.get(
                "https://api.replicate.com/v1/account",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "User-Agent": USER_AGENT,
                },
                timeout=TEST_TIMEOUT,
            )
            if resp.status_code == 200:
                name = ""
                try:
                    name = resp.json().get("username", "")
                except ValueError:
                    pass
                suffix = f" ({name})" if name else ""
                return {"ok": True, "message": f"Bağlantı başarılı{suffix} (Replicate aktif)."}
            if resp.status_code in (401, 403):
                return {"ok": False, "message": "Geçersiz Replicate API anahtarı."}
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

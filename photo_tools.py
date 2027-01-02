"""Advanced photo tools: 4x batch variations, RMBG, 2x/4x upscale, outpainting, pose map."""

from __future__ import annotations

import base64
import collections
import io
import json
import math
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from generators import (
    APIError,
    IMAGES_DIR,
    OUTPUTS_DIR,
    USER_AGENT,
    _load_reference_image,
    _slugify,
    generate_image,
    is_personal_cloudflare,
)
from usage_tracker import PROJECTS_ROOT, check_cf_free_photo_limit, record_usage
from vault import Vault


_DIVERSITY_SUFFIXES = (
    "",
    ", alternative dynamic camera angle, crisp depth of field",
    ", subtle warm rim lighting variation, rich contrast",
    ", wider editorial framing, refined atmospheric detail",
)

_EDIT_CAPABLE_MODELS = {"cloudflare_flux", "gemini_nb3", "gemini_nb21", "openai_gpt_image", "openai_gpt_image_fast"}


def _resolve_output_image(path_str: str) -> tuple[Path, bytes, str]:
    """Validate an image path inside ./outputs/ and return (path, raw_bytes, mime_type)."""
    raw_bytes, mime_type = _load_reference_image(path_str)
    src = Path(path_str).resolve()
    return src, raw_bytes, mime_type


def _save_png_result(
    im: Image.Image,
    stem: str,
    tag: str,
    model_id: str,
    model_label: str,
    elapsed_ms: int,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{ts}_{tag}_{_slugify(stem, max_len=24)}_{uuid.uuid4().hex[:4]}.png"
    dest = IMAGES_DIR / filename
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    raw = buf.getvalue()
    dest.write_bytes(raw)
    b64 = base64.b64encode(raw).decode("ascii")
    res: dict[str, Any] = {
        "ok": True,
        "filename": filename,
        "rel_path": f"outputs/images/{filename}",
        "abs_path": str(dest),
        "data_url": f"data:image/png;base64,{b64}",
        "width": im.width,
        "height": im.height,
        "model": model_id,
        "model_label": model_label,
        "elapsed_ms": elapsed_ms,
        "size_kb": round(len(raw) / 1024, 1),
        "edited": True,
        "masked": False,
        "translated": False,
    }
    if extra:
        res.update(extra)
    return res


def _gradio_headers(hf_token: str) -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"
    return headers


def _gradio_upload_bytes(space_url: str, raw_bytes: bytes, filename: str, mime: str, hf_token: str) -> dict[str, Any]:
    resp = requests.post(
        f"{space_url}/gradio_api/upload",
        headers=_gradio_headers(hf_token),
        files={"files": (filename, raw_bytes, mime)},
        timeout=60,
    )
    if resp.status_code != 200:
        raise APIError(f"Gradio yükleme hatası (HTTP {resp.status_code}).", code="HF_SPACE_ERROR")
    arr = resp.json()
    if not isinstance(arr, list) or not arr:
        raise APIError("Gradio dosya yolu döndürmedi.", code="HF_SPACE_ERROR")
    return {
        "path": arr[0],
        "meta": {"_type": "gradio.FileData"},
    }


def _gradio_call_sse(
    space_url: str,
    endpoint: str,
    data: list[Any],
    hf_token: str,
    timeout_s: int = 120,
) -> list[Any]:
    ep = endpoint.lstrip("/")
    headers = _gradio_headers(hf_token)
    call_resp = requests.post(
        f"{space_url}/gradio_api/call/{ep}",
        headers={**headers, "Content-Type": "application/json"},
        json={"data": data},
        timeout=45,
    )
    if call_resp.status_code != 200:
        raise APIError(f"HF Space çağrı hatası (HTTP {call_resp.status_code}).", code="HF_SPACE_ERROR")
    event_id = (call_resp.json() or {}).get("event_id")
    if not event_id:
        raise APIError("HF Space event_id döndürmedi.", code="HF_SPACE_ERROR")

    sse_resp = requests.get(
        f"{space_url}/gradio_api/call/{ep}/{event_id}",
        headers={**headers, "Accept": "text/event-stream"},
        stream=True,
        timeout=timeout_s,
    )
    if sse_resp.status_code != 200:
        raise APIError(f"HF Space akış hatası (HTTP {sse_resp.status_code}).", code="HF_SPACE_ERROR")

    cur_event = ""
    for raw_line in sse_resp.iter_lines(decode_unicode=True):
        if not raw_line:
            continue
        if raw_line.startswith("event:"):
            cur_event = raw_line.split(":", 1)[1].strip()
        elif raw_line.startswith("data:"):
            payload = raw_line.split(":", 1)[1].strip()
            if cur_event == "error":
                raise APIError("HuggingFace ZeroGPU kotası geçici olarak dolu.", code="HF_ZEROGPU_LIMIT")
            if cur_event == "complete":
                parsed = json.loads(payload)
                if isinstance(parsed, list):
                    return parsed
                raise APIError("HF Space boş çıktı döndürdü.", code="HF_SPACE_ERROR")
    raise APIError("HF Space yanıt vermeden kapandı.", code="HF_SPACE_ERROR")


def _extract_gradio_file_url(space_url: str, obj: Any) -> str:
    if isinstance(obj, dict):
        if obj.get("url"):
            return str(obj["url"])
        if obj.get("path"):
            return f"{space_url}/gradio_api/file={obj['path']}"
    if isinstance(obj, list):
        for item in reversed(obj):
            u = _extract_gradio_file_url(space_url, item)
            if u:
                return u
    return ""


def _download_bytes(url: str, hf_token: str) -> bytes:
    resp = requests.get(url, headers=_gradio_headers(hf_token), timeout=90)
    if resp.status_code != 200 or len(resp.content) < 64:
        raise APIError(f"Çıktı dosyası indirilemedi (HTTP {resp.status_code}).", code="HF_SPACE_ERROR")
    return resp.content


def _local_remove_background(im: Image.Image) -> Image.Image:
    """Offline border-connected smart background removal with feathered alpha matte."""
    work = im.convert("RGBA")
    w, h = work.size
    # Work at <= 640px for fast flood-fill, then upscale mask sharply back.
    max_side = 640
    scale = min(1.0, max_side / max(w, h))
    sw = max(16, int(round(w * scale)))
    sh = max(16, int(round(h * scale)))
    small = work.convert("RGB").resize((sw, sh), Image.Resampling.BILINEAR)
    px = small.load()

    # Sample border colors to detect dominant background tones.
    samples: list[tuple[int, int, int]] = []
    step_x = max(1, sw // 24)
    step_y = max(1, sh // 24)
    for x in range(0, sw, step_x):
        samples.append(px[x, 0])
        samples.append(px[x, sh - 1])
    for y in range(0, sh, step_y):
        samples.append(px[0, y])
        samples.append(px[sw - 1, y])

    # Cluster samples into 4 coarse reference buckets using simple quantization.
    clusters: dict[tuple[int, int, int], list[tuple[int, int, int]]] = {}
    for r, g, b in samples:
        key = (r // 32, g // 32, b // 32)
        clusters.setdefault(key, []).append((r, g, b))
    top_buckets = sorted(clusters.values(), key=len, reverse=True)[:4]
    refs: list[tuple[float, float, float]] = []
    for bucket in top_buckets:
        n = len(bucket)
        refs.append(
            (
                sum(c[0] for c in bucket) / n,
                sum(c[1] for c in bucket) / n,
                sum(c[2] for c in bucket) / n,
            )
        )

    def _dist_min(c: tuple[int, int, int]) -> float:
        r, g, b = c
        best = 9999.0
        for rr, rg, rb in refs:
            d = math.sqrt((r - rr) ** 2 + (g - rg) ** 2 + (b - rb) ** 2)
            if d < best:
                best = d
        return best

    # Adaptive tolerance from border spread (conservative to preserve foreground).
    border_dists = sorted(_dist_min(s) for s in samples)
    spread = border_dists[int(len(border_dists) * 0.8)] if border_dists else 20.0
    tol = max(28.0, min(62.0, spread + 24.0))

    visited = bytearray(sw * sh)
    bg = bytearray(sw * sh)
    q: collections.deque[tuple[int, int]] = collections.deque()

    for x in range(sw):
        for y in (0, sh - 1):
            idx = y * sw + x
            if not visited[idx] and _dist_min(px[x, y]) <= tol:
                visited[idx] = 1
                bg[idx] = 1
                q.append((x, y))
    for y in range(sh):
        for x in (0, sw - 1):
            idx = y * sw + x
            if not visited[idx] and _dist_min(px[x, y]) <= tol:
                visited[idx] = 1
                bg[idx] = 1
                q.append((x, y))

    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < sw and 0 <= ny < sh:
                idx = ny * sw + nx
                if not visited[idx]:
                    visited[idx] = 1
                    if _dist_min(px[nx, ny]) <= tol:
                        bg[idx] = 1
                        q.append((nx, ny))

    mask_small = Image.new("L", (sw, sh), 255)
    mpx = mask_small.load()
    for y in range(sh):
        row = y * sw
        for x in range(sw):
            if bg[row + x]:
                mpx[x, y] = 0

    mask_full = mask_small.resize((w, h), Image.Resampling.BILINEAR)
    mask_full = mask_full.filter(ImageFilter.GaussianBlur(radius=1.2))
    out = work.copy()
    out.putalpha(mask_full)
    return out


def _defringe_alpha(im: Image.Image) -> Image.Image:
    """Clean faint semi-transparent halo specks around cutout edges."""
    rgba = im.convert("RGBA")
    r, g, b, a = rgba.split()
    a_clean = a.point(lambda p: 0 if p < 14 else (255 if p > 242 else p))
    return Image.merge("RGBA", (r, g, b, a_clean))


def _prep_rmbg_input_bytes(raw_bytes: bytes) -> bytes:
    """Flatten already-transparent inputs onto neutral mid-gray before re-running AI RMBG."""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                rgba = im.convert("RGBA")
                alpha_min, _ = rgba.getextrema()[3]
                if alpha_min < 250:
                    bg = Image.new("RGB", rgba.size, (128, 128, 128))
                    bg.paste(rgba.convert("RGB"), mask=rgba.split()[3])
                    buf = io.BytesIO()
                    bg.save(buf, format="PNG")
                    return buf.getvalue()
    except Exception:
        pass
    return raw_bytes


def remove_background(
    path_str: str,
    vault: Vault | None = None,
    *,
    prefer_ai: bool = True,
) -> dict[str, Any]:
    """Remove image background via HF RMBG Spaces (BRIA 1.4 CPU first) with offline fallback."""
    t0 = time.perf_counter()
    try:
        src, raw_bytes, _ = _resolve_output_image(path_str)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    v = vault or Vault()
    hf_token = v.get_raw_key("huggingface")
    ai_input = _prep_rmbg_input_bytes(raw_bytes)
    engine_used = "local_alpha"
    notice = ""

    if prefer_ai:
        from hf_registry import get_space_host

        if hf_token:
            space_order = (
                (get_space_host("rmbg_20"), "/image", "bria20"),
                (get_space_host("rmbg_14"), "/run", "bria14"),
                (get_space_host("rmbg_notlain"), "/png", "notlain"),
            )
        else:
            # BRIA 1.4 runs on CPU without ZeroGPU quota exhaustion.
            space_order = (
                (get_space_host("rmbg_14"), "/run", "bria14"),
                (get_space_host("rmbg_notlain"), "/png", "notlain"),
            )
        for space_url, endpoint, kind in space_order:
            try:
                fobj = _gradio_upload_bytes(space_url, ai_input, src.name, "image/png", hf_token)
                outputs = _gradio_call_sse(space_url, endpoint, [fobj], hf_token, timeout_s=90)
                file_url = _extract_gradio_file_url(space_url, outputs)
                if not file_url:
                    continue
                out_bytes = _download_bytes(file_url, hf_token)
                with Image.open(io.BytesIO(out_bytes)) as ai_im:
                    rgba = _defringe_alpha(ai_im)
                engine_used = f"ai_{kind}"
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                try:
                    record_usage("huggingface", "rmbg_ai", "remove_bg")
                except Exception:
                    pass
                return _save_png_result(
                    rgba,
                    src.stem,
                    "nobg",
                    engine_used,
                    f"Arka Plan Silindi ({'BRIA 2.0' if kind == 'bria20' else 'BRIA 1.4' if kind == 'bria14' else 'AI RMBG'})",
                    elapsed_ms,
                    {"engine_used": engine_used, "has_alpha": True},
                )
            except Exception:
                continue
        notice = "AI RMBG kotası yoğun olduğundan çevrimdışı akıllı kenar silici kullanıldı."

    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            rgba = _defringe_alpha(_local_remove_background(im))
    except Exception as exc:
        return {"ok": False, "error": f"Arka plan silinemedi: {exc}"}

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    try:
        record_usage("local", "local_rmbg", "remove_bg")
    except Exception:
        pass
    extra: dict[str, Any] = {"engine_used": engine_used, "has_alpha": True}
    if notice:
        extra["notice"] = notice
    return _save_png_result(
        rgba,
        src.stem,
        "nobg",
        engine_used,
        "Arka Plan Silindi (Yerel)",
        elapsed_ms,
        extra,
    )


def apply_background_color(path_str: str, bg_mode: str = "white") -> dict[str, Any]:
    """Composite a transparent RGBA image onto a clean studio backdrop color or gradient."""
    t0 = time.perf_counter()
    try:
        src, raw_bytes, _ = _resolve_output_image(path_str)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    mode = (bg_mode or "white").strip().lower()
    solid_map = {
        "white": (255, 255, 255),
        "soft_gray": (230, 232, 236),
        "dark": (22, 23, 25),
        "green": (0, 177, 64),
    }
    labels = {
        "white": "Beyaz Arka Plan",
        "soft_gray": "Açık Gri Stüdyo",
        "dark": "Koyu Arka Plan",
        "studio_grad": "Stüdyo Gradyan",
        "green": "Yeşil Perde",
    }

    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            rgba = im.convert("RGBA")
            w, h = rgba.size
            if mode == "studio_grad":
                # Fast radial studio vignette using small gradient grid scaled cleanly.
                gw, gh = 64, 64
                grad = Image.new("RGB", (gw, gh))
                gpx = grad.load()
                cx, cy = (gw - 1) / 2.0, (gh - 1) / 2.0
                max_d = math.sqrt(cx * cx + cy * cy) or 1.0
                for y in range(gh):
                    for x in range(gw):
                        t = min(1.0, math.sqrt((x - cx) ** 2 + (y - cy) ** 2) / max_d)
                        r = int(round(46 * (1 - t) + 18 * t))
                        g = int(round(49 * (1 - t) + 19 * t))
                        b = int(round(56 * (1 - t) + 22 * t))
                        gpx[x, y] = (r, g, b)
                bg = grad.resize((w, h), Image.Resampling.BICUBIC)
            else:
                bg = Image.new("RGB", (w, h), solid_map.get(mode, (255, 255, 255)))
            bg.paste(rgba.convert("RGB"), mask=rgba.split()[3])
    except Exception as exc:
        return {"ok": False, "error": f"Arka plan uygulanamadı: {exc}"}

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return _save_png_result(
        bg,
        src.stem,
        f"bg_{mode}",
        f"bg_{mode}",
        labels.get(mode, "Arka Plan Uygulandı"),
        elapsed_ms,
        {"has_alpha": False},
    )


def _studio_upscale_image(im: Image.Image, scale: int) -> Image.Image:
    """Progressive Lanczos super-resolution with subtle micro-contrast and edge sharpening."""
    has_alpha = im.mode == "RGBA"
    work = im.convert("RGBA" if has_alpha else "RGB")
    target_w = min(4096, int(round(work.width * scale)))
    target_h = min(4096, int(round(work.height * scale)))
    if target_w == 4096 and work.width >= work.height:
        target_h = max(64, int(round(work.height * (4096 / work.width))))
    elif target_h == 4096 and work.height > work.width:
        target_w = max(64, int(round(work.width * (4096 / work.height))))

    cur = work
    while cur.width * 2 < target_w and cur.height * 2 < target_h:
        cur = cur.resize((cur.width * 2, cur.height * 2), Image.Resampling.LANCZOS)
    cur = cur.resize((target_w, target_h), Image.Resampling.LANCZOS)

    if has_alpha:
        alpha = cur.split()[3]
        rgb = cur.convert("RGB")
        rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.5, percent=130, threshold=3))
        rgb = ImageEnhance.Contrast(rgb).enhance(1.05)
        rgb = ImageEnhance.Sharpness(rgb).enhance(1.10)
        out = rgb.convert("RGBA")
        out.putalpha(alpha)
        return out

    cur = cur.filter(ImageFilter.UnsharpMask(radius=1.6, percent=135, threshold=3))
    cur = ImageEnhance.Contrast(cur).enhance(1.05)
    cur = ImageEnhance.Sharpness(cur).enhance(1.12)
    return cur


def upscale_image(
    path_str: str,
    scale: int = 2,
    mode: str = "studio",
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Upscale photo 2x or 4x (up to 4K) via Finegrain AI Enhancer or Studio Lanczos+Unsharp."""
    t0 = time.perf_counter()
    try:
        src, raw_bytes, _ = _resolve_output_image(path_str)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    sc = 4 if int(scale or 2) >= 4 else 2
    req_mode = (mode or "studio").strip().lower()
    notice = ""

    if req_mode == "ai":
        from hf_registry import get_space_host

        v = vault or Vault()
        hf_token = v.get_raw_key("huggingface")
        space_url = get_space_host("finegrain_enhancer")
        try:
            fobj = _gradio_upload_bytes(space_url, raw_bytes, src.name, "image/png", hf_token)
            outputs = _gradio_call_sse(
                space_url,
                "/process",
                [fobj, "", "", 42, sc, 0.6, 1.0, 6, 112, 144, 0.35, 18, "DDIM"],
                hf_token,
                timeout_s=120,
            )
            file_url = _extract_gradio_file_url(space_url, outputs)
            if file_url:
                out_bytes = _download_bytes(file_url, hf_token)
                with Image.open(io.BytesIO(out_bytes)) as ai_im:
                    out_im = ai_im.convert("RGB")
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                try:
                    record_usage("huggingface", "finegrain_upscale", "upscale")
                except Exception:
                    pass
                return _save_png_result(
                    out_im,
                    src.stem,
                    f"upscale{sc}x",
                    "ai_finegrain",
                    f"AI Upscale {sc}×",
                    elapsed_ms,
                    {"engine_used": "ai_finegrain"},
                )
        except Exception:
            notice = "AI Upscale kotası yoğun olduğundan yerel Studio 4K yükseltme uygulandı."

    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            out_im = _studio_upscale_image(im, sc)
    except Exception as exc:
        return {"ok": False, "error": f"Yükseltme hatası: {exc}"}

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    try:
        record_usage("local", "studio_upscale", "upscale")
    except Exception:
        pass
    extra: dict[str, Any] = {"engine_used": "studio_4k"}
    if notice:
        extra["notice"] = notice
    return _save_png_result(
        out_im,
        src.stem,
        f"upscale{sc}x",
        "studio_4k",
        f"Studio {sc}× HD/4K",
        elapsed_ms,
        extra,
    )


def generate_image_batch(
    prompt: str,
    aspect_ratio: str,
    model_id: str,
    vault: Vault,
    *,
    count: int = 4,
    auto_translate: bool = True,
    resolution: str = "medium",
    style_id: str = "none",
    platform_id: str = "custom",
    pose_ref_path: str = "",
) -> dict[str, Any]:
    """Generate 2–4 distinct variations in parallel on Cloudflare or any BYOK photo engine."""
    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        return {"ok": False, "error": "Lütfen bir prompt yazın."}

    mid = (model_id or "cloudflare_flux").strip().lower()
    if mid == "pollinations":
        return {
            "ok": False,
            "error_code": "HTTP_402",
            "error": "Pollinations ücretsiz katmanda 45 sn/görsel hız limiti uyguladığı için 4'lü varyasyon desteklemiyor. Lütfen Cloudflare Workers AI veya kendi API anahtarınızı seçin.",
        }

    safe_count = max(2, min(4, int(count or 4)))
    if mid == "cloudflare_flux" and not is_personal_cloudflare(vault):
        allowed, used_cnt, limit_cnt = check_cf_free_photo_limit(is_personal=False)
        if not allowed:
            return {
                "ok": False,
                "error_code": "CF_DAILY_LIMIT",
                "error": (
                    f"Günlük ücretsiz fotoğraf limitine ({used_cnt}/{limit_cnt}) ulaşıldı. "
                    "Kota her gece 00:00 UTC'de sıfırlanır; daha fazla üretim için Ayarlar'dan kendi API anahtarınızı ekleyebilirsiniz."
                ),
                "retry_after": 3600,
            }
        safe_count = max(1, min(safe_count, limit_cnt - used_cnt))
    ref_path = ""
    base_prompt = clean_prompt
    if pose_ref_path:
        try:
            pose_src, _, _ = _resolve_output_image(pose_ref_path)
            ref_path = str(pose_src)
            base_prompt = f"{clean_prompt}, preserve the pose, framing, and spatial composition of the reference image"
        except Exception:
            ref_path = ""

    def _run_one(idx: int) -> dict[str, Any]:
        suffix = _DIVERSITY_SUFFIXES[idx % len(_DIVERSITY_SUFFIXES)]
        use_ref = ref_path if (ref_path and mid in _EDIT_CAPABLE_MODELS) else ""
        return generate_image(
            prompt=f"{base_prompt}{suffix}",
            aspect_ratio=aspect_ratio,
            model_id=mid,
            vault=vault,
            auto_translate=auto_translate,
            resolution=resolution,
            reference_image_path=use_ref,
            style_id=style_id,
            platform_id=platform_id,
        )

    items: list[dict[str, Any]] = []
    errors: list[str] = []
    # Run with controlled parallelism (2 workers for free Cloudflare proxy, 4 for BYOK)
    workers = 2 if mid == "cloudflare_flux" else safe_count
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_run_one, i): i for i in range(safe_count)}
        ordered: dict[int, dict[str, Any]] = {}
        for fut in as_completed(futs):
            idx = futs[fut]
            try:
                res = fut.result()
                if res.get("ok"):
                    ordered[idx] = res
                else:
                    errors.append(str(res.get("error") or "Bilinmeyen hata"))
            except Exception as exc:
                errors.append(str(exc))
        items = [ordered[i] for i in sorted(ordered.keys())]

    if not items:
        return {
            "ok": False,
            "error": errors[0] if errors else "Varyasyon üretilemedi.",
            "errors": errors,
        }

    return {
        "ok": True,
        "items": items,
        "requested": safe_count,
        "succeeded": len(items),
        "errors": errors,
    }


def outpaint_image(
    path_str: str,
    direction: str = "all",
    expand_pct: int = 25,
    prompt: str = "",
    model_id: str = "cloudflare_flux",
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Expand an image seamlessly onto a proportional clean-white canvas (zero cut-paste seams)."""
    t0 = time.perf_counter()
    try:
        src, _, _ = _resolve_output_image(path_str)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    v = vault or Vault()
    pct = max(10, min(50, int(expand_pct or 25))) / 100.0
    dir_key = (direction or "all").strip().lower()

    with Image.open(src) as orig_raw:
        orig = orig_raw.convert("RGB")
    ow, oh = orig.size

    pad_l = pad_r = pad_t = pad_b = 0
    if dir_key == "left":
        pad_l = max(32, int(round(ow * pct)))
    elif dir_key == "right":
        pad_r = max(32, int(round(ow * pct)))
    elif dir_key == "top":
        pad_t = max(32, int(round(oh * pct)))
    elif dir_key == "bottom":
        pad_b = max(32, int(round(oh * pct)))
    elif dir_key == "wide_16_9":
        target_w = max(ow + 64, int(round(oh * 16 / 9)))
        total_pad = max(0, target_w - ow)
        pad_l = total_pad // 2
        pad_r = total_pad - pad_l
    elif dir_key == "tall_9_16":
        target_h = max(oh + 64, int(round(ow * 16 / 9)))
        total_pad = max(0, target_h - oh)
        pad_t = total_pad // 2
        pad_b = total_pad - pad_t
    else:
        pad_l = pad_r = max(32, int(round(ow * pct * 0.6)))
        pad_t = pad_b = max(32, int(round(oh * pct * 0.6)))

    nw = ow + pad_l + pad_r
    nh = oh + pad_t + pad_b

    # Exact aspect-preserving model dimensions inside [512..1024] multiples of 16.
    scale_to_model = 1024.0 / max(nw, nh)
    if max(nw, nh) < 512:
        scale_to_model = 768.0 / max(nw, nh)
    tw = max(512, min(1024, int(round((nw * scale_to_model) / 16)) * 16))
    th = max(512, min(1024, int(round((nh * scale_to_model) / 16)) * 16))

    sx = tw / float(nw)
    sy = th / float(nh)
    sw = max(16, int(round(ow * sx)))
    sh = max(16, int(round(oh * sy)))
    px = max(0, min(tw - sw, int(round(pad_l * sx))))
    py = max(0, min(th - sh, int(round(pad_t * sy))))

    # Clean solid white blank margins so diffusion models cleanly outpaint with ZERO seam ghosts.
    canvas = Image.new("RGB", (tw, th), (255, 255, 255))
    orig_scaled = orig.resize((sw, sh), Image.Resampling.LANCZOS)
    canvas.paste(orig_scaled, (px, py))

    dir_phrases = {
        "wide_16_9": "blank white left and right side areas",
        "tall_9_16": "blank white top and bottom areas",
        "left": "blank white left side area",
        "right": "blank white right side area",
        "top": "blank white top area",
        "bottom": "blank white bottom area",
        "all": "blank white outer border areas",
    }
    dir_phrase = dir_phrases.get(dir_key, "blank white outer border areas")
    extra_user = (prompt or "").strip()
    if extra_user:
        try:
            from generators import translate_prompt_to_english

            extra_user, _, _ = translate_prompt_to_english(extra_user)
        except Exception:
            pass
    op_prompt = (
        f"Seamlessly outpaint and extend this photograph into the {dir_phrase} to fill the entire frame. "
        "Continue the scene, background, lighting, textures, colors, and depth of field naturally with zero border lines, "
        "zero seams, and zero white margins. Keep the original subject in place unchanged."
    )
    if extra_user:
        op_prompt += f" Add naturally in the extended areas: {extra_user}."

    edit_model = model_id if model_id in _EDIT_CAPABLE_MODELS else "cloudflare_flux"
    dir_labels = {
        "all": "Tümü",
        "left": "Sol",
        "right": "Sağ",
        "top": "Üst",
        "bottom": "Alt",
        "wide_16_9": "16:9",
        "tall_9_16": "9:16",
    }

    if edit_model == "cloudflare_flux":
        try:
            from generators import DEFAULT_CF_PROXY_URL, _call_cloudflare_flux

            cf_cfg = (v.get_raw_key("cloudflare") or DEFAULT_CF_PROXY_URL).strip()
            cbuf = io.BytesIO()
            canvas.save(cbuf, format="JPEG", quality=93, subsampling=0)
            out_bytes, _ = _call_cloudflare_flux(
                op_prompt,
                "high",
                cf_cfg,
                width=tw,
                height=th,
                ref_image=(cbuf.getvalue(), "image/jpeg"),
            )
            with Image.open(io.BytesIO(out_bytes)) as ai_out:
                result_im = ai_out.convert("RGB")
            # Upscale smoothly to target expanded ratio capped at 2048px long edge.
            final_scale = min(1.0, 2048.0 / max(nw, nh))
            out_w = max(tw, int(round(nw * final_scale))) if nw > tw else tw
            out_h = max(th, int(round(nh * final_scale))) if nh > th else th
            if out_w % 2:
                out_w += 1
            if out_h % 2:
                out_h += 1
            if result_im.size != (out_w, out_h):
                result_im = result_im.resize((out_w, out_h), Image.Resampling.LANCZOS)
            try:
                record_usage("cloudflare", "cloudflare_flux", "outpaint")
            except Exception:
                pass
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            return _save_png_result(
                result_im,
                src.stem,
                f"outpaint_{dir_key}",
                edit_model,
                f"Genişletme ({dir_labels.get(dir_key, dir_key)})",
                elapsed_ms,
                {"direction": dir_key, "expand_pct": int(pct * 100), "has_alpha": False},
            )
        except Exception as exc:
            return {"ok": False, "error": f"Genişletme hatası: {exc}"}

    PROJECTS_ROOT.mkdir(parents=True, exist_ok=True)
    tmp_canvas = PROJECTS_ROOT / f"_op_in_{uuid.uuid4().hex[:8]}.png"
    canvas.save(tmp_canvas, format="PNG")
    ratio = "16:9" if tw / max(1, th) >= 1.25 else ("9:16" if th / max(1, tw) >= 1.25 else "1:1")
    try:
        gen_res = generate_image(
            prompt=op_prompt,
            aspect_ratio=ratio,
            model_id=edit_model,
            vault=v,
            auto_translate=False,
            resolution="high",
            reference_image_path=str(tmp_canvas),
            mask_data_url="",
        )
        if not gen_res.get("ok"):
            return gen_res

        gen_path = Path(gen_res["abs_path"])
        with Image.open(gen_path) as out_raw:
            out_rgb = out_raw.convert("RGB")
        try:
            gen_path.unlink(missing_ok=True)
        except OSError:
            pass
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return _save_png_result(
            out_rgb,
            src.stem,
            f"outpaint_{dir_key}",
            edit_model,
            f"Genişletme ({dir_labels.get(dir_key, dir_key)})",
            elapsed_ms,
            {"direction": dir_key, "expand_pct": int(pct * 100), "has_alpha": False},
        )
    finally:
        tmp_canvas.unlink(missing_ok=True)


def extract_pose_map(path_str: str) -> dict[str, Any]:
    """Generate a crisp structural edge/pose silhouette preview saved outside the Gallery."""
    try:
        src, _, _ = _resolve_output_image(path_str)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    try:
        with Image.open(src) as im:
            gray = im.convert("L")
            gray.thumbnail((512, 512), Image.Resampling.LANCZOS)
            edges = gray.filter(ImageFilter.GaussianBlur(radius=0.8)).filter(ImageFilter.FIND_EDGES)
            edges = ImageEnhance.Contrast(edges).enhance(2.4)
            # Tint edges in Signal Orange (#FF4F00) on matte #111111 background.
            bg = Image.new("RGB", edges.size, (17, 17, 17))
            orange = Image.new("RGB", edges.size, (255, 79, 0))
            styled = Image.composite(orange, bg, edges)

        buf = io.BytesIO()
        styled.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {
            "ok": True,
            "abs_path": str(src),
            "filename": src.name,
            "preview_data_url": f"data:image/png;base64,{b64}",
        }
    except Exception as exc:
        return {"ok": False, "error": f"Poz haritası çıkarılamadı: {exc}"}

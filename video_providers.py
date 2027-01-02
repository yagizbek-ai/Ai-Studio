"""Modular next-gen video engine connectors for Prometheus (STUDIO-01).

Cleanly separates:
  1. Next-gen HuggingFace ZeroGPU Gradio v5 Spaces (LTX-2.5, HunyuanVideo 1.5,
     MiniMax H3, Wan 2.2 First-Last Frame) — free with optional hf_ token for
     personal daily ZeroGPU quota.
  2. Pollinations.ai unified economical video gateway (gen.pollinations.ai/video)
     requiring a single sk_ Secret Key from enter.pollinations.ai/keys.
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable
from urllib.parse import quote

import requests

from generators import (
    APIError,
    RateLimitError,
    USER_AGENT,
    _classify_error_code,
    _extract_error,
)

from hf_registry import classify_hf_space_error, get_space_host

HF_LTX25_SPACE_HOST = get_space_host("ltx25")
HF_HUNYUAN15_SPACE_HOST = get_space_host("hunyuan15")
HF_MINIMAX_H3_SPACE_HOST = get_space_host("minimax_h3")
HF_WAN_FL_SPACE_HOST = get_space_host("wan_fl")

POLLINATIONS_VIDEO_BASE = "https://gen.pollinations.ai/video"

POLLINATIONS_VIDEO_MODELS: dict[str, dict[str, Any]] = {
    "pol_wan22_fast": {
        "remote": "alibaba/wan-2.2-fast",
        "has_audio": False,
        "dur_choices": (5, 10),
        "default_dur": 5,
    },
    "pol_happywan": {
        "remote": "alibaba/happywan",
        "has_audio": True,
        "dur_choices": (5, 10),
        "default_dur": 5,
    },
    "pol_ltx25_fast": {
        "remote": "lightricks/ltx-2.5-fast",
        "has_audio": True,
        "min_dur": 4,
        "max_dur": 10,
        "default_dur": 5,
    },
    "pol_seedance_fast": {
        "remote": "bytedance/seedance-1-pro-fast",
        "has_audio": False,
        "min_dur": 4,
        "max_dur": 10,
        "default_dur": 5,
    },
    "pol_veo31_fast": {
        "remote": "google/veo-3.1-fast",
        "has_audio": True,
        "dur_choices": (4, 6, 8),
        "default_dur": 6,
    },
}


def extract_gradio_error_text(raw_data: str) -> str:
    """Turn Gradio v5 JSON error payloads into crisp human-readable text."""
    text = (raw_data or "").strip()
    if not text or text.lower() == "null":
        return ""
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                title = str(obj.get("title") or "").strip()
                err = str(obj.get("error") or obj.get("message") or "").strip()
                if title and err and title.lower() not in err.lower():
                    return f"{title}: {err}"
                if err:
                    return err
                if title:
                    return title
        except json.JSONDecodeError:
            pass
    return text


def _run_gradio_video_call(
    space_host: str,
    endpoint: str,
    data_list: list[Any],
    headers: dict[str, str],
    label: str,
    parse_sse_fn: Callable[[requests.Response, str], str],
    timeout: int = 240,
) -> bytes:
    """Shared submit -> SSE stream -> MP4 download helper for HF Gradio Spaces."""
    submit_resp = requests.post(
        f"{space_host}/gradio_api/call/{endpoint}",
        headers={**headers, "Content-Type": "application/json"},
        json={"data": data_list},
        timeout=30,
    )
    has_token = bool((headers.get("Authorization") or headers.get("X-HF-Authorization") or "").strip())
    if submit_resp.status_code in (429, 503):
        err_code, err_msg = classify_hf_space_error(
            submit_resp.status_code,
            submit_resp.text,
            has_token=has_token,
            label=label,
        )
        raise RateLimitError(
            err_msg,
            retry_after=30,
            code=err_code,
        )
    if submit_resp.status_code != 200:
        err_code, err_msg = classify_hf_space_error(
            submit_resp.status_code,
            submit_resp.text,
            has_token=has_token,
            label=label,
        )
        if submit_resp.status_code in (404, 422):
            raise APIError(err_msg, code=err_code)
        raise APIError(
            f"{label} başlatılamadı (HTTP {submit_resp.status_code}): {_extract_error(submit_resp)}",
            code=_classify_error_code(submit_resp.status_code, submit_resp.text),
        )
    try:
        event_id = submit_resp.json().get("event_id")
    except ValueError:
        event_id = None
    if not event_id:
        raise APIError(f"{label} oturum kimliği alınamadı.", code="HF_SPACE_ERROR")

    sse_resp = requests.get(
        f"{space_host}/gradio_api/call/{endpoint}/{event_id}",
        headers=headers,
        stream=True,
        timeout=timeout,
    )
    if sse_resp.status_code != 200:
        raise APIError(
            f"{label} akış hatası (HTTP {sse_resp.status_code}).",
            code=_classify_error_code(sse_resp.status_code, sse_resp.text),
        )
    video_url = parse_sse_fn(sse_resp, space_host)
    dl = requests.get(video_url, headers=headers, timeout=120)
    if dl.status_code != 200 or len(dl.content) < 1024:
        raise APIError(
            f"{label} video dosyası indirilemedi (HTTP {dl.status_code}).",
            code="HF_SPACE_ERROR",
        )
    return dl.content


def call_hf_ltx25_free(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    headers: dict[str, str],
    upload_fn: Callable[[str, bytes, str, dict[str, str]], dict[str, Any]],
    resize_fn: Callable[..., tuple[bytes, str]],
    parse_sse_fn: Callable[[requests.Response, str], str],
    start_img: tuple[bytes, str] | None = None,
    seed: int | None = None,
) -> bytes:
    """Call Lightricks/LTX-2.5 Space (verified 10-param /run schema, native audio)."""
    size_map = {
        "16:9": (896, 512),
        "9:16": (512, 896),
        "1:1": (640, 640),
    }
    req_w, req_h = size_map.get(aspect_ratio, (768, 448))
    dur_val = max(2.0, min(5.0, float(duration)))
    img_arg: Any = None
    if start_img is not None:
        small_bytes, small_mime = resize_fn(start_img[0], max_side=768)
        img_arg = upload_fn(HF_LTX25_SPACE_HOST, small_bytes, small_mime, headers)

    eff_seed = int(seed) if seed is not None else 42
    randomize_seed = seed is None
    data = [
        prompt,
        img_arg,
        req_h,
        req_w,
        dur_val,
        eff_seed,
        "conv",
        False,
        randomize_seed,
        True,
    ]
    return _run_gradio_video_call(
        HF_LTX25_SPACE_HOST,
        "run",
        data,
        headers,
        "LTX-2.5",
        parse_sse_fn,
        timeout=240,
    )


def call_hf_hunyuan15_free(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    headers: dict[str, str],
    upload_fn: Callable[[str, bytes, str, dict[str, str]], dict[str, Any]],
    resize_fn: Callable[..., tuple[bytes, str]],
    parse_sse_fn: Callable[[requests.Response, str], str],
    keyframe_fn: Callable[[str, str], tuple[bytes, str]],
    start_img: tuple[bytes, str] | None = None,
    seed: int | None = None,
) -> bytes:
    """Call multimodalart/Hunyuan-Video-1-5 Space (verified 8-param /generate schema)."""
    frame = start_img if start_img is not None else keyframe_fn(prompt, aspect_ratio)
    small_bytes, small_mime = resize_fn(frame[0], max_side=768)
    img_arg = upload_fn(HF_HUNYUAN15_SPACE_HOST, small_bytes, small_mime, headers)

    length_frames = max(33, min(81, int(round(max(2, float(duration)) * 16)) | 1))
    eff_seed = int(seed) if seed is not None else -1
    data = [
        img_arg,
        prompt,
        length_frames,
        6,
        5.0,
        eff_seed,
        1.0,
        True,
    ]
    return _run_gradio_video_call(
        HF_HUNYUAN15_SPACE_HOST,
        "generate",
        data,
        headers,
        "HunyuanVideo 1.5",
        parse_sse_fn,
        timeout=240,
    )


def call_hf_minimax_h3_free(
    prompt: str,
    aspect_ratio: str,
    duration: int,
    headers: dict[str, str],
    upload_fn: Callable[[str, bytes, str, dict[str, str]], dict[str, Any]],
    resize_fn: Callable[..., tuple[bytes, str]],
    parse_sse_fn: Callable[[requests.Response, str], str],
    start_img: tuple[bytes, str] | None = None,
    end_img: tuple[bytes, str] | None = None,
    seed: int | None = None,
) -> bytes:
    """Call multimodalart/minimax-h3 Space (verified 8-param /generate schema, 2-frame)."""
    canvas_map = {
        "16:9": "960x544 · 16:9 fast",
        "9:16": "544x960 · 9:16 fast",
        "1:1": "720x720 · 1:1 fast",
    }
    canvas = canvas_map.get(aspect_ratio, "960x544 · 16:9 fast")
    start_arg: Any = None
    end_arg: Any = None
    if start_img is not None:
        sb, sm = resize_fn(start_img[0], max_side=960)
        start_arg = upload_fn(HF_MINIMAX_H3_SPACE_HOST, sb, sm, headers)
    if end_img is not None:
        eb, em = resize_fn(end_img[0], max_side=960)
        end_arg = upload_fn(HF_MINIMAX_H3_SPACE_HOST, eb, em, headers)

    eff_seed = int(seed) if seed is not None else 42
    _ = duration
    data = [
        prompt,
        start_arg,
        end_arg,
        canvas,
        5,
        28,
        eff_seed,
        False,
    ]
    return _run_gradio_video_call(
        HF_MINIMAX_H3_SPACE_HOST,
        "generate",
        data,
        headers,
        "MiniMax H3",
        parse_sse_fn,
        timeout=240,
    )


def call_hf_wan_first_last(
    prompt: str,
    duration: float,
    headers: dict[str, str],
    upload_fn: Callable[[str, bytes, str, dict[str, str]], dict[str, Any]],
    resize_fn: Callable[..., tuple[bytes, str]],
    parse_sse_fn: Callable[[requests.Response, str], str],
    start_img: tuple[bytes, str],
    end_img: tuple[bytes, str] | None = None,
    seed: int | None = None,
    neg_prompt: str = "",
) -> bytes:
    """Call multimodalart/wan-2-2-first-last-frame Space (10-param /generate_video)."""
    sb, sm = resize_fn(start_img[0], max_side=768)
    start_arg = upload_fn(HF_WAN_FL_SPACE_HOST, sb, sm, headers)
    end_arg: Any = None
    if end_img is not None:
        eb, em = resize_fn(end_img[0], max_side=768)
        end_arg = upload_fn(HF_WAN_FL_SPACE_HOST, eb, em, headers)

    dur_val = max(2.0, min(5.0, float(duration)))
    eff_seed = int(seed) if seed is not None else 42
    randomize_seed = seed is None
    data = [
        start_arg,
        end_arg,
        prompt,
        neg_prompt,
        dur_val,
        8,
        1.0,
        1.0,
        eff_seed,
        randomize_seed,
    ]
    return _run_gradio_video_call(
        HF_WAN_FL_SPACE_HOST,
        "generate_video",
        data,
        headers,
        "Wan 2.2 First-Last",
        parse_sse_fn,
        timeout=240,
    )


def _clamp_pollinations_duration(spec: dict[str, Any], duration: int) -> int:
    dur = int(duration or spec.get("default_dur", 5))
    choices = spec.get("dur_choices")
    if choices:
        return min(choices, key=lambda c: abs(c - dur))
    lo = int(spec.get("min_dur", 4))
    hi = int(spec.get("max_dur", 10))
    return max(lo, min(hi, dur))


def call_pollinations_video(
    model_id: str,
    prompt: str,
    aspect_ratio: str,
    duration: int,
    resolution: str,
    api_key: str,
    generate_audio: bool = True,
    seed: int | None = None,
) -> bytes:
    """Call Pollinations.ai unified video endpoint (gen.pollinations.ai/video/{prompt})."""
    key = (api_key or "").strip()
    if not key:
        raise APIError(
            "Pollinations video motoru için Ayarlar → Pollinations.ai alanına 'sk_' gizli anahtarınızı ekleyin (enter.pollinations.ai/keys).",
            code="AUTH_ERROR",
        )
    spec = POLLINATIONS_VIDEO_MODELS.get(model_id)
    if not spec:
        raise APIError(f"Desteklenmeyen Pollinations video modeli: {model_id}", code="API_ERROR")

    eff_dur = _clamp_pollinations_duration(spec, duration)
    ratio = aspect_ratio if aspect_ratio in ("16:9", "9:16", "1:1") else "16:9"
    res = "1080p" if resolution == "1080p" else "720p"

    params: dict[str, Any] = {
        "model": spec["remote"],
        "duration": eff_dur,
        "aspectRatio": ratio,
        "resolution": res,
    }
    if seed is not None:
        params["seed"] = int(seed)
    if spec.get("has_audio"):
        params["audio"] = "true" if generate_audio else "false"

    encoded = quote(prompt.strip(), safe="")
    resp = requests.get(
        f"{POLLINATIONS_VIDEO_BASE}/{encoded}",
        params=params,
        headers={
            "Authorization": f"Bearer {key}",
            "User-Agent": USER_AGENT,
        },
        timeout=240,
    )
    if resp.status_code in (401, 403):
        raise APIError(
            "Pollinations API anahtarı geçersiz veya yetkisiz. enter.pollinations.ai/keys adresinden 'sk_' gizli anahtarınızı kontrol edin.",
            code="AUTH_ERROR",
        )
    if resp.status_code == 402:
        raise APIError(
            "Pollinations Pollen bakiyesi yetersiz. enter.pollinations.ai panelinden bakiye kontrol edin.",
            code="BALANCE_EXHAUSTED",
        )
    if resp.status_code in (429, 503):
        raise RateLimitError(
            "Pollinations video servisi şu an yoğun. Kısa süre sonra tekrar deneyin.",
            retry_after=20,
            code=f"HTTP_{resp.status_code}",
        )
    if resp.status_code != 200:
        raise APIError(
            f"Pollinations video hatası (HTTP {resp.status_code}): {_extract_error(resp)}",
            code=_classify_error_code(resp.status_code, resp.text),
        )
    ctype = (resp.headers.get("Content-Type") or "").lower()
    if (not ctype.startswith("video/")) and (b"ftyp" not in resp.content[:64]):
        raise APIError(
            f"Pollinations geçersiz video yanıtı döndürdü: {_extract_error(resp)}",
            code="API_ERROR",
        )
    return resp.content

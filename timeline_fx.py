"""Modular FFmpeg video FX, audio DSP filter chains, and styled UTF-8 caption renderer."""

from __future__ import annotations

import re
import textwrap
from pathlib import Path
from typing import Any

from timeline_effects_catalog import (
    EFFECT_CATEGORIES,
    TRANSITION_CATEGORIES,
    build_clip_effect_filters,
    get_effect_presets,
)


VIDEO_FILTER_PRESETS: list[dict[str, str]] = [
    {"id": "none", "label": "Doğal", "label_en": "Original", "filter": ""},
    {
        "id": "cinematic",
        "label": "Sinematik",
        "label_en": "Cinematic",
        "filter": "eq=contrast=1.12:saturation=1.08:brightness=-0.02,colorchannelmixer=rr=1.04:gg=1.00:bb=0.92",
    },
    {
        "id": "warm",
        "label": "Sıcak",
        "label_en": "Warm",
        "filter": "eq=contrast=1.05:saturation=1.14,colorchannelmixer=rr=1.10:gg=1.01:bb=0.88",
    },
    {
        "id": "cool",
        "label": "Soğuk",
        "label_en": "Cool",
        "filter": "eq=contrast=1.06:saturation=0.96,colorchannelmixer=rr=0.90:gg=1.00:bb=1.12",
    },
    {
        "id": "vintage",
        "label": "Vintage",
        "label_en": "Vintage",
        "filter": "eq=contrast=0.95:saturation=0.72:brightness=0.03,colorchannelmixer=rr=1.08:gg=1.00:bb=0.82,vignette=angle=0.45",
    },
    {
        "id": "bw",
        "label": "Siyah-Beyaz",
        "label_en": "B&W",
        "filter": "hue=s=0,eq=contrast=1.18",
    },
    {
        "id": "vivid",
        "label": "Canlı",
        "label_en": "Vivid",
        "filter": "eq=contrast=1.14:saturation=1.35:brightness=0.02",
    },
    {
        "id": "noir",
        "label": "Noir",
        "label_en": "Noir",
        "filter": "hue=s=0,eq=contrast=1.42:brightness=-0.06,vignette=angle=0.65",
    },
    {
        "id": "fade_film",
        "label": "Soluk Film",
        "label_en": "Faded Film",
        "filter": "eq=contrast=0.88:saturation=0.84:brightness=0.05:gamma=1.08",
    },
]
_FILTER_MAP = {p["id"]: p["filter"] for p in VIDEO_FILTER_PRESETS}

CAPTION_STYLES: list[dict[str, str]] = [
    {"id": "studio_bar", "label": "Stüdyo Bant", "label_en": "Studio Bar"},
    {"id": "bold_outline", "label": "Kalın Çerçeve", "label_en": "Bold Outline"},
    {"id": "neon_accent", "label": "Turuncu Etiket", "label_en": "Signal Pill"},
    {"id": "minimal", "label": "Minimal", "label_en": "Minimal"},
]

AUDIO_REVERB_PRESETS: list[dict[str, str]] = [
    {"id": "none", "label": "Yok", "label_en": "None", "filter": ""},
    {"id": "room", "label": "Oda", "label_en": "Room", "filter": "aecho=0.8:0.7:35:0.25"},
    {"id": "hall", "label": "Salon", "label_en": "Hall", "filter": "aecho=0.8:0.85:65|120:0.35|0.2"},
    {"id": "echo", "label": "Yankı", "label_en": "Echo", "filter": "aecho=0.8:0.8:220|440:0.45|0.25"},
]
_REVERB_MAP = {p["id"]: p["filter"] for p in AUDIO_REVERB_PRESETS}
_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _sanitize_hex_color(raw: Any, default: str = "#111111") -> str:
    txt = str(raw or "").strip()
    if _HEX_COLOR_RE.match(txt):
        return txt.upper()
    return default


def get_fx_presets() -> dict[str, list[dict[str, Any]]]:
    from timeline_subtitles import CAPTION_ANIMATIONS, CAPTION_FONTS, CAPTION_TEMPLATES

    return {
        "filters": [
            {"id": p["id"], "label": p["label"], "label_en": p["label_en"]}
            for p in VIDEO_FILTER_PRESETS
        ],
        "caption_styles": [dict(c) for c in CAPTION_STYLES],
        "caption_animations": [dict(a) for a in CAPTION_ANIMATIONS],
        "caption_fonts": [dict(f) for f in CAPTION_FONTS],
        "caption_templates": [
            {**{k: v for k, v in tpl.items() if k != "props"}, "props": dict(tpl["props"])}
            for tpl in CAPTION_TEMPLATES
        ],
        "reverbs": [
            {"id": r["id"], "label": r["label"], "label_en": r["label_en"]}
            for r in AUDIO_REVERB_PRESETS
        ],
        "effects": get_effect_presets(),
        "effect_categories": [dict(c) for c in EFFECT_CATEGORIES],
        "transition_categories": [dict(c) for c in TRANSITION_CATEGORIES],
    }


def _clamp(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default
    if num != num:  # NaN check
        return default
    return max(lo, min(hi, num))


def _even(n: float) -> int:
    v = int(round(n))
    return v if v % 2 == 0 else v + 1


def build_atempo_chain(speed: float) -> str:
    """Build a valid FFmpeg atempo filter chain for speeds in [0.25, 4.0]."""
    spd = max(0.25, min(4.0, float(speed or 1.0)))
    parts: list[str] = []
    while spd > 2.0:
        parts.append("atempo=2.0")
        spd /= 2.0
    while spd < 0.5:
        parts.append("atempo=0.5")
        spd /= 0.5
    parts.append(f"atempo={spd:.4f}")
    return ",".join(parts)


def build_video_fx_filters(
    item: dict[str, Any] | None,
    target_w: int,
    target_h: int,
    out_dur: float,
    *,
    include_effects: bool = True,
) -> list[str]:
    """Build deterministic FFmpeg video filters (transform, color, effects, fades)."""
    cfg = item if isinstance(item, dict) else {}
    even_w = _even(target_w)
    even_h = _even(target_h)
    filters: list[str] = []

    # Transform: Fit mode (cover / contain / custom), independent scale X/Y, zoom, pos X/Y, bg color
    fit_mode = str(cfg.get("fit_mode") or "cover").strip().lower()
    if fit_mode not in ("cover", "contain", "custom"):
        fit_mode = "cover"
    scale_x = _clamp(cfg.get("scale_x"), 10.0, 300.0, 100.0) / 100.0
    scale_y = _clamp(cfg.get("scale_y"), 10.0, 300.0, 100.0) / 100.0
    zoom = _clamp(cfg.get("zoom"), 0.25, 3.0, 1.0)
    raw_px = cfg.get("pos_x") if cfg.get("pos_x") is not None else cfg.get("pan_x")
    raw_py = cfg.get("pos_y") if cfg.get("pos_y") is not None else cfg.get("pan_y")
    pos_x = _clamp(raw_px, -100.0, 100.0, 0.0)
    pos_y = _clamp(raw_py, -100.0, 100.0, 0.0)
    bg_hex = _sanitize_hex_color(cfg.get("bg_color"), "#111111")
    opacity = _clamp(cfg.get("opacity"), 0.0, 100.0, 100.0) / 100.0

    eff_sx = scale_x * zoom
    eff_sy = scale_y * zoom
    bw = max(16, _even(even_w * eff_sx))
    bh = max(16, _even(even_h * eff_sy))

    if fit_mode == "custom" or abs(scale_x - scale_y) > 0.01:
        filters.append(f"scale={bw}:{bh}:flags=lanczos")
    elif fit_mode == "contain":
        filters.append(f"scale={bw}:{bh}:force_original_aspect_ratio=decrease:flags=lanczos")
    else:
        filters.append(
            f"scale={bw}:{bh}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={bw}:{bh}"
        )

    needs_place = (
        fit_mode != "cover"
        or abs(eff_sx - 1.0) > 0.01
        or abs(eff_sy - 1.0) > 0.01
        or abs(pos_x) > 0.5
        or abs(pos_y) > 0.5
    )
    if needs_place:
        px_f = 0.5 + pos_x / 200.0
        py_f = 0.5 + pos_y / 200.0
        cx_f = 0.5 - pos_x / 200.0
        cy_f = 0.5 - pos_y / 200.0
        filters.append(
            f"pad=max(iw\\,{even_w}):max(ih\\,{even_h}):"
            f"max(0\\,min(ow-iw\\,(ow-iw)*{px_f:.3f})):"
            f"max(0\\,min(oh-ih\\,(oh-ih)*{py_f:.3f})):"
            f"color=0x{bg_hex[1:]}"
        )
        filters.append(
            f"crop={even_w}:{even_h}:"
            f"max(0\\,min(iw-{even_w}\\,(iw-{even_w})*{cx_f:.3f})):"
            f"max(0\\,min(ih-{even_h}\\,(ih-{even_h})*{cy_f:.3f}))"
        )

    # Rotation (0 / 90 / 180 / 270) keeping output frame exact target_w x target_h
    try:
        rot = int(cfg.get("rotation") or 0) % 360
    except (TypeError, ValueError):
        rot = 0
    if rot == 90:
        filters.append(
            f"transpose=1,scale={even_w}:{even_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={even_w}:{even_h}"
        )
    elif rot == 180:
        filters.append("hflip,vflip")
    elif rot == 270:
        filters.append(
            f"transpose=2,scale={even_w}:{even_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={even_w}:{even_h}"
        )

    if bool(cfg.get("flip_h")):
        filters.append("hflip")
    if bool(cfg.get("flip_v")):
        filters.append("vflip")

    # Look / filter preset
    preset_id = str(cfg.get("filter_preset") or "none").strip().lower()
    preset_flt = _FILTER_MAP.get(preset_id, "")
    if preset_flt:
        filters.append(preset_flt)

    # Color grading (eq)
    br = _clamp(cfg.get("brightness"), -0.5, 0.5, 0.0)
    co = _clamp(cfg.get("contrast"), 0.5, 1.8, 1.0)
    sa = _clamp(cfg.get("saturation"), 0.0, 2.0, 1.0)
    ga = _clamp(cfg.get("gamma"), 0.6, 1.6, 1.0)
    if (
        abs(br) > 0.005
        or abs(co - 1.0) > 0.005
        or abs(sa - 1.0) > 0.005
        or abs(ga - 1.0) > 0.005
    ):
        filters.append(f"eq=brightness={br:.3f}:contrast={co:.3f}:saturation={sa:.3f}:gamma={ga:.3f}")

    # Color temperature (-100 cool .. +100 warm)
    temp = _clamp(cfg.get("temperature"), -100.0, 100.0, 0.0)
    if abs(temp) > 1.0:
        t = temp / 100.0
        rr = max(0.75, min(1.25, 1.0 + 0.18 * t))
        bb = max(0.75, min(1.25, 1.0 - 0.18 * t))
        filters.append(f"colorchannelmixer=rr={rr:.3f}:bb={bb:.3f}")

    # Sharpen / Blur / Vignette
    sharpen = _clamp(cfg.get("sharpen"), 0.0, 1.5, 0.0)
    if sharpen > 0.03:
        filters.append(f"unsharp=5:5:{sharpen:.2f}:5:5:0.0")

    blur = _clamp(cfg.get("blur"), 0.0, 10.0, 0.0)
    if blur > 0.15:
        filters.append(f"gblur=sigma={blur:.2f}")

    vig = _clamp(cfg.get("vignette"), 0.0, 1.0, 0.0)
    if vig > 0.03:
        angle = 0.2 + vig * 0.9
        filters.append(f"vignette=angle={angle:.3f}")

    # Clip visual effect preset (applied before opacity/fades when enabled)
    if include_effects:
        filters.extend(build_clip_effect_filters(cfg, even_w, even_h, out_dur))

    # Linear alpha blend over background color when opacity < 99%
    if opacity < 0.99:
        br_bg = int(bg_hex[1:3], 16)
        gg_bg = int(bg_hex[3:5], 16)
        bb_bg = int(bg_hex[5:7], 16)
        inv = 1.0 - opacity
        filters.append(
            f"format=rgb24,lutrgb="
            f"r='val*{opacity:.3f}+{br_bg}*{inv:.3f}':"
            f"g='val*{opacity:.3f}+{gg_bg}*{inv:.3f}':"
            f"b='val*{opacity:.3f}+{bb_bg}*{inv:.3f}'"
        )

    # Video fade in / fade out
    fin = _clamp(cfg.get("fade_in"), 0.0, 3.0, 0.0)
    fout = _clamp(cfg.get("fade_out"), 0.0, 3.0, 0.0)
    if fin > 0.04:
        d_in = min(fin, max(0.05, out_dur * 0.45))
        filters.append(f"fade=t=in:st=0:d={d_in:.3f}")
    if fout > 0.04:
        d_out = min(fout, max(0.05, out_dur * 0.45))
        st_out = max(0.0, out_dur - d_out)
        filters.append(f"fade=t=out:st={st_out:.3f}:d={d_out:.3f}")

    return filters


def build_audio_dsp_filters(
    item: dict[str, Any] | None,
    out_dur: float,
    *,
    speed: float = 1.0,
    volume: float = 1.0,
    include_speed: bool = True,
    include_fades: bool = True,
) -> list[str]:
    """Build CapCut-style FFmpeg audio DSP chain (speed, pitch, denoise, EQ, reverb, pan, fade, vol)."""
    cfg = item if isinstance(item, dict) else {}
    chain: list[str] = []

    spd = _clamp(speed, 0.25, 4.0, 1.0)
    if include_speed and abs(spd - 1.0) > 0.01:
        chain.append(build_atempo_chain(spd))

    # Duration-preserving pitch shift (-12 .. +12 semitones)
    semi = _clamp(cfg.get("pitch_semitones"), -12.0, 12.0, 0.0)
    if abs(semi) >= 0.25:
        factor = 2.0 ** (semi / 12.0)
        new_rate = max(8000, min(192000, int(round(44100 * factor))))
        chain.append(f"asetrate={new_rate}")
        chain.append("aresample=44100")
        chain.append(build_atempo_chain(1.0 / factor))
    else:
        chain.append("aresample=44100")

    chain.append("aformat=channel_layouts=stereo")

    # Noise reduction & Voice Clarity
    if bool(cfg.get("denoise")):
        chain.append("highpass=f=80")
        chain.append("afftdn=nf=-25")
    if bool(cfg.get("voice_enhance")):
        chain.append("highpass=f=85")
        chain.append("equalizer=f=3000:t=q:w=1.2:g=3")
        chain.append("acompressor=threshold=-18dB:ratio=3:attack=10:release=120")

    # 3-Band EQ
    bass = _clamp(cfg.get("eq_bass"), -12.0, 12.0, 0.0)
    mid = _clamp(cfg.get("eq_mid"), -12.0, 12.0, 0.0)
    treble = _clamp(cfg.get("eq_treble"), -12.0, 12.0, 0.0)
    if abs(bass) >= 0.2:
        chain.append(f"bass=g={bass:.1f}:f=110:w=0.6")
    if abs(mid) >= 0.2:
        chain.append(f"equalizer=f=1000:t=q:w=1.0:g={mid:.1f}")
    if abs(treble) >= 0.2:
        chain.append(f"treble=g={treble:.1f}:f=4000:w=0.6")

    # Reverb / Echo
    reverb_id = str(cfg.get("reverb") or "none").strip().lower()
    reverb_flt = _REVERB_MAP.get(reverb_id, "")
    if reverb_flt:
        chain.append(reverb_flt)

    # Stereo Pan (-1.0 left .. +1.0 right)
    pan_val = _clamp(cfg.get("pan"), -1.0, 1.0, 0.0)
    if abs(pan_val) > 0.02:
        left_g = min(1.0, max(0.0, 1.0 - pan_val))
        right_g = min(1.0, max(0.0, 1.0 + pan_val))
        chain.append(f"pan=stereo|c0={left_g:.3f}*c0|c1={right_g:.3f}*c1")

    # Audio Fade In / Out
    if include_fades:
        fin = _clamp(cfg.get("fade_in"), 0.0, 5.0, 0.0)
        fout = _clamp(cfg.get("fade_out"), 0.0, 5.0, 0.0)
        if fin > 0.04:
            d_in = min(fin, max(0.05, out_dur * 0.45))
            chain.append(f"afade=t=in:st=0:d={d_in:.2f}")
        if fout > 0.04:
            d_out = min(fout, max(0.05, out_dur * 0.45))
            chain.append(f"afade=t=out:st={max(0.0, out_dur - d_out):.2f}:d={d_out:.2f}")

    vol = _clamp(volume, 0.0, 2.0, 1.0)
    chain.append(f"volume={vol:.3f}")
    if vol > 1.02 or bass > 3.0 or treble > 3.0 or bool(cfg.get("voice_enhance")):
        chain.append("alimiter=limit=0.95")

    return chain


def _hex_to_rgba(color_str: str, alpha: int = 255) -> tuple[int, int, int, int]:
    cleaned = (color_str or "").strip()
    if not _HEX_COLOR_RE.match(cleaned):
        return (243, 243, 243, alpha)
    return (int(cleaned[1:3], 16), int(cleaned[3:5], 16), int(cleaned[5:7], 16), alpha)


def render_styled_caption_png(
    cap: dict[str, Any],
    width: int,
    height: int,
    out_png: Path,
) -> Path:
    """Render a UTF-8 Turkish-safe styled subtitle PNG (studio_bar, bold_outline, neon_accent, minimal)."""
    from PIL import Image, ImageDraw

    from youtube_studio import _load_subtitle_font

    text = str(cap.get("text") or "").strip()
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if not text:
        img.save(out_png, format="PNG")
        return out_png

    draw = ImageDraw.Draw(img)
    style = str(cap.get("style") or "studio_bar").strip().lower()
    if style not in ("studio_bar", "bold_outline", "neon_accent", "minimal"):
        style = "studio_bar"
    position = str(cap.get("position") or "bottom").strip().lower()
    font_scale = _clamp(cap.get("font_scale"), 0.6, 2.0, 1.0)
    bg_opacity = int(round(_clamp(cap.get("bg_opacity"), 0.0, 100.0, 82.0) * 2.55))
    text_color = _hex_to_rgba(str(cap.get("text_color") or "#F3F3F3"), 255)

    base_size = max(20, int(min(width, height) * (0.044 if width >= height else 0.048)))
    font_size = max(16, int(round(base_size * font_scale)))
    font = _load_subtitle_font(font_size)
    max_chars = max(16, int((width * 0.82) / max(10, font_size * 0.56)))
    wrapped = textwrap.wrap(text, width=max_chars)[:3]
    if not wrapped:
        img.save(out_png, format="PNG")
        return out_png

    line_h = int(font_size * 1.32)
    pad_x = max(16, int(font_size * 0.78))
    pad_y = max(9, int(font_size * 0.44))

    max_line_w = 0
    for ln in wrapped:
        bbox = draw.textbbox((0, 0), ln, font=font)
        max_line_w = max(max_line_w, bbox[2] - bbox[0])

    box_w = min(width - 40, max_line_w + pad_x * 2 + 6)
    box_h = len(wrapped) * line_h + pad_y * 2
    box_x = (width - box_w) // 2
    if position == "top":
        box_y = int(height * 0.06)
    elif position == "center":
        box_y = max(16, (height - box_h) // 2)
    else:
        margin_bottom = int(height * (0.08 if width >= height else 0.14))
        box_y = max(20, height - margin_bottom - box_h)

    if style == "studio_bar":
        if bg_opacity > 5:
            draw.rectangle((box_x, box_y, box_x + box_w, box_y + box_h), fill=(17, 17, 17, bg_opacity))
            draw.rectangle((box_x, box_y, box_x + 5, box_y + box_h), fill=(234, 90, 28, 255))
    elif style == "neon_accent":
        pill_alpha = max(180, bg_opacity)
        draw.rectangle((box_x, box_y, box_x + box_w, box_y + box_h), fill=(234, 90, 28, pill_alpha))
        if str(cap.get("text_color") or "").upper() in ("", "#F3F3F3", "#FFFFFF"):
            text_color = (17, 17, 17, 255)

    y = box_y + pad_y
    stroke_w = max(2, font_size // 9) if style == "bold_outline" else 0
    for ln in wrapped:
        bbox = draw.textbbox((0, 0), ln, font=font)
        lw = bbox[2] - bbox[0]
        tx = box_x + (box_w - lw) // 2 + (2 if style == "studio_bar" else 0)
        if style == "minimal":
            draw.text((tx + 2, y + 2), ln, font=font, fill=(0, 0, 0, 190))
            draw.text((tx, y), ln, font=font, fill=text_color)
        elif style == "bold_outline":
            draw.text((tx + 2, y + 3), ln, font=font, fill=(0, 0, 0, 160))
            draw.text((tx, y), ln, font=font, fill=text_color, stroke_width=stroke_w, stroke_fill=(0, 0, 0, 255))
        else:
            draw.text((tx, y), ln, font=font, fill=text_color)
        y += line_h

    img.save(out_png, format="PNG")
    return out_png

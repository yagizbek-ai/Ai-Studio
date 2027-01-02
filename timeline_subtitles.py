"""ASS (Advanced SubStation Alpha) / libass subtitle builder & FFmpeg burner for Prometheus (STUDIO-01)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from process_manager import JobCancelledError, run_managed

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

CAPTION_FONTS: list[dict[str, str]] = [
    {"id": "Segoe UI", "label": "Segoe UI (Modern)", "label_en": "Segoe UI (Modern)"},
    {"id": "Arial", "label": "Arial (Klasik)", "label_en": "Arial (Classic)"},
    {"id": "Impact", "label": "Impact (Güçlü / Reels)", "label_en": "Impact (Bold / Reels)"},
    {"id": "Georgia", "label": "Georgia (Serif)", "label_en": "Georgia (Serif)"},
    {"id": "Verdana", "label": "Verdana (Geniş)", "label_en": "Verdana (Wide)"},
    {"id": "Trebuchet MS", "label": "Trebuchet MS (Yumuşak)", "label_en": "Trebuchet MS (Soft)"},
    {"id": "Consolas", "label": "Consolas (Mono)", "label_en": "Consolas (Mono)"},
]
_VALID_FONT_IDS = {f["id"] for f in CAPTION_FONTS}

CAPTION_ANIMATIONS: list[dict[str, str]] = [
    {"id": "none", "label": "Sabit", "label_en": "Static"},
    {"id": "fade", "label": "Yumuşak Geçiş (Fade)", "label_en": "Fade"},
    {"id": "pop", "label": "Vurgu Pop", "label_en": "Pop"},
    {"id": "karaoke", "label": "Kelime Vurgusu (Karaoke)", "label_en": "Karaoke"},
    {"id": "slide_up", "label": "Aşağıdan Kayma", "label_en": "Slide Up"},
    {"id": "word_pop", "label": "Kelime Pop (Reels)", "label_en": "Word Pop (Reels)"},
]

CAPTION_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "studio_bar",
        "label": "Stüdyo Bant",
        "label_en": "Studio Bar",
        "preview_bg": "#111111",
        "preview_fg": "#F3F3F3",
        "preview_accent": "#F06A38",
        "props": {
            "style": "studio_bar",
            "animation": "fade",
            "font_family": "Segoe UI",
            "font_scale": 1.0,
            "text_color": "#F3F3F3",
            "highlight_color": "#F06A38",
            "outline_color": "#000000",
            "outline_width": 0.0,
            "shadow_depth": 0.0,
            "bg_color": "#111111",
            "bg_opacity": 82,
            "position": "bottom",
            "alignment": "center",
            "bold": True,
            "italic": False,
            "uppercase": False,
        },
    },
    {
        "id": "viral_reels",
        "label": "Viral Reels",
        "label_en": "Viral Reels",
        "preview_bg": "#0B0D12",
        "preview_fg": "#FFFFFF",
        "preview_accent": "#FACC15",
        "props": {
            "style": "bold_outline",
            "animation": "word_pop",
            "font_family": "Impact",
            "font_scale": 1.15,
            "text_color": "#FFFFFF",
            "highlight_color": "#FACC15",
            "outline_color": "#000000",
            "outline_width": 4.0,
            "shadow_depth": 2.2,
            "bg_color": "#000000",
            "bg_opacity": 0,
            "position": "bottom",
            "alignment": "center",
            "bold": True,
            "italic": False,
            "uppercase": True,
        },
    },
    {
        "id": "karaoke_gold",
        "label": "Karaoke Altın",
        "label_en": "Gold Karaoke",
        "preview_bg": "#181B22",
        "preview_fg": "#FFFFFF",
        "preview_accent": "#FACC15",
        "props": {
            "style": "bold_outline",
            "animation": "karaoke",
            "font_family": "Segoe UI",
            "font_scale": 1.1,
            "text_color": "#FFFFFF",
            "highlight_color": "#FACC15",
            "outline_color": "#000000",
            "outline_width": 3.2,
            "shadow_depth": 1.8,
            "bg_color": "#000000",
            "bg_opacity": 0,
            "position": "bottom",
            "alignment": "center",
            "bold": True,
            "italic": False,
            "uppercase": False,
        },
    },
    {
        "id": "pop_coral",
        "label": "Mercan Pop",
        "label_en": "Coral Pop",
        "preview_bg": "#F06A38",
        "preview_fg": "#111111",
        "preview_accent": "#FFFFFF",
        "props": {
            "style": "neon_accent",
            "animation": "pop",
            "font_family": "Arial",
            "font_scale": 1.05,
            "text_color": "#111111",
            "highlight_color": "#FFFFFF",
            "outline_color": "#000000",
            "outline_width": 0.0,
            "shadow_depth": 0.0,
            "bg_color": "#F06A38",
            "bg_opacity": 95,
            "position": "bottom",
            "alignment": "center",
            "bold": True,
            "italic": False,
            "uppercase": False,
        },
    },
    {
        "id": "cinema_clean",
        "label": "Sinematik Minimal",
        "label_en": "Cinema Minimal",
        "preview_bg": "#161A24",
        "preview_fg": "#F8FAFC",
        "preview_accent": "#94A3B8",
        "props": {
            "style": "minimal",
            "animation": "fade",
            "font_family": "Georgia",
            "font_scale": 0.95,
            "text_color": "#F8FAFC",
            "highlight_color": "#FACC15",
            "outline_color": "#000000",
            "outline_width": 0.6,
            "shadow_depth": 2.5,
            "bg_color": "#000000",
            "bg_opacity": 0,
            "position": "bottom",
            "alignment": "center",
            "bold": False,
            "italic": False,
            "uppercase": False,
        },
    },
    {
        "id": "news_ticker",
        "label": "Haber / Belgesel",
        "label_en": "Documentary Bar",
        "preview_bg": "#0F172A",
        "preview_fg": "#F3F3F3",
        "preview_accent": "#38BDF8",
        "props": {
            "style": "studio_bar",
            "animation": "slide_up",
            "font_family": "Verdana",
            "font_scale": 0.95,
            "text_color": "#F3F3F3",
            "highlight_color": "#38BDF8",
            "outline_color": "#000000",
            "outline_width": 0.0,
            "shadow_depth": 0.0,
            "bg_color": "#0F172A",
            "bg_opacity": 90,
            "position": "bottom",
            "alignment": "left",
            "bold": True,
            "italic": False,
            "uppercase": False,
        },
    },
    {
        "id": "cyber_glow",
        "label": "Neon Vurgu",
        "label_en": "Neon Accent",
        "preview_bg": "#0F172A",
        "preview_fg": "#38BDF8",
        "preview_accent": "#F472B6",
        "props": {
            "style": "bold_outline",
            "animation": "pop",
            "font_family": "Trebuchet MS",
            "font_scale": 1.05,
            "text_color": "#38BDF8",
            "highlight_color": "#F472B6",
            "outline_color": "#0F172A",
            "outline_width": 3.5,
            "shadow_depth": 2.0,
            "bg_color": "#0F172A",
            "bg_opacity": 0,
            "position": "bottom",
            "alignment": "center",
            "bold": True,
            "italic": False,
            "uppercase": True,
        },
    },
    {
        "id": "mono_code",
        "label": "Teknik Mono",
        "label_en": "Tech Mono",
        "preview_bg": "#111111",
        "preview_fg": "#4ADE80",
        "preview_accent": "#22C55E",
        "props": {
            "style": "studio_bar",
            "animation": "fade",
            "font_family": "Consolas",
            "font_scale": 0.95,
            "text_color": "#4ADE80",
            "highlight_color": "#FFFFFF",
            "outline_color": "#000000",
            "outline_width": 0.0,
            "shadow_depth": 0.0,
            "bg_color": "#111111",
            "bg_opacity": 88,
            "position": "bottom",
            "alignment": "center",
            "bold": True,
            "italic": False,
            "uppercase": False,
        },
    },
]
_TEMPLATE_MAP = {t["id"]: t for t in CAPTION_TEMPLATES}


def apply_caption_template(cap: dict[str, Any], template_id: str) -> dict[str, Any]:
    """Merge a CAPTION_TEMPLATES preset onto a caption dict while preserving timing & text."""
    out = dict(cap)
    tpl = _TEMPLATE_MAP.get((template_id or "studio_bar").strip().lower()) or CAPTION_TEMPLATES[0]
    for key, val in tpl["props"].items():
        out[key] = val
    out["template_id"] = tpl["id"]
    return out


def _clamp(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, num))


def hex_to_ass_color(hex_color: str, opacity_pct: float = 100.0) -> str:
    """Convert #RRGGBB + opacity (0..100) into ASS &HAABBGGRR color string."""
    cleaned = (hex_color or "").strip()
    if not _HEX_COLOR_RE.match(cleaned):
        cleaned = "#F3F3F3"
    rr = int(cleaned[1:3], 16)
    gg = int(cleaned[3:5], 16)
    bb = int(cleaned[5:7], 16)
    alpha_pct = _clamp(opacity_pct, 0.0, 100.0, 100.0)
    # ASS alpha: 00 = fully opaque, FF = fully transparent
    aa = int(round((100.0 - alpha_pct) * 2.55))
    aa = max(0, min(255, aa))
    return f"&H{aa:02X}{bb:02X}{gg:02X}{rr:02X}"


def format_ass_time(seconds: float) -> str:
    """Format seconds into ASS timestamp H:MM:SS.cs."""
    total_cs = max(0, int(round(float(seconds) * 100.0)))
    cs = total_cs % 100
    total_s = total_cs // 100
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def escape_ass_text(text: str) -> str:
    """Escape characters that collide with ASS override syntax and preserve newlines."""
    s = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    s = s.replace("\\", "＼").replace("{", "（").replace("}", "）")
    s = s.replace("\n", "\\N")
    return s


def escape_ffmpeg_ass_path(path: Path) -> str:
    """Escape a filesystem path for FFmpeg's libass filter filename='...' option on Windows."""
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def get_caption_metrics(width: int, height: int, cap: dict[str, Any]) -> dict[str, Any]:
    """Compute deterministic layout metrics shared conceptually with preview CSS."""
    font_scale = _clamp(cap.get("font_scale"), 0.6, 2.0, 1.0)
    base_size = max(20, int(min(width, height) * (0.044 if width >= height else 0.048)))
    font_size = max(16, int(round(base_size * font_scale)))
    position = str(cap.get("position") or "bottom").strip().lower()
    if position not in ("top", "center", "bottom"):
        position = "bottom"
    align_h = str(cap.get("alignment") or "center").strip().lower()
    if align_h not in ("left", "center", "right"):
        align_h = "center"

    if position == "top":
        ass_align = {"left": 7, "center": 8, "right": 9}[align_h]
        margin_v = int(height * 0.06)
        anchor_y = margin_v + font_size
    elif position == "center":
        ass_align = {"left": 4, "center": 5, "right": 6}[align_h]
        margin_v = 0
        anchor_y = height // 2
    else:
        ass_align = {"left": 1, "center": 2, "right": 3}[align_h]
        margin_v = int(height * (0.08 if width >= height else 0.14))
        anchor_y = max(20, height - margin_v)

    margin_h = max(24, int(width * 0.08))
    if align_h == "left":
        anchor_x = margin_h
    elif align_h == "right":
        anchor_x = max(margin_h, width - margin_h)
    else:
        anchor_x = width // 2

    return {
        "font_size": font_size,
        "position": position,
        "alignment": align_h,
        "ass_align": ass_align,
        "margin_v": margin_v,
        "margin_h": margin_h,
        "anchor_x": anchor_x,
        "anchor_y": anchor_y,
    }


def _resolve_style_props(cap: dict[str, Any]) -> dict[str, Any]:
    style = str(cap.get("style") or "studio_bar").strip().lower()
    if style not in ("studio_bar", "bold_outline", "neon_accent", "minimal"):
        style = "studio_bar"

    raw_font = str(cap.get("font_family") or "Segoe UI").strip()
    font_name = raw_font if raw_font in _VALID_FONT_IDS else "Segoe UI"
    raw_text_color = str(cap.get("text_color") or "#F3F3F3").strip()
    bg_opacity = _clamp(cap.get("bg_opacity"), 0.0, 100.0, 82.0)

    primary_hex = raw_text_color if _HEX_COLOR_RE.match(raw_text_color) else "#F3F3F3"
    secondary_hex = str(cap.get("highlight_color") or "#F06A38").strip()
    if not _HEX_COLOR_RE.match(secondary_hex):
        secondary_hex = "#F06A38"

    outline_hex = str(cap.get("outline_color") or "#000000").strip()
    if not _HEX_COLOR_RE.match(outline_hex):
        outline_hex = "#000000"

    bold = -1 if cap.get("bold", True) else 0
    italic = -1 if cap.get("italic", False) else 0

    if style == "studio_bar":
        bg_hex = str(cap.get("bg_color") or "#111111").strip()
        if not _HEX_COLOR_RE.match(bg_hex):
            bg_hex = "#111111"
        border_style = 3
        outline_w = _clamp(cap.get("outline_width"), 0.0, 16.0, 10.0)
        shadow_d = _clamp(cap.get("shadow_depth"), 0.0, 8.0, 0.0)
        outline_col = hex_to_ass_color(bg_hex, bg_opacity)
        back_col = hex_to_ass_color(bg_hex, bg_opacity)
    elif style == "neon_accent":
        bg_hex = str(cap.get("bg_color") or "#F06A38").strip()
        if not _HEX_COLOR_RE.match(bg_hex):
            bg_hex = "#F06A38"
        if raw_text_color.upper() in ("", "#F3F3F3", "#FFFFFF"):
            primary_hex = "#111111"
        border_style = 3
        pill_op = max(72.0, bg_opacity)
        outline_w = _clamp(cap.get("outline_width"), 0.0, 16.0, 10.0)
        shadow_d = _clamp(cap.get("shadow_depth"), 0.0, 8.0, 0.0)
        outline_col = hex_to_ass_color(bg_hex, pill_op)
        back_col = hex_to_ass_color(bg_hex, pill_op)
        secondary_hex = "#FFFFFF"
    elif style == "bold_outline":
        border_style = 1
        outline_w = _clamp(cap.get("outline_width"), 0.5, 10.0, 3.5)
        shadow_d = _clamp(cap.get("shadow_depth"), 0.0, 8.0, 2.0)
        outline_col = hex_to_ass_color(outline_hex, 100.0)
        back_col = hex_to_ass_color("#000000", 65.0)
    else:  # minimal
        border_style = 1
        outline_w = _clamp(cap.get("outline_width"), 0.0, 6.0, 0.8)
        shadow_d = _clamp(cap.get("shadow_depth"), 0.0, 8.0, 2.4)
        outline_col = hex_to_ass_color("#000000", 72.0)
        back_col = hex_to_ass_color("#000000", 78.0)

    return {
        "style": style,
        "font_name": font_name,
        "primary_col": hex_to_ass_color(primary_hex, 100.0),
        "secondary_col": hex_to_ass_color(secondary_hex, 100.0),
        "outline_col": outline_col,
        "back_col": back_col,
        "bold": bold,
        "italic": italic,
        "border_style": border_style,
        "outline_w": outline_w,
        "shadow_d": shadow_d,
    }


def _apply_animation_tags(
    text: str,
    animation: str,
    duration_sec: float,
    metrics: dict[str, Any],
) -> str:
    anim = (animation or "none").strip().lower()
    if anim == "fade":
        return f"{{\\fad(160,160)}}{text}"
    if anim == "pop":
        return (
            "{\\fscx78\\fscy78\\t(0,130,\\fscx106\\fscy106)"
            f"\\t(130,220,\\fscx100\\fscy100)}}{text}"
        )
    if anim == "slide_up":
        ax = int(metrics["anchor_x"])
        ay = int(metrics["anchor_y"])
        return f"{{\\fad(120,120)\\move({ax},{ay + 24},{ax},{ay},0,180)}}{text}"
    if anim == "karaoke":
        words = [w for w in text.split(" ") if w]
        if not words:
            return text
        total_cs = max(len(words) * 6, int(round(max(0.3, duration_sec) * 100.0)))
        weights = [max(2, len(w)) for w in words]
        w_sum = float(sum(weights))
        allocated = 0
        parts: list[str] = []
        for idx, (word, weight) in enumerate(zip(words, weights)):
            if idx == len(words) - 1:
                dur_cs = max(4, total_cs - allocated)
            else:
                dur_cs = max(4, int(round(total_cs * (weight / w_sum))))
                allocated += dur_cs
            parts.append(f"{{\\kf{dur_cs}}}{word}")
        return " ".join(parts)
    if anim == "word_pop":
        words = [w for w in text.split(" ") if w]
        if not words:
            return text
        total_ms = max(len(words) * 90, int(round(max(0.3, duration_sec) * 1000.0)))
        weights = [max(2, len(w)) for w in words]
        w_sum = float(sum(weights))
        cursor_ms = 0
        parts = []
        for idx, (word, weight) in enumerate(zip(words, weights)):
            t0 = max(0, cursor_ms)
            t1 = t0 + 1
            t2 = t0 + 130
            parts.append(
                f"{{\\alpha&HFF&\\t({t0},{t1},\\alpha&H00&\\fscx114\\fscy114)"
                f"\\t({t1},{t2},\\fscx100\\fscy100)}}{word}"
            )
            cursor_ms += max(60, int(round(total_ms * (weight / w_sum))))
        return " ".join(parts)
    return text


def build_ass_document(
    captions: list[dict[str, Any]],
    width: int,
    height: int,
    max_dur: float,
) -> tuple[str, int]:
    """Generate a UTF-8 ASS script document from timeline T1 caption entries."""
    styles_lines: list[str] = []
    event_lines: list[str] = []

    valid_idx = 0
    for cap in (captions or [])[:40]:
        if not isinstance(cap, dict):
            continue
        raw_text = str(cap.get("text") or "").strip()
        if not raw_text:
            continue
        if cap.get("uppercase"):
            raw_text = raw_text.upper()
        cs = max(0.0, float(cap.get("start_sec") or 0.0))
        if cs >= max_dur:
            continue
        ce = float(cap.get("end_sec") or (cs + 3.0))
        ce = max(cs + 0.3, min(max_dur, ce))

        metrics = get_caption_metrics(width, height, cap)
        sp = _resolve_style_props(cap)
        style_name = f"Cap{valid_idx:02d}"

        styles_lines.append(
            f"Style: {style_name},{sp['font_name']},{metrics['font_size']},"
            f"{sp['primary_col']},{sp['secondary_col']},{sp['outline_col']},{sp['back_col']},"
            f"{sp['bold']},{sp['italic']},0,0,100,100,0,0,"
            f"{sp['border_style']},{sp['outline_w']:.1f},{sp['shadow_d']:.1f},"
            f"{metrics['ass_align']},{metrics['margin_h']},{metrics['margin_h']},{metrics['margin_v']},1"
        )

        safe_text = escape_ass_text(raw_text)
        tagged_text = _apply_animation_tags(
            safe_text,
            str(cap.get("animation") or "none"),
            ce - cs,
            metrics,
        )
        event_lines.append(
            f"Dialogue: 0,{format_ass_time(cs)},{format_ass_time(ce)},{style_name},,0,0,0,,{tagged_text}"
        )
        valid_idx += 1

    header = [
        "[Script Info]",
        "Title: Prometheus STUDIO-01 Captions",
        "ScriptType: v4.00+",
        f"PlayResX: {int(width)}",
        f"PlayResY: {int(height)}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        *styles_lines,
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        *event_lines,
        "",
    ]
    return "\n".join(header), valid_idx


def _fallback_burn_png_captions(
    input_video: Path,
    captions: list[dict[str, Any]],
    width: int,
    height: int,
    max_dur: float,
    out_path: Path,
    ffmpeg_exe: str,
    tmp_dir: Path,
) -> tuple[Path, int]:
    """Fallback to Pillow PNG overlays if libass is unavailable in the host FFmpeg build."""
    from timeline_fx import render_styled_caption_png

    valid_caps: list[tuple[Path, float, float]] = []
    for idx, cap in enumerate((captions or [])[:40]):
        txt = str(cap.get("text") or "").strip()
        if not txt:
            continue
        cs = max(0.0, float(cap.get("start_sec") or 0.0))
        ce = float(cap.get("end_sec") or (cs + 3.0))
        ce = max(cs + 0.3, min(max_dur, ce))
        if cs >= max_dur:
            continue
        png_p = tmp_dir / f"cap_fb_{idx:02d}.png"
        render_styled_caption_png(cap, width, height, png_p)
        valid_caps.append((png_p, cs, ce))

    if not valid_caps:
        return input_video, 0

    cmd = [ffmpeg_exe, "-y", "-i", str(input_video)]
    for png_p, _, _ in valid_caps:
        cmd += ["-i", str(png_p)]
    fparts: list[str] = []
    cur_lbl = "[0:v]"
    for i, (_, cs, ce) in enumerate(valid_caps):
        nxt_lbl = f"[cv{i}]" if i < len(valid_caps) - 1 else "[vout]"
        fparts.append(
            f"{cur_lbl}[{i + 1}:v]overlay=0:0:enable='between(t,{cs:.2f},{ce:.2f})'{nxt_lbl}"
        )
        cur_lbl = nxt_lbl
    cmd += [
        "-filter_complex",
        ";".join(fparts),
        "-map",
        "[vout]",
        "-map",
        "0:a:0?",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    proc = run_managed(cmd, category="timeline", label="burn_png_captions", timeout=240)
    if proc.returncode != 0 or not out_path.is_file():
        err_txt = (proc.stderr or b"").decode("utf-8", errors="ignore").strip()[-240:]
        raise RuntimeError(f"Altyazı gömme hatası: {err_txt}")
    return out_path, len(valid_caps)


def burn_ass_subtitles(
    input_video: Path,
    captions: list[dict[str, Any]],
    width: int,
    height: int,
    max_dur: float,
    out_path: Path,
    ffmpeg_exe: str,
    tmp_dir: Path,
) -> tuple[Path, int]:
    """Burn T1 captions via FFmpeg libass (DirectWrite on Windows, zero fontsdir stall)."""
    ass_doc, count = build_ass_document(captions, width, height, max_dur)
    if count == 0:
        return input_video, 0

    ass_path = tmp_dir / "captions.ass"
    ass_path.write_text(ass_doc, encoding="utf-8-sig")
    esc_path = escape_ffmpeg_ass_path(ass_path)
    # Intentionally omit fontsdir='C:/Windows/Fonts' so Windows libass uses DirectWrite quickly (~0.2s)
    vf = f"ass=filename='{esc_path}'"

    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(input_video),
        "-vf",
        vf,
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    try:
        proc = run_managed(
            cmd,
            category="timeline",
            label="burn_ass_subtitles",
            timeout=240,
            temp_paths=[ass_path, out_path],
        )
        if proc.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 256:
            return out_path, count
    except JobCancelledError:
        raise
    except Exception:
        pass

    return _fallback_burn_png_captions(
        input_video, captions, width, height, max_dur, out_path, ffmpeg_exe, tmp_dir
    )

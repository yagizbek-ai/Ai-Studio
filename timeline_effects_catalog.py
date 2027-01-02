"""Modular catalog of FFmpeg xfade transitions and visual clip effects for MOD-02T Timeline."""

from __future__ import annotations

from typing import Any


TRANSITION_CATEGORIES: list[dict[str, str]] = [
    {"id": "all", "label": "Tümü", "label_en": "All"},
    {"id": "basic", "label": "Temel", "label_en": "Basic"},
    {"id": "slide", "label": "Kaydırma", "label_en": "Slide"},
    {"id": "wipe", "label": "Silme", "label_en": "Wipe"},
    {"id": "camera", "label": "Kamera", "label_en": "Camera"},
    {"id": "creative", "label": "Yaratıcı", "label_en": "Creative"},
]

TIMELINE_TRANSITIONS: list[dict[str, str]] = [
    # Basic
    {"id": "cut", "label": "Kesme", "label_en": "Cut", "category": "basic", "icon": "|", "preview_kind": "cut"},
    {"id": "fade", "label": "Kararma", "label_en": "Fade", "category": "basic", "icon": "◐", "preview_kind": "fade"},
    {"id": "dissolve", "label": "Eritme", "label_en": "Dissolve", "category": "basic", "icon": "▒", "preview_kind": "fade"},
    {"id": "fadeblack", "label": "Siyaha Geçiş", "label_en": "Fade Black", "category": "basic", "icon": "■", "preview_kind": "dip_black"},
    {"id": "fadewhite", "label": "Beyaza Geçiş", "label_en": "Fade White", "category": "basic", "icon": "□", "preview_kind": "dip_white"},
    {"id": "fadegrays", "label": "Griye Geçiş", "label_en": "Fade Grays", "category": "basic", "icon": "▣", "preview_kind": "dip_gray"},
    # Slide
    {"id": "slideleft", "label": "Sola Kaydır", "label_en": "Slide Left", "category": "slide", "icon": "←", "preview_kind": "slide_l"},
    {"id": "slideright", "label": "Sağa Kaydır", "label_en": "Slide Right", "category": "slide", "icon": "→", "preview_kind": "slide_r"},
    {"id": "slideup", "label": "Yukarı Kaydır", "label_en": "Slide Up", "category": "slide", "icon": "↑", "preview_kind": "slide_u"},
    {"id": "slidedown", "label": "Aşağı Kaydır", "label_en": "Slide Down", "category": "slide", "icon": "↓", "preview_kind": "slide_d"},
    {"id": "smoothleft", "label": "Akıcı Sol", "label_en": "Smooth Left", "category": "slide", "icon": "⇐", "preview_kind": "slide_l"},
    {"id": "smoothright", "label": "Akıcı Sağ", "label_en": "Smooth Right", "category": "slide", "icon": "⇒", "preview_kind": "slide_r"},
    {"id": "smoothup", "label": "Yukarı Akış", "label_en": "Smooth Up", "category": "slide", "icon": "⇑", "preview_kind": "slide_u"},
    {"id": "smoothdown", "label": "Aşağı Akış", "label_en": "Smooth Down", "category": "slide", "icon": "⇓", "preview_kind": "slide_d"},
    # Wipe
    {"id": "wipeleft", "label": "Sola Silme", "label_en": "Wipe Left", "category": "wipe", "icon": "◧", "preview_kind": "wipe_l"},
    {"id": "wiperight", "label": "Sağa Silme", "label_en": "Wipe Right", "category": "wipe", "icon": "◨", "preview_kind": "wipe_r"},
    {"id": "wipeup", "label": "Yukarı Silme", "label_en": "Wipe Up", "category": "wipe", "icon": "⬒", "preview_kind": "wipe_u"},
    {"id": "wipedown", "label": "Aşağı Silme", "label_en": "Wipe Down", "category": "wipe", "icon": "⬓", "preview_kind": "wipe_d"},
    {"id": "coverleft", "label": "Sola Ört", "label_en": "Cover Left", "category": "wipe", "icon": "◫", "preview_kind": "cover_l"},
    {"id": "revealright", "label": "Sağa Aç", "label_en": "Reveal Right", "category": "wipe", "icon": "◫", "preview_kind": "wipe_r"},
    {"id": "horzopen", "label": "Yatay Perde", "label_en": "Horz Open", "category": "wipe", "icon": "↔", "preview_kind": "curtain_h"},
    {"id": "vertopen", "label": "Dikey Perde", "label_en": "Vert Open", "category": "wipe", "icon": "↕", "preview_kind": "curtain_v"},
    # Camera
    {"id": "zoomin", "label": "Yakınlaşma", "label_en": "Zoom In", "category": "camera", "icon": "⊕", "preview_kind": "zoom"},
    {"id": "circleopen", "label": "Daire Açılış", "label_en": "Circle Open", "category": "camera", "icon": "◎", "preview_kind": "circle_open"},
    {"id": "circleclose", "label": "Daire Kapanış", "label_en": "Circle Close", "category": "camera", "icon": "◉", "preview_kind": "circle_close"},
    {"id": "radial", "label": "Dairesel Tarama", "label_en": "Radial", "category": "camera", "icon": "◔", "preview_kind": "radial"},
    {"id": "rectcrop", "label": "Kare Kırpma", "label_en": "Rect Crop", "category": "camera", "icon": "⊞", "preview_kind": "rect"},
    {"id": "squeezeh", "label": "Yatay Sıkıştır", "label_en": "Squeeze H", "category": "camera", "icon": "⇔", "preview_kind": "squeeze"},
    # Creative
    {"id": "hblur", "label": "Hareket Bulanıklığı", "label_en": "Motion Blur", "category": "creative", "icon": "≋", "preview_kind": "blur"},
    {"id": "pixelize", "label": "Pikselleşme", "label_en": "Pixelize", "category": "creative", "icon": "▦", "preview_kind": "pixel"},
    {"id": "hlwind", "label": "Rüzgar Sola", "label_en": "Wind Left", "category": "creative", "icon": "«", "preview_kind": "wind_l"},
    {"id": "hrwind", "label": "Rüzgar Sağa", "label_en": "Wind Right", "category": "creative", "icon": "»", "preview_kind": "wind_r"},
    {"id": "diagtl", "label": "Çapraz Geçiş", "label_en": "Diagonal", "category": "creative", "icon": "◩", "preview_kind": "diag"},
    {"id": "hlslice", "label": "Dilim Geçiş", "label_en": "Slice", "category": "creative", "icon": "☰", "preview_kind": "slice"},
]

VALID_TRANSITIONS: set[str] = {t["id"] for t in TIMELINE_TRANSITIONS}

EFFECT_CATEGORIES: list[dict[str, str]] = [
    {"id": "all", "label": "Tümü", "label_en": "All"},
    {"id": "cinema", "label": "Sinema", "label_en": "Cinema"},
    {"id": "glitch", "label": "Glitch & Retro", "label_en": "Glitch & Retro"},
    {"id": "motion", "label": "Hareket", "label_en": "Motion"},
    {"id": "stylize", "label": "Stilize", "label_en": "Stylize"},
]

CLIP_EFFECT_PRESETS: list[dict[str, str]] = [
    {
        "id": "none",
        "label": "Efekt Yok",
        "label_en": "None",
        "category": "all",
        "badge": "—",
        "desc_tr": "Ham görüntü",
        "desc_en": "Original clean image",
    },
    # Cinema
    {
        "id": "letterbox",
        "label": "Sinema 2.35:1",
        "label_en": "Cinema Bars",
        "category": "cinema",
        "badge": "2.35",
        "desc_tr": "Üst ve alt sinema bandı",
        "desc_en": "Top & bottom anamorphic bars",
    },
    {
        "id": "film_grain",
        "label": "Film Greni",
        "label_en": "Film Grain",
        "category": "cinema",
        "badge": "35MM",
        "desc_tr": "Analog 35mm film dokusu",
        "desc_en": "Analog 35mm noise texture",
    },
    {
        "id": "sepia_old",
        "label": "Eski Film 1920",
        "label_en": "Vintage 1920",
        "category": "cinema",
        "badge": "1920",
        "desc_tr": "Sepya ton, gren ve vinyet",
        "desc_en": "Sepia tone, grain & vignette",
    },
    {
        "id": "dream_glow",
        "label": "Rüya Parlaması",
        "label_en": "Dream Glow",
        "category": "cinema",
        "badge": "GLOW",
        "desc_tr": "Yumuşak sinematik ışık yayılımı",
        "desc_en": "Soft glowing cinema highlight",
    },
    {
        "id": "soft_vignette",
        "label": "Odak Vinyet",
        "label_en": "Spotlight Vignette",
        "category": "cinema",
        "badge": "VIG",
        "desc_tr": "Kenarları karartan derin odak",
        "desc_en": "Edge darkening focal frame",
    },
    # Glitch & Retro
    {
        "id": "rgb_split",
        "label": "RGB Glitch",
        "label_en": "Chromatic Split",
        "category": "glitch",
        "badge": "RGB",
        "desc_tr": "Kırmızı/mavi kanal ayrışması",
        "desc_en": "Red/blue channel offset glitch",
    },
    {
        "id": "vhs_retro",
        "label": "VHS Retro",
        "label_en": "VHS Tape",
        "category": "glitch",
        "badge": "VHS",
        "desc_tr": "Tarama çizgili 90'lar kaset görünümü",
        "desc_en": "90s scanline tape aesthetic",
    },
    {
        "id": "pixel_art",
        "label": "Piksel Mozaik",
        "label_en": "Pixelate",
        "category": "glitch",
        "badge": "8BIT",
        "desc_tr": "Retro piksel blok efekti",
        "desc_en": "Retro pixel mosaic blocks",
    },
    # Motion
    {
        "id": "camera_shake",
        "label": "Kamera Sarsıntısı",
        "label_en": "Handheld Shake",
        "category": "motion",
        "badge": "SHK",
        "desc_tr": "Dinamik el kamerası hareketi",
        "desc_en": "Dynamic handheld camera motion",
    },
    {
        "id": "flash_pulse",
        "label": "Flaş Giriş",
        "label_en": "White Flash In",
        "category": "motion",
        "badge": "FLS",
        "desc_tr": "Parlak beyaz flaş açılışı",
        "desc_en": "Bright white flash intro",
    },
    {
        "id": "beat_pulse",
        "label": "Ritim Parlama",
        "label_en": "Beat Pulse",
        "category": "motion",
        "badge": "BPM",
        "desc_tr": "Ritmik ışık nabız dalgası",
        "desc_en": "Rhythmic brightness pulse wave",
    },
    {
        "id": "breath_vignette",
        "label": "Nabız Vinyet",
        "label_en": "Breathing Vignette",
        "category": "motion",
        "badge": "BRH",
        "desc_tr": "Yavaşça nefes alan odak halkası",
        "desc_en": "Animated breathing focus vignette",
    },
    # Stylize
    {
        "id": "cyber_neon",
        "label": "Siber Neon",
        "label_en": "Cyber Neon",
        "category": "stylize",
        "badge": "NEON",
        "desc_tr": "Yüksek doygunluk ve neon kontrast",
        "desc_en": "Punchy neon contrast & tint",
    },
    {
        "id": "sketch_edge",
        "label": "Çizim Kenar",
        "label_en": "Sketch Edge",
        "category": "stylize",
        "badge": "EDGE",
        "desc_tr": "Renkli kontur çizim efekti",
        "desc_en": "Color-mixed edge contour sketch",
    },
    {
        "id": "negative",
        "label": "Negatif",
        "label_en": "Invert",
        "category": "stylize",
        "badge": "NEG",
        "desc_tr": "Ters çevrilmiş film negatif renkleri",
        "desc_en": "Inverted film negative colors",
    },
    {
        "id": "thermal",
        "label": "Termal Isı",
        "label_en": "Thermal Vision",
        "category": "stylize",
        "badge": "HEAT",
        "desc_tr": "Kızılötesi termal renk dönüşümü",
        "desc_en": "Infrared thermal hue shift",
    },
]

_VALID_EFFECTS: set[str] = {e["id"] for e in CLIP_EFFECT_PRESETS}


def get_timeline_transitions() -> list[dict[str, str]]:
    return [dict(t) for t in TIMELINE_TRANSITIONS]


def get_effect_presets() -> list[dict[str, str]]:
    return [dict(e) for e in CLIP_EFFECT_PRESETS]


def _clamp(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default
    if num != num:
        return default
    return max(lo, min(hi, num))


def _even(n: float) -> int:
    v = int(round(n))
    return v if v % 2 == 0 else v + 1


def build_clip_effect_filters(
    cfg: dict[str, Any] | None,
    target_w: int,
    target_h: int,
    out_dur: float,
) -> list[str]:
    """Return FFmpeg-verified linear single-input video filters for the clip's effect_preset."""
    if not isinstance(cfg, dict):
        return []
    fx_id = str(cfg.get("effect_preset") or "none").strip().lower()
    if not fx_id or fx_id == "none" or fx_id not in _VALID_EFFECTS:
        return []

    intensity = _clamp(cfg.get("effect_intensity"), 0.1, 1.0, 0.7)
    even_w = max(16, _even(target_w))
    even_h = max(16, _even(target_h))
    dur = max(0.25, float(out_dur or 3.0))

    if fx_id == "letterbox":
        ratio = 0.07 + 0.08 * intensity
        bar_h = max(6, int(round(even_h * ratio)))
        return [
            f"drawbox=x=0:y=0:w=iw:h={bar_h}:color=black@1:t=fill",
            f"drawbox=x=0:y=ih-{bar_h}:w=iw:h={bar_h}:color=black@1:t=fill",
        ]

    if fx_id == "film_grain":
        strength = max(4, min(36, int(round(6 + 24 * intensity))))
        return [f"noise=alls={strength}:allf=t+u"]

    if fx_id == "sepia_old":
        strength = max(4, min(28, int(round(5 + 18 * intensity))))
        angle = 0.35 + 0.45 * intensity
        return [
            "colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131",
            f"noise=alls={strength}:allf=t+u",
            f"vignette=angle={angle:.2f}",
        ]

    if fx_id == "dream_glow":
        amt = 0.35 + 0.65 * intensity
        br = 0.02 + 0.05 * intensity
        sa = 1.08 + 0.16 * intensity
        return [
            f"unsharp=7:7:-{amt:.2f}:7:7:0.0",
            f"eq=brightness={br:.3f}:contrast=1.06:saturation={sa:.2f}",
        ]

    if fx_id == "soft_vignette":
        angle = 0.40 + 0.55 * intensity
        return [f"vignette=angle={angle:.2f}"]

    if fx_id == "rgb_split":
        shift = max(2, min(14, int(round(2 + 10 * intensity))))
        rv = max(1, min(6, int(round(1 + 4 * intensity))))
        return [f"rgbashift=rh={shift}:bh=-{shift}:rv={rv}"]

    if fx_id == "vhs_retro":
        shift = max(2, min(8, int(round(2 + 5 * intensity))))
        strength = max(6, min(26, int(round(6 + 14 * intensity))))
        return [
            f"rgbashift=rh={shift}:bh=-{shift}",
            "eq=contrast=0.96:saturation=0.82:brightness=0.03",
            f"noise=alls={strength}:allf=t+u",
            "drawgrid=w=0:h=4:t=1:c=black@0.22",
        ]

    if fx_id == "pixel_art":
        div = max(4, min(24, int(round(4 + 14 * intensity))))
        return [
            f"scale=max(16\\,iw/{div}):max(16\\,ih/{div}):flags=neighbor",
            f"scale={even_w}:{even_h}:flags=neighbor",
        ]

    if fx_id == "camera_shake":
        ow = max(even_w + 8, _even(even_w * 1.08))
        oh = max(even_h + 8, _even(even_h * 1.08))
        max_x = max(1, (ow - even_w) // 2 - 1)
        max_y = max(1, (oh - even_h) // 2 - 1)
        amp_x = max(1, min(max_x, int(round(max_x * (0.35 + 0.65 * intensity)))))
        amp_y = max(1, min(max_y, int(round(max_y * (0.30 + 0.65 * intensity)))))
        return [
            f"scale={ow}:{oh}:flags=lanczos",
            f"crop=w={even_w}:h={even_h}:x=(iw-{even_w})/2+{amp_x}*sin(t*22):y=(ih-{even_h})/2+{amp_y}*cos(t*17)",
        ]

    if fx_id == "flash_pulse":
        flash_d = min(dur * 0.45, 0.18 + 0.52 * intensity)
        return [f"fade=t=in:st=0:d={flash_d:.3f}:color=white"]

    if fx_id == "beat_pulse":
        amp = 0.45 + 1.55 * intensity
        return [f"hue=b={amp:.2f}*sin(t*7)"]

    if fx_id == "breath_vignette":
        amp = 0.12 + 0.25 * intensity
        return [f"vignette=angle=0.55+{amp:.2f}*sin(t*4.5):eval=frame"]

    if fx_id == "cyber_neon":
        co = 1.12 + 0.22 * intensity
        sa = 1.25 + 0.55 * intensity
        return [
            f"eq=contrast={co:.2f}:saturation={sa:.2f}",
            "colorchannelmixer=rr=1.08:gg=0.94:bb=1.18",
        ]

    if fx_id == "sketch_edge":
        low = max(0.04, min(0.22, 0.14 - 0.08 * intensity))
        high = max(0.18, min(0.50, 0.36 - 0.10 * intensity))
        return [f"edgedetect=low={low:.2f}:high={high:.2f}:mode=colormix"]

    if fx_id == "negative":
        return ["negate"]

    if fx_id == "thermal":
        hue = int(round(120 + 55 * intensity))
        return [f"hue=h={hue}:s=1.8", "eq=contrast=1.25"]

    return []

"""Modular FFmpeg V2+ Picture-in-Picture (video & photo overlay) compositor for MOD-02T Timeline."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Callable

from audio_engine import probe_media_info
from timeline_effects_catalog import build_clip_effect_filters
from timeline_fx import _FILTER_MAP

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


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


def collect_overlay_audio_tracks(
    overlays: list[dict[str, Any]] | None,
    base_dur: float,
    validate_fn: Callable[[str, set[str]], Path],
    allowed_exts: set[str],
) -> list[dict[str, Any]]:
    """Return normalized audio track descriptors for unmuted video overlays with audio."""
    out: list[dict[str, Any]] = []
    if not isinstance(overlays, list) or not overlays:
        return out
    for ov in overlays[:12]:
        if not isinstance(ov, dict):
            continue
        if bool(ov.get("muted")):
            continue
        tvol = _clamp(ov.get("volume"), 0.0, 2.0, 0.85)
        if tvol <= 0.001:
            continue
        raw_p = str(ov.get("video_path") or ov.get("image_path") or "").strip()
        if not raw_p:
            continue
        src = validate_fn(raw_p, allowed_exts)
        if src.suffix.lower() in IMAGE_EXTS or str(ov.get("media_type") or "").lower() == "image":
            continue
        ainfo = probe_media_info(src)
        if not ainfo.get("has_audio"):
            continue
        src_dur = float(ainfo.get("duration") or 0.0)
        st = max(0.0, float(ov.get("start_sec") or 0.0))
        en_raw = float(ov.get("end_sec") or 0.0)
        if src_dur > 0:
            st = min(st, max(0.0, src_dur - 0.15))
            en = en_raw if en_raw > st + 0.15 else src_dur
            en = max(st + 0.15, min(src_dur, en))
        else:
            en = en_raw if en_raw > st + 0.15 else (st + 5.0)
        spd = _clamp(ov.get("speed"), 0.25, 4.0, 1.0)
        off = _clamp(ov.get("offset_sec"), 0.0, max(0.0, float(base_dur or 0.0)), 0.0)
        fin = _clamp(ov.get("fade_in"), 0.0, 5.0, 0.0)
        fout = _clamp(ov.get("fade_out"), 0.0, 5.0, 0.0)
        out.append(
            {
                "path": src,
                "start_sec": st,
                "end_sec": en,
                "speed": spd,
                "volume": tvol,
                "offset_sec": off,
                "fade_in": fin,
                "fade_out": fout,
                "loop": False,
                "cfg": ov,
            }
        )
    return out


def compose_timeline_overlays(
    base_video: Path,
    base_dur: float,
    overlays: list[dict[str, Any]] | None,
    target_w: int,
    target_h: int,
    out_path: Path,
    validate_fn: Callable[[str, set[str]], Path],
    allowed_exts: set[str],
    ffmpeg_exe: str,
    subprocess_flags: int,
) -> tuple[Path, int]:
    """Composite up to 12 photo/video PiP overlays (RGBA alpha-safe) onto base_video in one FFmpeg pass."""
    if not isinstance(overlays, list) or not overlays:
        return base_video, 0

    even_w = _even(target_w)
    even_h = _even(target_h)
    valid_items: list[tuple[Path, bool, dict[str, Any], float, float, float, float]] = []

    for ov in overlays[:12]:
        if not isinstance(ov, dict):
            continue
        raw_p = str(ov.get("video_path") or ov.get("image_path") or "").strip()
        if not raw_p:
            continue
        src = validate_fn(raw_p, allowed_exts)
        is_img = src.suffix.lower() in IMAGE_EXTS or str(ov.get("media_type") or "").lower() == "image"
        off = _clamp(ov.get("offset_sec"), 0.0, max(0.0, base_dur - 0.1), 0.0)
        spd = _clamp(ov.get("speed"), 0.25, 4.0, 1.0)
        if is_img:
            st = 0.0
            span = float(ov.get("end_sec") or ov.get("duration") or 4.0) - float(ov.get("start_sec") or 0.0)
            eff_dur = _clamp(span if span > 0.1 else 4.0, 0.25, 60.0, 4.0)
            en = eff_dur
        else:
            info = probe_media_info(src)
            src_dur = float(info.get("duration") or 5.0)
            st = _clamp(ov.get("start_sec"), 0.0, max(0.0, src_dur - 0.2), 0.0)
            en_raw = float(ov.get("end_sec") or 0.0)
            en = en_raw if en_raw > st + 0.2 else src_dur
            en = max(st + 0.2, min(src_dur, en))
            eff_dur = max(0.2, (en - st) / spd)
        valid_items.append((src, is_img, ov, st, en, off, eff_dur))

    if not valid_items:
        return base_video, 0

    cmd = [ffmpeg_exe, "-y", "-i", str(base_video)]
    fparts: list[str] = []
    cur_lbl = "[0:v]"

    for idx, (src, is_img, ov, st, en, off, eff_dur) in enumerate(valid_items):
        if is_img:
            cmd += ["-loop", "1", "-framerate", "24", "-t", f"{eff_dur:.3f}", "-i", str(src)]
        else:
            cmd += ["-i", str(src)]

        spd = _clamp(ov.get("speed"), 0.25, 4.0, 1.0)
        w_pct = _clamp(ov.get("width_pct"), 10.0, 100.0, 38.0)
        h_pct = _clamp(ov.get("height_pct"), 10.0, 100.0, 38.0)
        lock_aspect = ov.get("lock_aspect") is not False
        x_f = _clamp(ov.get("x_pct"), 0.0, 100.0, 50.0) / 100.0
        y_f = _clamp(ov.get("y_pct"), 0.0, 100.0, 50.0) / 100.0
        op = _clamp(ov.get("opacity"), 0.0, 100.0, 100.0) / 100.0
        fin = _clamp(ov.get("fade_in"), 0.0, 3.0, 0.0)
        fout = _clamp(ov.get("fade_out"), 0.0, 3.0, 0.0)

        w_px = max(16, _even(even_w * w_pct / 100.0))
        h_px = max(16, _even(even_h * h_pct / 100.0))

        chain: list[str] = []
        if is_img:
            chain.append("setpts=PTS-STARTPTS")
        else:
            chain.append(f"trim=start={st:.3f}:end={en:.3f},setpts=(PTS-STARTPTS)/{spd:.4f}")

        try:
            rot = int(ov.get("rotation") or 0) % 360
        except (TypeError, ValueError):
            rot = 0
        if rot == 90:
            chain.append("transpose=1")
        elif rot == 180:
            chain.append("hflip,vflip")
        elif rot == 270:
            chain.append("transpose=2")
        if bool(ov.get("flip_h")):
            chain.append("hflip")
        if bool(ov.get("flip_v")):
            chain.append("vflip")

        if lock_aspect:
            chain.append(f"scale={w_px}:-2:flags=lanczos")
        else:
            chain.append(f"scale={w_px}:{h_px}:flags=lanczos")

        preset_id = str(ov.get("filter_preset") or "none").strip().lower()
        p_flt = _FILTER_MAP.get(preset_id, "")
        if p_flt:
            chain.append(p_flt)

        # Clip effect preset (skip crop-dimension camera_shake/pixel_art overrides if non-matching aspect)
        eff_id = str(ov.get("effect_preset") or "none").strip().lower()
        if eff_id and eff_id not in ("none", "camera_shake", "pixel_art", "letterbox"):
            chain.extend(build_clip_effect_filters(ov, w_px, h_px, eff_dur))

        chain.append("format=rgba")
        if op < 0.99:
            chain.append(f"colorchannelmixer=aa={op:.3f}")
        if fin > 0.04:
            d_in = min(fin, max(0.05, eff_dur * 0.45))
            chain.append(f"fade=t=in:st=0:d={d_in:.3f}:alpha=1")
        if fout > 0.04:
            d_out = min(fout, max(0.05, eff_dur * 0.45))
            st_out = max(0.0, eff_dur - d_out)
            chain.append(f"fade=t=out:st={st_out:.3f}:d={d_out:.3f}:alpha=1")

        chain.append(f"setpts=PTS+{off:.3f}/TB")
        in_idx = idx + 1
        ov_lbl = f"[ov{idx}]"
        fparts.append(f"[{in_idx}:v]{','.join(chain)}{ov_lbl}")

        nxt_lbl = f"[vx{idx}]" if idx < len(valid_items) - 1 else "[vout]"
        end_t = min(base_dur, off + eff_dur)
        fparts.append(
            f"{cur_lbl}{ov_lbl}overlay=x=round(W*{x_f:.4f}-w/2):y=round(H*{y_f:.4f}-h/2):"
            f"eof_action=pass:enable='between(t,{off:.3f},{end_t:.3f})'{nxt_lbl}"
        )
        cur_lbl = nxt_lbl

    cmd += [
        "-filter_complex",
        ";".join(fparts),
        "-map",
        "[vout]",
        "-map",
        "0:a:0",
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
    from process_manager import run_managed

    proc = run_managed(
        cmd,
        category="timeline",
        label="overlay_compose",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=240,
        creationflags=subprocess_flags,
        temp_paths=[out_path],
    )
    if proc.returncode != 0 or not out_path.is_file():
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-240:]
        raise RuntimeError(f"Üst üste bindirme (V2+) hatası: {err_txt}")
    return out_path, len(valid_items)

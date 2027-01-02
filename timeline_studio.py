"""Multi-track FFmpeg video timeline editor (trim, speed, xfade, waveforms, captions, audio)."""

from __future__ import annotations

import base64
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from audio_engine import (
    generate_ambient_wav,
    generate_voiceover_mp3,
    load_reference_audio,
    probe_media_info,
)
from generators import OUTPUTS_DIR, _slugify
from process_manager import JobCancelledError, run_managed
from timeline_effects_catalog import (
    TIMELINE_TRANSITIONS,
    VALID_TRANSITIONS as _VALID_TRANSITIONS,
    build_clip_effect_filters,
    get_timeline_transitions,
)
from timeline_fx import (
    build_atempo_chain as _fx_atempo_chain,
    build_audio_dsp_filters,
    build_video_fx_filters,
    get_fx_presets,
)
from timeline_overlays import (
    collect_overlay_audio_tracks,
    compose_timeline_overlays,
)
from timeline_subtitles import burn_ass_subtitles
from usage_tracker import record_usage
from vault import Vault
from video_generators import (
    VIDEOS_DIR,
    VIDEO_RESOLUTIONS,
    _get_ffmpeg_exe,
    ensure_video_thumbnail,
)
from youtube_studio import _render_subtitle_overlay


VIDEO_EXTS = {".mp4", ".webm", ".mov"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}

def _subprocess_flags() -> int:
    return int(getattr(subprocess, "CREATE_NO_WINDOW", 0)) if sys.platform == "win32" else 0


def _validate_output_media(path_str: str, allowed_exts: set[str]) -> Path:
    root = OUTPUTS_DIR.resolve()
    candidate = Path(path_str or "").resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("Medya dosyası yalnızca outputs klasöründen seçilebilir.") from exc
    if not candidate.is_file() or candidate.suffix.lower() not in allowed_exts:
        raise ValueError("Geçerli bir medya dosyası bulunamadı.")
    return candidate


def _atempo_chain(speed: float) -> str:
    """Build a valid FFmpeg atempo filter chain for speeds in [0.25, 4.0]."""
    return _fx_atempo_chain(speed)


def generate_audio_waveform(path_str: str) -> dict[str, Any]:
    """Generate a crisp Signal Orange #FF4F00 waveform PNG preview via FFmpeg showwavespic."""
    try:
        src = _validate_output_media(path_str, VIDEO_EXTS | AUDIO_EXTS)
    except JobCancelledError:
        return {
            "ok": False,
            "cancelled": True,
            "error_code": "CANCELLED",
            "error": "Kurgu render işlemi iptal edildi.",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    info = probe_media_info(src)
    if not info.get("has_audio"):
        return {
            "ok": True,
            "has_audio": False,
            "duration": round(float(info.get("duration") or 0.0), 2),
            "data_url": "",
        }

    ffmpeg_exe = _get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="s01_wave_") as tmp_dir:
        out_png = Path(tmp_dir) / "wave.png"
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            str(src),
            "-filter_complex",
            "aformat=channel_layouts=mono,showwavespic=s=640x64:colors=#FF4F00",
            "-frames:v",
            "1",
            str(out_png),
        ]
        proc = run_managed(
            cmd,
            category="timeline",
            label="audio_waveform",
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=40,
            creationflags=_subprocess_flags(),
            temp_paths=[out_png],
        )
        if proc.returncode != 0 or not out_png.is_file():
            return {"ok": False, "error": "Ses dalga formu oluşturulamadı."}
        raw = out_png.read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        return {
            "ok": True,
            "has_audio": True,
            "duration": round(float(info.get("duration") or 0.0), 2),
            "data_url": f"data:image/png;base64,{b64}",
        }


def _render_positioned_caption_png(
    text: str,
    width: int,
    height: int,
    position: str,
    out_png: Path,
) -> Path:
    """Reuse YouTube UTF-8 subtitle box and optionally move it to top or center."""
    from PIL import Image

    _render_subtitle_overlay(text, width, height, out_png)
    pos = (position or "bottom").strip().lower()
    if pos == "bottom":
        return out_png
    with Image.open(out_png) as im:
        rgba = im.convert("RGBA")
        bbox = rgba.getbbox()
        if not bbox:
            return out_png
        crop = rgba.crop(bbox)
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        dest_x = bbox[0]
        if pos == "top":
            dest_y = int(height * 0.06)
        else:
            dest_y = max(12, (height - crop.height) // 2)
        canvas.paste(crop, (dest_x, dest_y), crop)
        canvas.save(out_png, format="PNG")
    return out_png


def _normalize_timeline_clip(
    src: Path,
    out_path: Path,
    target_w: int,
    target_h: int,
    *,
    start_sec: float,
    end_sec: float,
    speed: float,
    volume: float,
    fps: int = 24,
    clip_cfg: dict[str, Any] | None = None,
) -> float:
    """Trim, apply FX/transform/color, re-time, and normalize one clip to stereo AAC 44.1kHz H.264."""
    ffmpeg_exe = _get_ffmpeg_exe()
    info = probe_media_info(src)
    src_dur = float(info.get("duration") or 5.0)
    st = max(0.0, min(max(0.0, src_dur - 0.3), float(start_sec or 0.0)))
    en = float(end_sec) if end_sec and end_sec > st + 0.2 else src_dur
    en = max(st + 0.25, min(src_dur, en))
    clip_span = max(0.25, en - st)
    spd = max(0.25, min(4.0, float(speed or 1.0)))
    out_dur = max(0.25, clip_span / spd)
    vol = max(0.0, min(2.0, float(volume)))
    cfg = clip_cfg if isinstance(clip_cfg, dict) else {}

    vfx_parts = build_video_fx_filters(cfg, target_w, target_h, out_dur)
    vf = (
        f"[0:v]trim=start={st:.3f}:end={en:.3f},setpts=(PTS-STARTPTS)/{spd:.4f},"
        f"{','.join(vfx_parts)},setsar=1,fps={fps},format=yuv420p[vout]"
    )
    cmd = [ffmpeg_exe, "-y", "-i", str(src)]
    if info.get("has_audio") and vol > 0.001 and not bool(cfg.get("muted")):
        dsp_parts = build_audio_dsp_filters(
            cfg,
            out_dur,
            speed=spd,
            volume=vol,
            include_speed=True,
            include_fades=True,
        )
        af = (
            f"[0:a]atrim=start={st:.3f}:end={en:.3f},asetpts=PTS-STARTPTS,"
            f"{','.join(dsp_parts)},apad=whole_dur={out_dur:.3f},atrim=0:{out_dur:.3f}[aout]"
        )
    else:
        cmd += ["-f", "lavfi", "-t", f"{out_dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
        af = f"[1:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{out_dur:.3f}[aout]"

    cmd += [
        "-filter_complex",
        f"{vf};{af}",
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    proc = run_managed(
        cmd,
        category="timeline",
        label="normalize_clip",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=180,
        creationflags=_subprocess_flags(),
        temp_paths=[out_path],
    )
    if proc.returncode != 0 or not out_path.is_file():
        err_txt = (proc.stderr or b"").decode("utf-8", errors="ignore").strip()[-240:]
        raise RuntimeError(f"Klip hazırlama hatası: {err_txt}")
    return float(probe_media_info(out_path).get("duration") or out_dur)


def _normalize_timeline_image(
    src: Path,
    out_path: Path,
    target_w: int,
    target_h: int,
    *,
    duration: float,
    fps: int = 24,
    clip_cfg: dict[str, Any] | None = None,
) -> float:
    """Render a still photo into a normalized H.264/AAC clip with custom FX, sizing, and optional motion."""
    ffmpeg_exe = _get_ffmpeg_exe()
    out_dur = max(0.3, min(60.0, float(duration or 4.0)))
    total_frames = max(2, int(round(out_dur * fps)))
    even_w = target_w if target_w % 2 == 0 else target_w + 1
    even_h = target_h if target_h % 2 == 0 else target_h + 1
    cfg = clip_cfg if isinstance(clip_cfg, dict) else {}

    # Flatten RGBA cutouts onto the chosen Frame Background color so yuv420p never shows black/green fringes
    effective_src = src
    try:
        from PIL import Image

        with Image.open(src) as im:
            if im.mode in ("RGBA", "LA") or "transparency" in im.info:
                rgba = im.convert("RGBA")
                raw_bg = str(cfg.get("bg_color") or "#111111").strip()
                if len(raw_bg) == 7 and raw_bg.startswith("#"):
                    try:
                        bg_rgb = (int(raw_bg[1:3], 16), int(raw_bg[3:5], 16), int(raw_bg[5:7], 16))
                    except ValueError:
                        bg_rgb = (17, 17, 17)
                else:
                    bg_rgb = (17, 17, 17)
                canvas = Image.new("RGB", rgba.size, bg_rgb)
                canvas.paste(rgba, mask=rgba.split()[3])
                comp_path = out_path.with_name(f"{out_path.stem}_bgcomp.png")
                canvas.save(comp_path, format="PNG")
                effective_src = comp_path
    except Exception:
        effective_src = src

    motion = str(cfg.get("photo_motion") or "none").strip().lower()
    has_motion = motion in ("zoom_in", "zoom_out", "pan_left", "pan_right")
    vfx_parts = build_video_fx_filters(
        cfg,
        even_w,
        even_h,
        out_dur,
        include_effects=not has_motion,
    )
    eff_parts = build_clip_effect_filters(cfg, even_w, even_h, out_dur) if has_motion else []
    if motion in ("zoom_in", "zoom_out"):
        if motion == "zoom_in":
            z_expr = f"1+0.16*min(1\\,on/{max(1, total_frames - 1)})"
        else:
            z_expr = f"1.16-0.16*min(1\\,on/{max(1, total_frames - 1)})"
        # Apply base FX once on single still frame, then smooth zoompan generates total_frames
        base_vfx = [p for p in vfx_parts if not p.startswith("fade=")]
        fade_vfx = [p for p in vfx_parts if p.startswith("fade=")]
        post_parts = eff_parts + fade_vfx
        post_str = ("," + ",".join(post_parts)) if post_parts else ""
        vf = (
            f"[0:v]{','.join(base_vfx)},setsar=1,"
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={total_frames}:s={even_w}x{even_h}:fps={fps}{post_str},"
            f"format=yuv420p[vout]"
        )
        cmd = [ffmpeg_exe, "-y", "-i", str(effective_src)]
    else:
        motion_tail = ""
        if motion == "pan_left":
            pw = int(round(even_w * 1.16))
            ph = int(round(even_h * 1.16))
            pw += pw % 2
            ph += ph % 2
            motion_tail = (
                f",scale={pw}:{ph}:flags=lanczos,"
                f"crop={even_w}:{even_h}:(iw-{even_w})*(1-min(1\\,t/{out_dur:.3f})):(ih-{even_h})/2"
            )
        elif motion == "pan_right":
            pw = int(round(even_w * 1.16))
            ph = int(round(even_h * 1.16))
            pw += pw % 2
            ph += ph % 2
            motion_tail = (
                f",scale={pw}:{ph}:flags=lanczos,"
                f"crop={even_w}:{even_h}:(iw-{even_w})*min(1\\,t/{out_dur:.3f}):(ih-{even_h})/2"
            )
        base_vfx = [p for p in vfx_parts if not p.startswith("fade=")] if has_motion else vfx_parts
        fade_vfx = [p for p in vfx_parts if p.startswith("fade=")] if has_motion else []
        post_parts = eff_parts + fade_vfx
        post_str = ("," + ",".join(post_parts)) if post_parts else ""
        vf = f"[0:v]{','.join(base_vfx)}{motion_tail}{post_str},setsar=1,fps={fps},format=yuv420p[vout]"
        cmd = [ffmpeg_exe, "-y", "-loop", "1", "-framerate", str(fps), "-t", f"{out_dur:.3f}", "-i", str(effective_src)]

    cmd += [
        "-f",
        "lavfi",
        "-t",
        f"{out_dur:.3f}",
        "-i",
        "anullsrc=r=44100:cl=stereo",
        "-filter_complex",
        f"{vf};[1:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{out_dur:.3f}[aout]",
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    proc = run_managed(
        cmd,
        category="timeline",
        label="normalize_image",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=180,
        creationflags=_subprocess_flags(),
        temp_paths=[out_path],
    )
    if proc.returncode != 0 or not out_path.is_file():
        err_txt = (proc.stderr or b"").decode("utf-8", errors="ignore").strip()[-240:]
        raise RuntimeError(f"Fotoğraf klip hazırlama hatası: {err_txt}")
    return float(probe_media_info(out_path).get("duration") or out_dur)


def _combine_two_clips(
    clip_a: Path,
    dur_a: float,
    clip_b: Path,
    dur_b: float,
    out_path: Path,
    transition: str,
    transition_dur: float,
) -> float:
    """Pairwise combine two normalized clips via concat (cut) or xfade+acrossfade."""
    ffmpeg_exe = _get_ffmpeg_exe()
    tr = (transition or "cut").strip().lower()
    if tr not in _VALID_TRANSITIONS:
        tr = "cut"

    tdur = max(0.15, min(2.0, float(transition_dur or 0.5)))
    tdur = min(tdur, max(0.15, min(dur_a, dur_b) * 0.45))

    if tr == "cut" or tdur < 0.14:
        fc = "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[vout][aout]"
        est_dur = dur_a + dur_b
    else:
        offset = max(0.05, dur_a - tdur)
        fc = (
            f"[0:v][1:v]xfade=transition={tr}:duration={tdur:.3f}:offset={offset:.3f},format=yuv420p[vout];"
            f"[0:a][1:a]acrossfade=d={tdur:.3f}:c1=tri:c2=tri[aout]"
        )
        est_dur = max(0.3, dur_a + dur_b - tdur)

    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(clip_a),
        "-i",
        str(clip_b),
        "-filter_complex",
        fc,
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    proc = run_managed(
        cmd,
        category="timeline",
        label="combine_clips",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=240,
        creationflags=_subprocess_flags(),
        temp_paths=[out_path],
    )
    if proc.returncode != 0 or not out_path.is_file():
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-240:]
        raise RuntimeError(f"Geçiş birleştirme hatası ({tr}): {err_txt}")
    return float(probe_media_info(out_path).get("duration") or est_dur)


def render_timeline(
    clips: list[dict[str, Any]],
    captions: list[dict[str, Any]] | None = None,
    audio_cfg: dict[str, Any] | None = None,
    aspect_ratio: str = "16:9",
    resolution: str = "1080p",
    title: str = "",
    vault: Vault | None = None,
    audio_tracks: list[dict[str, Any]] | None = None,
    overlays: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Render a multi-track timeline (V1 clips + xfade + V2+ PiP overlays + T1 captions + A1/A2/A-TRACK audio)."""
    t0 = time.perf_counter()
    if not isinstance(clips, list) or not clips:
        return {"ok": False, "error": "Zaman çizelgesinde en az 1 video klibi olmalıdır."}
    if len(clips) > 20:
        return {"ok": False, "error": "Tek seferde en fazla 20 klip birleştirilebilir."}

    res_key = resolution if resolution in VIDEO_RESOLUTIONS else "720p"
    ar_key = aspect_ratio if aspect_ratio in VIDEO_RESOLUTIONS[res_key] else "16:9"
    target_w, target_h = VIDEO_RESOLUTIONS[res_key][ar_key]
    even_w = target_w if target_w % 2 == 0 else target_w + 1
    even_h = target_h if target_h % 2 == 0 else target_h + 1

    acfg = audio_cfg if isinstance(audio_cfg, dict) else {}
    v = vault or Vault()
    ffmpeg_exe = _get_ffmpeg_exe()

    try:
        with tempfile.TemporaryDirectory(prefix="s01_tl_") as tmp_str:
            tmp_dir = Path(tmp_str)
            norm_clips: list[tuple[Path, float, str, float]] = []

            for idx, item in enumerate(clips):
                raw_media = str(item.get("video_path") or item.get("image_path") or "")
                src = _validate_output_media(raw_media, VIDEO_EXTS | IMAGE_EXTS)
                norm_p = tmp_dir / f"norm_{idx:02d}.mp4"
                is_img = src.suffix.lower() in IMAGE_EXTS or str(item.get("media_type") or "").lower() == "image"
                if is_img:
                    img_span = float(item.get("end_sec") or item.get("duration") or 4.0) - float(item.get("start_sec") or 0.0)
                    dur = _normalize_timeline_image(
                        src,
                        norm_p,
                        even_w,
                        even_h,
                        duration=max(0.3, img_span),
                        clip_cfg=item,
                    )
                else:
                    dur = _normalize_timeline_clip(
                        src,
                        norm_p,
                        even_w,
                        even_h,
                        start_sec=float(item.get("start_sec") or 0.0),
                        end_sec=float(item.get("end_sec") or 0.0),
                        speed=float(item.get("speed") or 1.0),
                        volume=float(item.get("volume") if item.get("volume") is not None else 1.0),
                        clip_cfg=item,
                    )
                tr = str(item.get("transition") or "cut")
                tr_dur = float(item.get("transition_dur") or 0.5)
                norm_clips.append((norm_p, dur, tr, tr_dur))

            # Pairwise merge clips sequentially
            acc_path, acc_dur, _, _ = norm_clips[0]
            for idx in range(1, len(norm_clips)):
                next_path, next_dur, _, _ = norm_clips[idx]
                prev_tr = norm_clips[idx - 1][2]
                prev_tr_dur = norm_clips[idx - 1][3]
                merged_p = tmp_dir / f"merged_{idx:02d}.mp4"
                acc_dur = _combine_two_clips(
                    acc_path, acc_dur, next_path, next_dur, merged_p, prev_tr, prev_tr_dur
                )
                acc_path = merged_p

            # Multi-layer V2+ Photo/Video Overlays (PiP) right over merged V1 track before captions
            overlay_count = 0
            if overlays:
                ov_out = tmp_dir / "overlaid.mp4"
                acc_path, overlay_count = compose_timeline_overlays(
                    base_video=acc_path,
                    base_dur=acc_dur,
                    overlays=overlays,
                    target_w=even_w,
                    target_h=even_h,
                    out_path=ov_out,
                    validate_fn=_validate_output_media,
                    allowed_exts=VIDEO_EXTS | IMAGE_EXTS,
                    ffmpeg_exe=ffmpeg_exe,
                    subprocess_flags=_subprocess_flags(),
                )

            # Timed captions (T1) via ASS / libass (with automatic PNG fallback)
            video_stage_path = acc_path
            if captions:
                cap_out = tmp_dir / "captioned.mp4"
                video_stage_path, _ = burn_ass_subtitles(
                    input_video=acc_path,
                    captions=captions,
                    width=even_w,
                    height=even_h,
                    max_dur=acc_dur,
                    out_path=cap_out,
                    ffmpeg_exe=ffmpeg_exe,
                    tmp_dir=tmp_dir,
                )

            # Multi-track audio mixing (V1 + A1 voiceover + A2 music/ambient + extra audio_tracks)
            clip_vol = max(0.0, min(1.5, float(acfg.get("clip_volume") if acfg.get("clip_volume") is not None else 1.0)))
            voice_id = str(acfg.get("voice_id") or "none")
            voice_text = str(acfg.get("voice_text") or "").strip()
            voice_vol = max(0.0, min(1.5, float(acfg.get("voice_volume") if acfg.get("voice_volume") is not None else 1.0)))
            voice_speed = max(0.5, min(2.0, float(acfg.get("voice_speed") or 1.0)))
            ambient_id = str(acfg.get("ambient_id") or "none")
            music_raw = str(acfg.get("music_path") or "").strip()
            music_vol = max(0.0, min(1.5, float(acfg.get("music_volume") if acfg.get("music_volume") is not None else 0.3)))
            music_speed = max(0.5, min(2.0, float(acfg.get("music_speed") or 1.0)))
            master_loudnorm = bool(acfg.get("master_loudnorm"))
            duck_music = bool(acfg.get("duck_music"))

            vo_path: Path | None = None
            if voice_text and voice_id != "none":
                vo_path = tmp_dir / "vo.mp3"
                generate_voiceover_mp3(voice_text, voice_id, vo_path, vault=v)

            bg_path: Path | None = None
            if music_raw:
                bg_path = load_reference_audio(music_raw)
            elif ambient_id and ambient_id != "none":
                bg_path = tmp_dir / "ambient.wav"
                generate_ambient_wav(ambient_id, max(acc_dur * music_speed + 0.5, acc_dur + 0.5), bg_path)

            valid_audio_tracks: list[dict[str, Any]] = []
            for tr in (audio_tracks or [])[:12]:
                if not isinstance(tr, dict):
                    continue
                if bool(tr.get("muted")):
                    continue
                tvol = max(0.0, min(2.0, float(tr.get("volume") if tr.get("volume") is not None else 1.0)))
                if tvol <= 0.001:
                    continue
                raw_ap = str(tr.get("audio_path") or tr.get("abs_path") or "").strip()
                if not raw_ap:
                    continue
                src_a = _validate_output_media(raw_ap, VIDEO_EXTS | AUDIO_EXTS)
                ainfo = probe_media_info(src_a)
                if not ainfo.get("has_audio"):
                    continue
                src_dur = float(ainfo.get("duration") or 0.0)
                st = max(0.0, float(tr.get("start_sec") or 0.0))
                en_raw = float(tr.get("end_sec") or 0.0)
                if src_dur > 0:
                    st = min(st, max(0.0, src_dur - 0.15))
                    en = en_raw if en_raw > st + 0.15 else src_dur
                    en = max(st + 0.15, min(src_dur, en))
                else:
                    en = en_raw if en_raw > st + 0.15 else (st + 5.0)
                spd = max(0.25, min(4.0, float(tr.get("speed") or 1.0)))
                off = max(0.0, min(acc_dur, float(tr.get("offset_sec") or 0.0)))
                fin = max(0.0, min(5.0, float(tr.get("fade_in") or 0.0)))
                fout = max(0.0, min(5.0, float(tr.get("fade_out") or 0.0)))
                loop_on = bool(tr.get("loop"))
                valid_audio_tracks.append(
                    {
                        "path": src_a,
                        "start_sec": st,
                        "end_sec": en,
                        "speed": spd,
                        "volume": tvol,
                        "offset_sec": off,
                        "fade_in": fin,
                        "fade_out": fout,
                        "loop": loop_on,
                        "cfg": tr,
                    }
                )

            # Also mix audio from any unmuted video overlays on V2+
            if overlays:
                valid_audio_tracks.extend(
                    collect_overlay_audio_tracks(
                        overlays=overlays,
                        base_dur=acc_dur,
                        validate_fn=_validate_output_media,
                        allowed_exts=VIDEO_EXTS | IMAGE_EXTS,
                    )
                )

            VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            slug = _slugify(title or "timeline", max_len=24)
            out_name = f"{ts}_timeline_{slug}_{uuid.uuid4().hex[:4]}.mp4"
            final_path = VIDEOS_DIR / out_name

            if (
                vo_path is not None
                or bg_path is not None
                or len(valid_audio_tracks) > 0
                or abs(clip_vol - 1.0) > 0.02
                or master_loudnorm
            ):
                cmd = [ffmpeg_exe, "-y", "-i", str(video_stage_path)]
                next_idx = 1
                af_parts = [
                    f"[0:a]aresample=44100,aformat=channel_layouts=stereo,volume={clip_vol:.3f},"
                    f"apad=whole_dur={acc_dur:.3f},atrim=0:{acc_dur:.3f}[a0]"
                ]
                mix_lbls = ["[a0]"]
                if vo_path is not None:
                    cmd += ["-i", str(vo_path)]
                    vo_spd_flt = f",{_atempo_chain(voice_speed)}" if abs(voice_speed - 1.0) > 0.01 else ""
                    af_parts.append(
                        f"[{next_idx}:a]aresample=44100,aformat=channel_layouts=stereo{vo_spd_flt},"
                        f"volume={voice_vol:.3f},apad=whole_dur={acc_dur:.3f},atrim=0:{acc_dur:.3f}[avo]"
                    )
                    mix_lbls.append("[avo]")
                    next_idx += 1
                if bg_path is not None:
                    fade_out = max(0.2, acc_dur - 1.2)
                    cmd += ["-stream_loop", "-1", "-i", str(bg_path)]
                    bg_spd_flt = f",{_atempo_chain(music_speed)}" if abs(music_speed - 1.0) > 0.01 else ""
                    eff_bg_vol = music_vol * 0.55 if (duck_music and vo_path is not None) else music_vol
                    af_parts.append(
                        f"[{next_idx}:a]aresample=44100,aformat=channel_layouts=stereo{bg_spd_flt},"
                        f"volume={eff_bg_vol:.3f},atrim=0:{acc_dur:.3f},afade=t=in:st=0:d=0.5,"
                        f"afade=t=out:st={fade_out:.2f}:d=1.2[abg]"
                    )
                    mix_lbls.append("[abg]")
                    next_idx += 1
                for tidx, tr in enumerate(valid_audio_tracks):
                    cmd += ["-i", str(tr["path"])]
                    st, en, spd = tr["start_sec"], tr["end_sec"], tr["speed"]
                    off, fin, fout, tvol = tr["offset_sec"], tr["fade_in"], tr["fade_out"], tr["volume"]
                    eff_dur = max(0.15, (en - st) / spd)
                    chain = [
                        f"atrim=start={st:.3f}:end={en:.3f}",
                        "asetpts=PTS-STARTPTS",
                    ]
                    dsp_cfg = dict(tr.get("cfg") or {})
                    if tr["loop"]:
                        rem = max(0.2, acc_dur - off)
                        if abs(spd - 1.0) > 0.01:
                            chain.append(_atempo_chain(spd))
                        chain.extend(["aresample=44100", "aformat=channel_layouts=stereo"])
                        chain.append("aloop=loop=-1:size=2000000000")
                        chain.append(f"atrim=0:{rem:.3f}")
                        eff_dur = rem
                        dsp_cfg["fade_in"] = fin
                        dsp_cfg["fade_out"] = fout
                        chain.extend(
                            build_audio_dsp_filters(
                                dsp_cfg,
                                eff_dur,
                                speed=1.0,
                                volume=tvol,
                                include_speed=False,
                                include_fades=True,
                            )
                        )
                    else:
                        dsp_cfg["fade_in"] = fin
                        dsp_cfg["fade_out"] = fout
                        chain.extend(
                            build_audio_dsp_filters(
                                dsp_cfg,
                                eff_dur,
                                speed=spd,
                                volume=tvol,
                                include_speed=True,
                                include_fades=True,
                            )
                        )
                    if off > 0.01:
                        delay_ms = int(round(off * 1000))
                        chain.append(f"adelay={delay_ms}|{delay_ms}")
                    chain.append(f"apad=whole_dur={acc_dur:.3f}")
                    chain.append(f"atrim=0:{acc_dur:.3f}")
                    lbl = f"[at{tidx}]"
                    af_parts.append(f"[{next_idx}:a]{','.join(chain)}{lbl}")
                    mix_lbls.append(lbl)
                    next_idx += 1

                ln_suffix = ",loudnorm=I=-14:TP=-1.5:LRA=11" if master_loudnorm else ""
                if len(mix_lbls) == 1:
                    af_parts[-1] = af_parts[-1].replace("[a0]", "[amixraw]")
                    af_parts.append(f"[amixraw]atrim=0:{acc_dur:.3f}{ln_suffix}[aout]")
                else:
                    af_parts.append(
                        f"{''.join(mix_lbls)}amix=inputs={len(mix_lbls)}:duration=first:normalize=0,"
                        f"atrim=0:{acc_dur:.3f}{ln_suffix}[aout]"
                    )
                cmd += [
                    "-filter_complex",
                    ";".join(af_parts),
                    "-map",
                    "0:v:0",
                    "-map",
                    "[aout]",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    "-movflags",
                    "+faststart",
                    str(final_path),
                ]
                proc = run_managed(
                    cmd,
                    category="timeline",
                    label="mix_final_audio",
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    timeout=180,
                    creationflags=_subprocess_flags(),
                    temp_paths=[final_path],
                )
                if proc.returncode != 0 or not final_path.is_file():
                    err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-240:]
                    raise RuntimeError(f"Çok kanallı ses miks hatası: {err_txt}")
            else:
                shutil.copy2(video_stage_path, final_path)

            info = probe_media_info(final_path)
            size_bytes = final_path.stat().st_size
            thumb_url = ensure_video_thumbnail(final_path)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            try:
                record_usage("local", "timeline_editor", "timeline_render", count=len(norm_clips))
            except Exception:
                pass
            return {
                "ok": True,
                "media_type": "video",
                "filename": out_name,
                "rel_path": f"outputs/videos/{out_name}",
                "abs_path": str(final_path),
                "thumb_data_url": thumb_url,
                "width": int(info["width"] or even_w),
                "height": int(info["height"] or even_h),
                "duration": round(float(info["duration"] or acc_dur), 1),
                "has_audio": bool(info["has_audio"]),
                "model": "timeline_editor",
                "model_label": "Timeline Kurgu (FFmpeg)",
                "size_kb": round(size_bytes / 1024, 1),
                "size_mb": round(size_bytes / (1024 * 1024), 2),
                "elapsed_ms": elapsed_ms,
                "clip_count": len(norm_clips),
                "overlay_count": overlay_count,
                "audio_track_count": len(valid_audio_tracks),
            }
    except JobCancelledError:
        return {
            "ok": False,
            "cancelled": True,
            "error_code": "CANCELLED",
            "error": "Kurgu render işlemi iptal edildi.",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

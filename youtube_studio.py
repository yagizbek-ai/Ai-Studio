"""Long-form multi-scene YouTube Video Studio (30s–5 min) for STUDIO-01."""

from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
import sys
import textwrap
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from audio_engine import (
    generate_voiceover_mp3,
    load_reference_audio,
    mix_audio_into_video,
    probe_media_duration,
    probe_media_info,
)
from characters import build_consistency_prompt, get_character
from generators import (
    APIError,
    STYLE_MAP,
    USER_AGENT,
    _load_reference_image,
    _slugify,
    translate_prompt_to_english,
)
from vault import Vault
from video_generators import (
    MOTION_MAP,
    THUMBS_DIR,
    VIDEOS_DIR,
    VIDEO_MODEL_MAP,
    VIDEO_RESOLUTIONS,
    _extract_video_frame,
    _generate_base_keyframe,
    _get_ffmpeg_exe,
    _render_motion_mp4,
    ensure_video_thumbnail,
    generate_video,
)


_PROGRESS_LOCK = threading.Lock()
_YT_PROGRESS: dict[str, Any] = {
    "active": False,
    "current_scene": 0,
    "total_scenes": 0,
    "percent": 0,
    "phase": "",
    "error": "",
}


def _set_progress(
    *,
    active: bool,
    current_scene: int = 0,
    total_scenes: int = 0,
    percent: int = 0,
    phase: str = "",
    error: str = "",
) -> None:
    with _PROGRESS_LOCK:
        _YT_PROGRESS.update(
            {
                "active": active,
                "current_scene": int(current_scene),
                "total_scenes": int(total_scenes),
                "percent": max(0, min(100, int(percent))),
                "phase": str(phase),
                "error": str(error),
            }
        )


def get_youtube_progress() -> dict[str, Any]:
    with _PROGRESS_LOCK:
        return dict(_YT_PROGRESS)


def _subprocess_flags() -> int:
    return int(getattr(subprocess, "CREATE_NO_WINDOW", 0)) if sys.platform == "win32" else 0


def _extract_json_array(raw_text: str) -> list[dict[str, Any]] | None:
    text = (raw_text or "").strip()
    if not text:
        return None
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    match = re.search(r"\[.*\]", text, re.S)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, list) and parsed:
            return [item for item in parsed if isinstance(item, dict)]
    except json.JSONDecodeError:
        return None
    return None


def _normalize_scenes(raw_scenes: list[dict[str, Any]], fallback_dur: int = 7) -> list[dict[str, Any]]:
    motions = ["ken_burns", "zoom_in", "pan_right", "zoom_out", "pan_left", "pulse_beat"]
    cleaned: list[dict[str, Any]] = []
    for idx, sc in enumerate(raw_scenes[:24]):
        vis = str(sc.get("visual_prompt") or sc.get("prompt") or "").strip()
        nar = str(sc.get("narration") or sc.get("text") or "").strip()
        if not vis and not nar:
            continue
        if not vis:
            vis = nar
        try:
            dur = int(round(float(sc.get("duration") or fallback_dur)))
        except (TypeError, ValueError):
            dur = fallback_dur
        dur = max(4, min(20, dur))
        mot = str(sc.get("motion") or motions[idx % len(motions)])
        if mot not in MOTION_MAP:
            mot = motions[idx % len(motions)]
        cleaned.append(
            {
                "id": idx + 1,
                "visual_prompt": vis,
                "narration": nar,
                "duration": dur,
                "motion": mot,
                "image_path": str(sc.get("image_path") or ""),
            }
        )
    return cleaned


def _build_template_storyboard(
    topic: str,
    scene_count: int,
    scene_dur: int,
    lang: str,
    style_id: str,
) -> list[dict[str, Any]]:
    clean_topic = topic.strip()
    is_en = lang == "en"
    style_note = STYLE_MAP.get(style_id, {}).get("suffix", "cinematic film lighting, sharp focus")

    if is_en:
        beats = [
            ("Wide establishing cinematic shot, dramatic hook atmosphere", f"Have you ever wondered about {clean_topic}? Here is the full story."),
            ("Medium tracking shot introducing the core subject in studio lighting", f"To understand {clean_topic}, let's start from the essential foundation."),
            ("Close-up macro detail highlighting textures, motion, and craft", f"Every small detail behind {clean_topic} shapes the bigger picture."),
            ("Dynamic low-angle hero shot with sweeping rim light and depth", f"As we look closer, unexpected patterns begin to stand out."),
            ("Atmospheric side-angle composition with golden-hour contrast", f"Timing, design, and balance play a decisive role here."),
            ("High-angle overview showing scale, environment, and context", f"Across different perspectives, {clean_topic} continues to evolve rapidly."),
            ("Dramatic climax shot with crisp volumetric rays and rich contrast", f"This is the turning point that separates ordinary results from memorable work."),
            ("Calm wide closing frame slowly pulling back, clean negative space", f"If you enjoyed this breakdown of {clean_topic}, subscribe for more deep dives."),
        ]
    else:
        beats = [
            ("Wide establishing cinematic shot, dramatic hook atmosphere", f"{clean_topic} hakkında hiç düşündünüz mü? İşte tüm hikaye."),
            ("Medium tracking shot introducing the core subject in studio lighting", f"{clean_topic} konusunu anlamak için önce temel noktaya bakalım."),
            ("Close-up macro detail highlighting textures, motion, and craft", f"Arka plandaki her küçük detay büyük resmi doğrudan şekillendiriyor."),
            ("Dynamic low-angle hero shot with sweeping rim light and depth", f"Biraz daha yakından baktığımızda dikkat çekici bir denge ortaya çıkıyor."),
            ("Atmospheric side-angle composition with golden-hour contrast", f"Doğru ışık, zamanlama ve ritim sonucu tamamen değiştiriyor."),
            ("High-angle overview showing scale, environment, and context", f"Farklı açılardan incelendiğinde {clean_topic} hızla gelişmeye devam ediyor."),
            ("Dramatic climax shot with crisp volumetric rays and rich contrast", f"Sıradan bir içerikle akılda kalan bir çalışma arasındaki fark tam burada başlıyor."),
            ("Calm wide closing frame slowly pulling back, clean negative space", f"Bu videoyu beğendiyseniz daha fazlası için abone olmayı unutmayın."),
        ]

    motions = ["ken_burns", "zoom_in", "pan_right", "zoom_out", "pan_left", "pulse_beat"]
    scenes: list[dict[str, Any]] = []
    for i in range(scene_count):
        if i == 0:
            vis_hint, nar = beats[0]
        elif i == scene_count - 1:
            vis_hint, nar = beats[-1]
        else:
            mid = beats[1 + ((i - 1) % (len(beats) - 2))]
            vis_hint, nar = mid
        scenes.append(
            {
                "id": i + 1,
                "visual_prompt": f"{clean_topic}, {vis_hint}, {style_note}",
                "narration": nar,
                "duration": scene_dur,
                "motion": motions[i % len(motions)],
                "image_path": "",
            }
        )
    return scenes


def plan_youtube_storyboard(
    topic: str,
    target_seconds: int = 60,
    lang: str = "tr",
    style_id: str = "cinematic",
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Split a YouTube topic or multi-line script into editable timed scenes."""
    clean = (topic or "").strip()
    if not clean:
        return {"ok": False, "error": "Sahnelere bölmek için bir konu veya senaryo yazın."}

    target = max(24, min(300, int(target_seconds or 60)))
    scene_count = max(3, min(24, int(round(target / 7.5))))
    scene_dur = max(4, min(14, int(round(target / scene_count))))
    is_en = lang == "en"
    v = vault or Vault()

    # If the user pasted a multi-line script (3+ paragraphs/lines), honor each line verbatim
    lines = [ln.strip() for ln in re.split(r"\r?\n+", clean) if ln.strip()]
    if len(lines) >= 3:
        per_dur = max(4, min(15, int(round(target / len(lines[:24])))))
        scenes = _normalize_scenes(
            [{"visual_prompt": ln, "narration": ln, "duration": per_dur} for ln in lines[:24]],
            fallback_dur=per_dur,
        )
        return {
            "ok": True,
            "scenes": scenes,
            "total_seconds": sum(s["duration"] for s in scenes),
            "source": "script",
        }

    sys_prompt = (
        f"You are a YouTube director. Create a {scene_count}-scene storyboard for a {target}-second video about: {clean}. "
        f"Return ONLY a valid JSON array of {scene_count} objects with keys: "
        '"visual_prompt" (vivid English cinematic visual description, max 28 words), '
        f'"narration" (natural spoken {"English" if is_en else "Turkish"} voiceover, 1-2 short sentences), '
        f'"duration" (integer seconds, roughly {scene_dur}), '
        '"motion" (one of: ken_burns, zoom_in, zoom_out, pan_right, pan_left, pulse_beat). '
        "No markdown, no commentary."
    )

    # 1. Try user's Gemini key (current Flash models with fallback)
    gem_key = v.get_raw_key("gemini")
    if gem_key:
        for gem_model in ("gemini-helium", "gemini-3.5-flash-lite", "gemini-3.5-flash"):
            try:
                resp = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{gem_model}:generateContent?key={gem_key}",
                    headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
                    json={"contents": [{"parts": [{"text": sys_prompt}]}]},
                    timeout=35,
                )
                if resp.status_code != 200:
                    continue
                cands = resp.json().get("candidates") or []
                parts = cands[0].get("content", {}).get("parts") or [] if cands else []
                txt = "".join(
                    str(p.get("text") or "")
                    for p in parts
                    if isinstance(p, dict) and not p.get("thought")
                )
                arr = _extract_json_array(txt)
                if arr:
                    scenes = _normalize_scenes(arr, fallback_dur=scene_dur)
                    if scenes:
                        return {
                            "ok": True,
                            "scenes": scenes,
                            "total_seconds": sum(s["duration"] for s in scenes),
                            "source": "gemini",
                        }
            except Exception:
                continue

    # 2. Try user's OpenAI key (latest direct model first)
    oai_key = v.get_raw_key("openai")
    if oai_key:
        for oai_model in ("gpt-4.1-mini", "gpt-4o-mini"):
            try:
                resp = requests.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {oai_key}",
                        "Content-Type": "application/json",
                        "User-Agent": USER_AGENT,
                    },
                    json={
                        "model": oai_model,
                        "messages": [{"role": "user", "content": sys_prompt}],
                        "temperature": 0.7,
                    },
                    timeout=35,
                )
                if resp.status_code != 200:
                    continue
                txt = resp.json()["choices"][0]["message"]["content"]
                arr = _extract_json_array(txt)
                if arr:
                    scenes = _normalize_scenes(arr, fallback_dur=scene_dur)
                    if scenes:
                        return {
                            "ok": True,
                            "scenes": scenes,
                            "total_seconds": sum(s["duration"] for s in scenes),
                            "source": "openai",
                        }
            except Exception:
                continue

    # 3. Built-in keyless offline storyboard template
    scenes = _build_template_storyboard(clean, scene_count, scene_dur, "en" if is_en else "tr", style_id)
    return {
        "ok": True,
        "scenes": scenes,
        "total_seconds": sum(s["duration"] for s in scenes),
        "source": "template",
    }


def _load_subtitle_font(font_size: int):
    from PIL import ImageFont

    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, font_size)
            except OSError:
                continue
    return ImageFont.load_default()


def _render_subtitle_overlay(text: str, width: int, height: int, out_png: Path) -> Path:
    """Render a broadcast-grade translucent lower-third UTF-8 subtitle overlay PNG."""
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_size = max(20, int(min(width, height) * (0.044 if width >= height else 0.046)))
    font = _load_subtitle_font(font_size)
    max_chars = max(24, int((width * 0.80) / max(10, font_size * 0.56)))
    wrapped = textwrap.wrap(text.strip(), width=max_chars)[:3]
    if not wrapped:
        img.save(out_png, format="PNG")
        return out_png

    line_h = int(font_size * 1.32)
    pad_x = max(18, int(font_size * 0.85))
    pad_y = max(10, int(font_size * 0.48))

    max_line_w = 0
    for ln in wrapped:
        bbox = draw.textbbox((0, 0), ln, font=font)
        max_line_w = max(max_line_w, bbox[2] - bbox[0])

    box_w = min(width - 48, max_line_w + pad_x * 2 + 6)
    box_h = len(wrapped) * line_h + pad_y * 2
    box_x = (width - box_w) // 2
    margin_bottom = int(height * (0.08 if width >= height else 0.14))
    box_y = max(20, height - margin_bottom - box_h)

    draw.rectangle((box_x, box_y, box_x + box_w, box_y + box_h), fill=(17, 17, 17, 210))
    draw.rectangle((box_x, box_y, box_x + 5, box_y + box_h), fill=(255, 79, 0, 255))

    y = box_y + pad_y
    for ln in wrapped:
        bbox = draw.textbbox((0, 0), ln, font=font)
        lw = bbox[2] - bbox[0]
        tx = box_x + (box_w - lw) // 2 + 2
        draw.text((tx, y), ln, font=font, fill=(243, 243, 243, 255))
        y += line_h

    img.save(out_png, format="PNG")
    return out_png


def _finalize_scene_clip(
    raw_video: Path,
    out_scene: Path,
    target_w: int,
    target_h: int,
    scene_dur: float,
    fps: int = 24,
    voice_path: Path | None = None,
    subtitle_png: Path | None = None,
) -> None:
    """Normalize a scene clip to exact WxH, fps, duration, burned subtitle, and stereo AAC audio."""
    ffmpeg_exe = _get_ffmpeg_exe()
    even_w = target_w if target_w % 2 == 0 else target_w + 1
    even_h = target_h if target_h % 2 == 0 else target_h + 1
    fade_out = max(0.2, scene_dur - 0.25)

    cmd: list[str] = [
        ffmpeg_exe,
        "-y",
        "-stream_loop",
        "-1",
        "-i",
        str(raw_video),
    ]
    filter_parts: list[str] = [
        f"[0:v]scale={even_w}:{even_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={even_w}:{even_h},setsar=1,fps={fps},trim=0:{scene_dur:.2f},setpts=PTS-STARTPTS,"
        f"fade=t=in:st=0:d=0.22,fade=t=out:st={fade_out:.2f}:d=0.25,format=yuv420p[vb]"
    ]
    video_label = "[vb]"
    input_idx = 1

    if subtitle_png is not None and subtitle_png.is_file():
        cmd += ["-i", str(subtitle_png)]
        filter_parts.append(f"{video_label}[{input_idx}:v]overlay=0:0,format=yuv420p[vout]")
        video_label = "[vout]"
        input_idx += 1

    raw_has_audio = bool(probe_media_info(raw_video)["has_audio"])
    has_voice = voice_path is not None and voice_path.is_file()
    if has_voice and raw_has_audio:
        cmd += ["-i", str(voice_path)]
        filter_parts.append(
            f"[0:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.25,"
            f"apad=whole_dur={scene_dur:.2f},atrim=0:{scene_dur:.2f},asetpts=PTS-STARTPTS[rawa];"
            f"[{input_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.0,"
            f"apad=whole_dur={scene_dur:.2f},atrim=0:{scene_dur:.2f},asetpts=PTS-STARTPTS[voa];"
            f"[rawa][voa]amix=inputs=2:duration=first:normalize=0,atrim=0:{scene_dur:.2f},asetpts=PTS-STARTPTS[aout]"
        )
        audio_label = "[aout]"
    elif has_voice:
        cmd += ["-i", str(voice_path)]
        filter_parts.append(
            f"[{input_idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
            f"apad=whole_dur={scene_dur:.2f},atrim=0:{scene_dur:.2f},asetpts=PTS-STARTPTS[aout]"
        )
        audio_label = "[aout]"
    elif raw_has_audio:
        filter_parts.append(
            f"[0:a]aresample=44100,aformat=channel_layouts=stereo,"
            f"apad=whole_dur={scene_dur:.2f},atrim=0:{scene_dur:.2f},asetpts=PTS-STARTPTS[aout]"
        )
        audio_label = "[aout]"
    else:
        cmd += ["-f", "lavfi", "-t", f"{scene_dur:.2f}", "-i", "anullsrc=r=44100:cl=stereo"]
        filter_parts.append(f"[{input_idx}:a]aresample=44100,aformat=channel_layouts=stereo[aout]")
        audio_label = "[aout]"

    cmd += [
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        video_label,
        "-map",
        audio_label,
        "-t",
        f"{scene_dur:.2f}",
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
        str(out_scene),
    ]

    proc = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=180,
        creationflags=_subprocess_flags(),
    )
    if proc.returncode != 0 or not out_scene.is_file() or out_scene.stat().st_size < 1024:
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-280:]
        raise APIError(f"Sahne birleştirme hatası: {err_txt}", code="FFMPEG_FAILED")


def _concat_av_scenes(scene_files: list[Path], out_path: Path) -> None:
    ffmpeg_exe = _get_ffmpeg_exe()
    cmd: list[str] = [ffmpeg_exe, "-y"]
    inputs_str = []
    for i, sf in enumerate(scene_files):
        cmd += ["-i", str(sf)]
        inputs_str.append(f"[{i}:v][{i}:a]")

    fc = f"{''.join(inputs_str)}concat=n={len(scene_files)}:v=1:a=1[v][a]"
    cmd += [
        "-filter_complex",
        fc,
        "-map",
        "[v]",
        "-map",
        "[a]",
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
    proc = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=300,
        creationflags=_subprocess_flags(),
    )
    if proc.returncode != 0 or not out_path.is_file() or out_path.stat().st_size < 1024:
        err_txt = proc.stderr.decode("utf-8", errors="ignore").strip()[-320:]
        raise APIError(f"YouTube video birleştirme hatası: {err_txt}", code="FFMPEG_FAILED")


def render_youtube_video(
    scenes: list[dict[str, Any]],
    title: str = "",
    model_id: str = "local_motion",
    aspect_ratio: str = "16:9",
    resolution: str = "1080p",
    style_id: str = "cinematic",
    voice_id: str = "tr-TR-AhmetNeural",
    ambient_id: str = "cinematic_drone",
    music_path: str = "",
    burn_subtitles: bool = True,
    auto_translate: bool = True,
    character_id: str = "",
    chain_prev_frame: bool = True,
    master_seed: int | None = None,
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Render a multi-scene long-form YouTube / Shorts MP4 with synced TTS, subtitles, and music."""
    v = vault or Vault()
    model = VIDEO_MODEL_MAP.get(model_id)
    if not model:
        return {"ok": False, "error": f"Geçersiz video motoru: {model_id}"}

    cleaned = _normalize_scenes(scenes or [])
    if not cleaned:
        return {"ok": False, "error": "Üretilecek en az 1 sahne ekleyin."}

    if model["requires_key"]:
        provider = str(model["provider"])
        if not v.get_raw_key(provider):
            return {
                "ok": False,
                "error": f"Bu motor için {provider.upper()} API anahtarı gerekli. Ayarlar sekmesinden ekleyebilirsiniz.",
            }

    res_key = resolution if resolution in VIDEO_RESOLUTIONS else "1080p"
    ratio_key = aspect_ratio if aspect_ratio in VIDEO_RESOLUTIONS[res_key] else "16:9"
    target_w, target_h = VIDEO_RESOLUTIONS[res_key][ratio_key]
    style_key = style_id if style_id in STYLE_MAP else "cinematic"
    fps = 24

    music_file: Path | None = None
    if music_path:
        try:
            music_file = load_reference_audio(music_path)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    short_hex = uuid.uuid4().hex[:6]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = _slugify(title or cleaned[0]["visual_prompt"], max_len=24)
    out_path = VIDEOS_DIR / f"{timestamp}_yt_{slug}_{short_hex}.mp4"
    work_dir = VIDEOS_DIR / f"_yt_{short_hex}"
    work_dir.mkdir(parents=True, exist_ok=True)

    total = len(cleaned)
    start_t = time.perf_counter()
    scene_files: list[Path] = []
    total_duration = 0.0

    # Shared identity / visual continuity state across all scenes
    char_entry = get_character(character_id) if character_id else None
    char_img: tuple[bytes, str] | None = None
    if char_entry and char_entry.get("image_path"):
        try:
            char_img = _load_reference_image(str(char_entry["image_path"]))
        except Exception:
            char_img = None
    try:
        if master_seed is not None and int(master_seed) > 0:
            shared_seed = int(master_seed)
        elif char_entry and int(char_entry.get("seed") or 0) > 0:
            shared_seed = int(char_entry["seed"])
        else:
            shared_seed = random.randint(100000, 999999999)
    except (TypeError, ValueError):
        shared_seed = random.randint(100000, 999999999)

    char_desc_en = ""
    if char_entry and str(char_entry.get("description") or "").strip():
        char_desc_en = str(char_entry["description"]).strip()
        if auto_translate:
            char_desc_en, _, _ = translate_prompt_to_english(char_desc_en)
    scene_bible = ""
    if not char_entry and (title or "").strip():
        bible_raw = (title or "").strip()
        if auto_translate:
            bible_raw, _, _ = translate_prompt_to_english(bible_raw)
        scene_bible = f"consistent color palette, lighting, environment and subjects for '{bible_raw}'"
    prev_last_frame_path = ""

    _set_progress(active=True, current_scene=0, total_scenes=total, percent=2, phase="Hazırlanıyor...")
    try:
        for idx, sc in enumerate(cleaned):
            pct_base = int((idx / float(total)) * 84) + 2
            _set_progress(
                active=True,
                current_scene=idx + 1,
                total_scenes=total,
                percent=pct_base,
                phase=f"Sahne {idx + 1}/{total} — Ses & görsel hazırlanıyor...",
            )

            # 1. Optional neural voiceover for this scene
            voice_file: Path | None = None
            voice_dur = 0.0
            narration = sc["narration"].strip()
            if voice_id and voice_id != "none" and narration:
                voice_file = work_dir / f"s{idx:02d}_vo.mp3"
                voice_dur = generate_voiceover_mp3(narration, voice_id, voice_file, vault=v)

            scene_dur = max(float(sc["duration"]), (voice_dur + 0.55) if voice_dur > 0 else float(sc["duration"]))
            total_duration += scene_dur

            # 2. Generate visual clip for this scene with shared identity & continuity
            raw_clip = work_dir / f"s{idx:02d}_raw.mp4"
            vis_prompt = sc["visual_prompt"]
            if auto_translate:
                vis_prompt, _, _ = translate_prompt_to_english(vis_prompt)
            style_suffix = STYLE_MAP.get(style_key, {}).get("suffix", "")
            if style_suffix:
                vis_prompt = f"{vis_prompt}, {style_suffix}"
            vis_prompt = build_consistency_prompt(vis_prompt, char_desc_en, scene_bible)

            if model_id == "local_motion":
                img_path_str = str(sc.get("image_path") or "").strip()
                if img_path_str:
                    base_bytes, _ = _load_reference_image(img_path_str)
                elif char_img is not None:
                    base_bytes, _ = _generate_base_keyframe(
                        vis_prompt,
                        ratio_key,
                        v,
                        resolution="high" if res_key == "1080p" else "medium",
                        ref_img=char_img,
                    )
                else:
                    chain_ref: tuple[bytes, str] | None = None
                    if idx > 0 and chain_prev_frame and prev_last_frame_path:
                        try:
                            chain_ref = _load_reference_image(prev_last_frame_path)
                        except Exception:
                            chain_ref = None
                    base_bytes, _ = _generate_base_keyframe(
                        vis_prompt,
                        ratio_key,
                        v,
                        resolution="high" if res_key == "1080p" else "medium",
                        ref_img=chain_ref,
                    )
                _render_motion_mp4(
                    base_bytes,
                    None,
                    raw_clip,
                    work_dir / f"s{idx:02d}_t.jpg",
                    target_w,
                    target_h,
                    max(3, int(round(scene_dur))),
                    fps=fps,
                    motion_id=sc["motion"],
                )
            else:
                img_path_str = str(sc.get("image_path") or "").strip()
                if img_path_str:
                    _load_reference_image(img_path_str)
                    anchor_path = img_path_str
                elif idx > 0 and chain_prev_frame and prev_last_frame_path:
                    anchor_path = prev_last_frame_path
                elif char_entry:
                    anchor_path = str(char_entry["image_path"])
                else:
                    anchor_path = ""
                # vis_prompt already includes translation, style suffix, and character consistency prefix.
                gen_res = generate_video(
                    prompt=vis_prompt,
                    mode="i2v" if anchor_path else "t2v",
                    model_id=model_id,
                    aspect_ratio=ratio_key,
                    duration=min(10, max(4, int(round(scene_dur)))),
                    resolution=res_key,
                    motion_id=sc["motion"],
                    style_id="none",
                    auto_translate=False,
                    start_frame_path=anchor_path,
                    generate_audio=bool(model["has_audio"]),
                    character_id="",
                    seed=shared_seed,
                    vault=v,
                )
                if not gen_res.get("ok"):
                    raise APIError(
                        str(gen_res.get("error") or f"Sahne {idx + 1} üretilemedi."),
                        code=str(gen_res.get("error_code") or "API_ERROR"),
                    )
                generated_path = Path(gen_res["abs_path"])
                shutil.move(str(generated_path), str(raw_clip))
                (THUMBS_DIR / f"{generated_path.stem}.jpg").unlink(missing_ok=True)

            if chain_prev_frame and idx < total - 1:
                try:
                    last_bytes, _ = _extract_video_frame(raw_clip, "last")
                    lf_path = work_dir / f"s{idx:02d}_last.jpg"
                    lf_path.write_bytes(last_bytes)
                    prev_last_frame_path = str(lf_path)
                except Exception:
                    pass

            # 3. Optional burned-in UTF-8 subtitle overlay
            sub_png: Path | None = None
            if burn_subtitles and narration:
                sub_png = _render_subtitle_overlay(
                    narration, target_w, target_h, work_dir / f"s{idx:02d}_sub.png"
                )

            # 4. Normalize video + subtitle + audio into matching scene MP4
            final_scene = work_dir / f"s{idx:02d}_final.mp4"
            _finalize_scene_clip(
                raw_clip,
                final_scene,
                target_w,
                target_h,
                scene_dur,
                fps=fps,
                voice_path=voice_file,
                subtitle_png=sub_png,
            )
            scene_files.append(final_scene)

        # 5. Concatenate all scenes with locked A/V sync
        _set_progress(
            active=True,
            current_scene=total,
            total_scenes=total,
            percent=88,
            phase="Sahneler birleştiriliyor...",
        )
        merged_mp4 = work_dir / "merged.mp4"
        _concat_av_scenes(scene_files, merged_mp4)

        # 6. Optional ambient / custom background music mix underneath voiceover
        has_bg = music_file is not None or (ambient_id and ambient_id != "none")
        if has_bg:
            _set_progress(
                active=True,
                current_scene=total,
                total_scenes=total,
                percent=94,
                phase="Müzik & ortam sesi miksleniyor...",
            )
            # Extract merged audio track as voice bed, then mix gently with ambient/music
            merged_vo = work_dir / "merged_vo.wav"
            ffmpeg_exe = _get_ffmpeg_exe()
            subprocess.run(
                [ffmpeg_exe, "-y", "-i", str(merged_mp4), "-vn", "-c:a", "pcm_s16le", str(merged_vo)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=60,
                creationflags=_subprocess_flags(),
            )
            has_speech_bed = (
                merged_vo.is_file()
                and merged_vo.stat().st_size > 1024
                and (voice_id != "none" or bool(model["has_audio"]))
            )
            mix_audio_into_video(
                merged_mp4,
                out_path,
                voice_path=merged_vo if has_speech_bed else None,
                music_path=music_file,
                ambient_id=ambient_id,
                target_duration=total_duration,
                preserve_source_audio=False,
            )
        else:
            shutil.move(str(merged_mp4), str(out_path))

        thumb_data_url = ensure_video_thumbnail(out_path)
        actual_dur = probe_media_duration(out_path) or total_duration
        size_bytes = out_path.stat().st_size
        elapsed_ms = int((time.perf_counter() - start_t) * 1000)

        _set_progress(active=False, current_scene=total, total_scenes=total, percent=100, phase="Tamamlandı")
        try:
            from usage_tracker import record_usage

            prov = "local" if model_id == "local_motion" else str(model.get("provider") or "local")
            record_usage(prov, model_id, "youtube_render", count=total)
        except Exception:
            pass
        return {
            "ok": True,
            "media_type": "video",
            "source_mode": "youtube",
            "mode": "youtube",
            "filename": out_path.name,
            "rel_path": f"outputs/videos/{out_path.name}",
            "abs_path": str(out_path),
            "thumb_data_url": thumb_data_url,
            "width": target_w,
            "height": target_h,
            "aspect_ratio": ratio_key,
            "resolution": res_key,
            "duration": round(actual_dur, 1),
            "scene_count": total,
            "fps": fps,
            "has_audio": bool((voice_id and voice_id != "none") or has_bg or model["has_audio"]),
            "model": model_id,
            "model_label": model["label"],
            "elapsed_ms": elapsed_ms,
            "size_kb": round(size_bytes / 1024, 1),
            "size_mb": round(size_bytes / (1024 * 1024), 2),
            "seed": shared_seed,
            "character_id": character_id if char_entry else "",
            "character_name": str(char_entry["name"]) if char_entry else "",
        }
    except APIError as exc:
        out_path.unlink(missing_ok=True)
        _set_progress(active=False, error=str(exc), phase="Hata")
        return {"ok": False, "error": str(exc), "error_code": exc.code}
    except Exception as exc:
        out_path.unlink(missing_ok=True)
        _set_progress(active=False, error=str(exc), phase="Hata")
        return {"ok": False, "error": str(exc), "error_code": "API_ERROR"}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

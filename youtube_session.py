"""Persistent YouTube Studio session cache & single-scene regeneration engine."""

from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from audio_engine import (
    generate_voiceover_mp3,
    load_reference_audio,
    mix_audio_into_video,
    probe_media_duration,
)
from characters import build_consistency_prompt, get_character
from generators import (
    APIError,
    OUTPUTS_DIR,
    STYLE_MAP,
    _load_reference_image,
    _slugify,
    translate_prompt_to_english,
)
from process_manager import run_managed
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


YT_SESSIONS_DIR = OUTPUTS_DIR / ".projects" / "yt_sessions"
_SAFE_SESSION_RE = re.compile(r"^[a-z0-9_-]{4,48}$")


def _subprocess_flags() -> int:
    return int(getattr(subprocess, "CREATE_NO_WINDOW", 0)) if sys.platform == "win32" else 0


def validate_session_dir(session_id: str) -> Path:
    sid = (session_id or "").strip().lower()
    if not sid or not _SAFE_SESSION_RE.match(sid):
        raise ValueError("Geçersiz YouTube oturum kimliği (session_id).")
    root = YT_SESSIONS_DIR.resolve()
    target = (YT_SESSIONS_DIR / sid).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("Geçersiz YouTube oturum yolu.") from exc
    return target


def create_session_dir(timestamp: str, short_hex: str) -> tuple[str, Path]:
    session_id = f"yt_{timestamp}_{short_hex}".lower()
    sdir = validate_session_dir(session_id)
    sdir.mkdir(parents=True, exist_ok=True)
    return session_id, sdir


def _manifest_path(session_dir: Path) -> Path:
    return session_dir / "manifest.json"


def save_session_manifest(session_id: str, manifest: dict[str, Any]) -> Path:
    session_dir = validate_session_dir(session_id)
    session_dir.mkdir(parents=True, exist_ok=True)
    mp = _manifest_path(session_dir)
    mp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return mp


def load_session_manifest(session_id: str) -> dict[str, Any]:
    session_dir = validate_session_dir(session_id)
    mp = _manifest_path(session_dir)
    if not mp.is_file():
        raise FileNotFoundError("YouTube oturum kaydı bulunamadı.")
    data = json.loads(mp.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("YouTube oturum manifest dosyası bozuk.")
    return data


def _cleanup_old_scene_versions(session_dir: Path, scene_index: int, keep_version: int) -> None:
    prefix = f"s{scene_index:02d}_v"
    keep_tag = f"s{scene_index:02d}_v{keep_version}_"
    for p in session_dir.glob(f"{prefix}*"):
        if not p.is_file():
            continue
        if p.name.startswith(keep_tag):
            continue
        try:
            p.unlink(missing_ok=True)
        except OSError:
            pass


def _resolve_character_context(
    character_id: str,
    title: str,
    auto_translate: bool,
) -> tuple[dict[str, Any] | None, tuple[bytes, str] | None, str, str]:
    char_entry = get_character(character_id) if character_id else None
    char_img: tuple[bytes, str] | None = None
    if char_entry and char_entry.get("image_path"):
        try:
            char_img = _load_reference_image(str(char_entry["image_path"]))
        except Exception:
            char_img = None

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

    return char_entry, char_img, char_desc_en, scene_bible


def render_single_scene_clip(
    session_dir: Path,
    scene_index: int,
    scene: dict[str, Any],
    version: int,
    *,
    model_id: str,
    aspect_ratio: str,
    resolution: str,
    style_id: str,
    voice_id: str,
    burn_subtitles: bool,
    auto_translate: bool,
    target_w: int,
    target_h: int,
    fps: int,
    shared_seed: int,
    char_entry: dict[str, Any] | None,
    char_img: tuple[bytes, str] | None,
    char_desc_en: str,
    scene_bible: str,
    prev_last_frame_path: str,
    chain_prev_frame: bool,
    vault: Vault,
) -> dict[str, Any]:
    """Render and normalize one versioned scene clip inside a persistent YouTube session dir."""
    from youtube_studio import _finalize_scene_clip, _render_subtitle_overlay

    ver = max(1, int(version))
    tag = f"s{scene_index:02d}_v{ver}"

    # 1. Optional neural voiceover for this scene
    voice_file: Path | None = None
    voice_dur = 0.0
    narration = str(scene.get("narration") or "").strip()
    if voice_id and voice_id != "none" and narration:
        voice_file = session_dir / f"{tag}_vo.mp3"
        voice_dur = generate_voiceover_mp3(narration, voice_id, voice_file, vault=vault)

    base_dur = float(scene.get("duration") or 7)
    scene_dur = max(base_dur, (voice_dur + 0.55) if voice_dur > 0 else base_dur)

    # 2. Generate visual clip for this scene with shared identity & continuity
    raw_clip = session_dir / f"{tag}_raw.mp4"
    vis_prompt = str(scene.get("visual_prompt") or narration).strip()
    if auto_translate:
        vis_prompt, _, _ = translate_prompt_to_english(vis_prompt)
    style_suffix = STYLE_MAP.get(style_id, {}).get("suffix", "")
    if style_suffix:
        vis_prompt = f"{vis_prompt}, {style_suffix}"
    vis_prompt = build_consistency_prompt(vis_prompt, char_desc_en, scene_bible)

    motion_id = str(scene.get("motion") or "ken_burns")
    if motion_id not in MOTION_MAP:
        motion_id = "ken_burns"
    img_path_str = str(scene.get("image_path") or "").strip()

    if model_id == "local_motion":
        if img_path_str:
            base_bytes, _ = _load_reference_image(img_path_str)
        elif char_img is not None:
            base_bytes, _ = _generate_base_keyframe(
                vis_prompt,
                aspect_ratio,
                vault,
                resolution="high" if resolution == "1080p" else "medium",
                ref_img=char_img,
            )
        else:
            chain_ref: tuple[bytes, str] | None = None
            if scene_index > 0 and chain_prev_frame and prev_last_frame_path:
                try:
                    chain_ref = _load_reference_image(prev_last_frame_path)
                except Exception:
                    chain_ref = None
            base_bytes, _ = _generate_base_keyframe(
                vis_prompt,
                aspect_ratio,
                vault,
                resolution="high" if resolution == "1080p" else "medium",
                ref_img=chain_ref,
            )
        _render_motion_mp4(
            base_bytes,
            None,
            raw_clip,
            session_dir / f"{tag}_t.jpg",
            target_w,
            target_h,
            max(3, int(round(scene_dur))),
            fps=fps,
            motion_id=motion_id,
        )
    else:
        if img_path_str:
            _load_reference_image(img_path_str)
            anchor_path = img_path_str
        elif scene_index > 0 and chain_prev_frame and prev_last_frame_path:
            anchor_path = prev_last_frame_path
        elif char_entry and char_entry.get("image_path"):
            anchor_path = str(char_entry["image_path"])
        else:
            anchor_path = ""
        model_info = VIDEO_MODEL_MAP.get(model_id, {})
        gen_res = generate_video(
            prompt=vis_prompt,
            mode="i2v" if anchor_path else "t2v",
            model_id=model_id,
            aspect_ratio=aspect_ratio,
            duration=min(10, max(4, int(round(scene_dur)))),
            resolution=resolution,
            motion_id=motion_id,
            style_id="none",
            auto_translate=False,
            start_frame_path=anchor_path,
            generate_audio=bool(model_info.get("has_audio")),
            character_id="",
            seed=shared_seed,
            vault=vault,
        )
        if not gen_res.get("ok"):
            raise APIError(
                str(gen_res.get("error") or f"Sahne {scene_index + 1} üretilemedi."),
                code=str(gen_res.get("error_code") or "API_ERROR"),
            )
        generated_path = Path(gen_res["abs_path"])
        shutil.move(str(generated_path), str(raw_clip))
        (THUMBS_DIR / f"{generated_path.stem}.jpg").unlink(missing_ok=True)

    # Extract last frame for optional continuity chaining
    lf_path: Path | None = None
    try:
        last_bytes, _ = _extract_video_frame(raw_clip, "last")
        cand_lf = session_dir / f"{tag}_last.jpg"
        cand_lf.write_bytes(last_bytes)
        lf_path = cand_lf
    except Exception:
        lf_path = None

    # 3. Optional burned-in UTF-8 subtitle overlay
    sub_png: Path | None = None
    if burn_subtitles and narration:
        sub_png = _render_subtitle_overlay(
            narration, target_w, target_h, session_dir / f"{tag}_sub.png"
        )

    # 4. Normalize video + subtitle + audio into matching scene MP4
    final_scene = session_dir / f"{tag}_final.mp4"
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

    thumb_data_url = ensure_video_thumbnail(final_scene)
    actual_dur = round(float(probe_media_duration(final_scene) or scene_dur), 2)
    _cleanup_old_scene_versions(session_dir, scene_index, ver)

    return {
        "scene_index": scene_index,
        "id": int(scene.get("id") or (scene_index + 1)),
        "visual_prompt": str(scene.get("visual_prompt") or vis_prompt),
        "narration": narration,
        "duration": int(round(base_dur)),
        "actual_duration": actual_dur,
        "motion": motion_id,
        "image_path": img_path_str,
        "model_id": model_id,
        "seed": int(shared_seed),
        "version": ver,
        "clip_path": str(final_scene),
        "raw_path": str(raw_clip),
        "last_frame_path": str(lf_path) if lf_path else "",
        "thumb_data_url": thumb_data_url,
        "updated_at": datetime.now().strftime("%H:%M:%S"),
    }


def _validate_session_clip(session_dir: Path, raw_path: str) -> Path:
    sroot = session_dir.resolve()
    cand = Path(raw_path or "").resolve()
    try:
        cand.relative_to(sroot)
    except ValueError as exc:
        raise ValueError("Sahne klibi oturum klasörü dışında.") from exc
    if not cand.is_file():
        raise FileNotFoundError(f"Önbelleklenen sahne klibi bulunamadı: {cand.name}")
    return cand


def reassemble_youtube_session(
    session_id: str,
    *,
    ambient_id: str = "",
    music_path: str = "",
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Re-concatenate all cached scenes in a session into a fresh output MP4."""
    from youtube_studio import _concat_av_scenes

    _ = vault  # reserved for future cloud audio hooks
    try:
        session_dir = validate_session_dir(session_id)
        manifest = load_session_manifest(session_id)
    except Exception as exc:
        return {"ok": False, "error": str(exc), "error_code": "SESSION_ERROR"}

    scenes = manifest.get("scenes") or []
    if not scenes:
        return {"ok": False, "error": "Birleştirilecek sahne bulunamadı.", "error_code": "SESSION_ERROR"}

    try:
        scene_files = [_validate_session_clip(session_dir, str(sc.get("clip_path") or "")) for sc in scenes]
    except Exception as exc:
        return {"ok": False, "error": str(exc), "error_code": "SESSION_ERROR"}

    eff_ambient = ambient_id if ambient_id != "" else str(manifest.get("ambient_id") or "none")
    eff_music_raw = music_path if music_path != "" else str(manifest.get("music_path") or "")
    music_file: Path | None = None
    if eff_music_raw:
        try:
            music_file = load_reference_audio(eff_music_raw)
        except Exception as exc:
            return {"ok": False, "error": str(exc), "error_code": "AUDIO_FAILED"}

    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_hex = uuid.uuid4().hex[:6]
    title = str(manifest.get("title") or scenes[0].get("visual_prompt") or "youtube")
    slug = _slugify(title, max_len=24)
    out_path = VIDEOS_DIR / f"{timestamp}_yt_{slug}_{short_hex}.mp4"

    merged_mp4 = session_dir / f"_merged_{short_hex}.mp4"
    merged_vo = session_dir / f"_merged_{short_hex}.wav"
    total_duration = sum(float(sc.get("actual_duration") or sc.get("duration") or 5.0) for sc in scenes)
    model_id = str(manifest.get("model_id") or "local_motion")
    model = VIDEO_MODEL_MAP.get(model_id, {"label": model_id, "has_audio": False})
    voice_id = str(manifest.get("voice_id") or "none")
    has_bg = music_file is not None or (eff_ambient and eff_ambient != "none")

    try:
        _concat_av_scenes(scene_files, merged_mp4)
        if has_bg:
            ffmpeg_exe = _get_ffmpeg_exe()
            run_managed(
                [ffmpeg_exe, "-y", "-i", str(merged_mp4), "-vn", "-c:a", "pcm_s16le", str(merged_vo)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=60,
                creationflags=_subprocess_flags(),category="youtube",)
            has_speech_bed = (
                merged_vo.is_file()
                and merged_vo.stat().st_size > 1024
                and (voice_id != "none" or bool(model.get("has_audio")))
            )
            mix_audio_into_video(
                merged_mp4,
                out_path,
                voice_path=merged_vo if has_speech_bed else None,
                music_path=music_file,
                ambient_id=eff_ambient,
                target_duration=total_duration,
                preserve_source_audio=False,
            )
        else:
            shutil.move(str(merged_mp4), str(out_path))

        thumb_data_url = ensure_video_thumbnail(out_path)
        actual_dur = probe_media_duration(out_path) or total_duration
        size_bytes = out_path.stat().st_size
        target_w = int(manifest.get("target_w") or 1280)
        target_h = int(manifest.get("target_h") or 720)
        ratio_key = str(manifest.get("aspect_ratio") or "16:9")
        res_key = str(manifest.get("resolution") or "1080p")
        fps = int(manifest.get("fps") or 24)
        char_id = str(manifest.get("character_id") or "")
        char_entry = get_character(char_id) if char_id else None

        manifest["ambient_id"] = eff_ambient
        manifest["music_path"] = eff_music_raw
        manifest["last_output"] = str(out_path)
        save_session_manifest(session_id, manifest)

        return {
            "ok": True,
            "media_type": "video",
            "source_mode": "youtube",
            "mode": "youtube",
            "session_id": session_id,
            "scene_clips": scenes,
            "filename": out_path.name,
            "rel_path": f"outputs/videos/{out_path.name}",
            "abs_path": str(out_path),
            "thumb_data_url": thumb_data_url,
            "width": target_w,
            "height": target_h,
            "aspect_ratio": ratio_key,
            "resolution": res_key,
            "duration": round(float(actual_dur), 1),
            "scene_count": len(scenes),
            "fps": fps,
            "has_audio": bool((voice_id and voice_id != "none") or has_bg or model.get("has_audio")),
            "model": model_id,
            "model_label": str(model.get("label") or model_id),
            "elapsed_ms": 0,
            "size_kb": round(size_bytes / 1024, 1),
            "size_mb": round(size_bytes / (1024 * 1024), 2),
            "seed": int(manifest.get("master_seed") or 0),
            "character_id": char_id if char_entry else "",
            "character_name": str(char_entry["name"]) if char_entry else "",
        }
    except APIError as exc:
        out_path.unlink(missing_ok=True)
        return {"ok": False, "error": str(exc), "error_code": exc.code}
    except Exception as exc:
        out_path.unlink(missing_ok=True)
        return {"ok": False, "error": str(exc), "error_code": "API_ERROR"}
    finally:
        merged_mp4.unlink(missing_ok=True)
        merged_vo.unlink(missing_ok=True)


def rerender_youtube_scene(
    session_id: str,
    scene_index: int,
    scene_override: dict[str, Any] | None = None,
    *,
    model_id: str = "",
    new_seed: bool = True,
    auto_reassemble: bool = True,
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Regenerate only one cached scene inside a YouTube session and optionally reassemble."""
    v = vault or Vault()
    try:
        session_dir = validate_session_dir(session_id)
        manifest = load_session_manifest(session_id)
    except Exception as exc:
        return {"ok": False, "error": str(exc), "error_code": "SESSION_ERROR"}

    scenes = manifest.get("scenes") or []
    idx = int(scene_index)
    if idx < 0 or idx >= len(scenes):
        return {"ok": False, "error": f"Geçersiz sahne sırası: {idx + 1}", "error_code": "SESSION_ERROR"}

    old_clip = dict(scenes[idx])
    eff_model = (model_id or str(manifest.get("model_id") or "local_motion")).strip()
    model = VIDEO_MODEL_MAP.get(eff_model)
    if not model:
        return {"ok": False, "error": f"Geçersiz video motoru: {eff_model}"}
    if model.get("requires_key"):
        provider = str(model.get("provider") or "")
        if not v.get_raw_key(provider):
            return {
                "ok": False,
                "error": f"Bu motor için {provider.upper()} API anahtarı gerekli. Ayarlar sekmesinden ekleyebilirsiniz.",
            }

    updated_scene = {
        "id": old_clip.get("id") or (idx + 1),
        "visual_prompt": str(old_clip.get("visual_prompt") or ""),
        "narration": str(old_clip.get("narration") or ""),
        "duration": int(old_clip.get("duration") or 7),
        "motion": str(old_clip.get("motion") or "ken_burns"),
        "image_path": str(old_clip.get("image_path") or ""),
    }
    if isinstance(scene_override, dict):
        if "visual_prompt" in scene_override and scene_override["visual_prompt"] is not None:
            vp = str(scene_override["visual_prompt"]).strip()
            if vp:
                updated_scene["visual_prompt"] = vp
        if "narration" in scene_override and scene_override["narration"] is not None:
            updated_scene["narration"] = str(scene_override["narration"]).strip()
        if "duration" in scene_override and scene_override["duration"] is not None:
            try:
                updated_scene["duration"] = max(4, min(20, int(round(float(scene_override["duration"])))))
            except (TypeError, ValueError):
                pass
        if "motion" in scene_override and scene_override["motion"] in MOTION_MAP:
            updated_scene["motion"] = str(scene_override["motion"])
        if "image_path" in scene_override and scene_override["image_path"] is not None:
            updated_scene["image_path"] = str(scene_override["image_path"]).strip()

    if not updated_scene["visual_prompt"] and updated_scene["narration"]:
        updated_scene["visual_prompt"] = updated_scene["narration"]

    res_key = str(manifest.get("resolution") or "1080p")
    if res_key not in VIDEO_RESOLUTIONS:
        res_key = "1080p"
    ratio_key = str(manifest.get("aspect_ratio") or "16:9")
    if ratio_key not in VIDEO_RESOLUTIONS[res_key]:
        ratio_key = "16:9"
    target_w = int(manifest.get("target_w") or VIDEO_RESOLUTIONS[res_key][ratio_key][0])
    target_h = int(manifest.get("target_h") or VIDEO_RESOLUTIONS[res_key][ratio_key][1])
    fps = int(manifest.get("fps") or 24)
    auto_translate = bool(manifest.get("auto_translate", True))
    burn_subtitles = bool(manifest.get("burn_subtitles", True))
    chain_prev_frame = bool(manifest.get("chain_prev_frame", True))
    style_id = str(manifest.get("style_id") or "cinematic")
    voice_id = str(manifest.get("voice_id") or "none")
    title = str(manifest.get("title") or "")
    char_id = str(manifest.get("character_id") or "")

    char_entry, char_img, char_desc_en, scene_bible = _resolve_character_context(
        char_id, title, auto_translate
    )
    scene_seed = (
        random.randint(100000, 999999999)
        if new_seed
        else int(manifest.get("master_seed") or random.randint(100000, 999999999))
    )
    prev_last = ""
    if idx > 0 and chain_prev_frame:
        cand_prev = str(scenes[idx - 1].get("last_frame_path") or "")
        if cand_prev and Path(cand_prev).is_file():
            prev_last = cand_prev

    next_ver = int(old_clip.get("version") or 1) + 1
    try:
        new_clip = render_single_scene_clip(
            session_dir=session_dir,
            scene_index=idx,
            scene=updated_scene,
            version=next_ver,
            model_id=eff_model,
            aspect_ratio=ratio_key,
            resolution=res_key,
            style_id=style_id,
            voice_id=voice_id,
            burn_subtitles=burn_subtitles,
            auto_translate=auto_translate,
            target_w=target_w,
            target_h=target_h,
            fps=fps,
            shared_seed=scene_seed,
            char_entry=char_entry,
            char_img=char_img,
            char_desc_en=char_desc_en,
            scene_bible=scene_bible,
            prev_last_frame_path=prev_last,
            chain_prev_frame=chain_prev_frame,
            vault=v,
        )
    except APIError as exc:
        return {"ok": False, "error": str(exc), "error_code": exc.code}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "error_code": "API_ERROR"}

    scenes[idx] = new_clip
    manifest["scenes"] = scenes
    save_session_manifest(session_id, manifest)

    result: dict[str, Any] = {
        "ok": True,
        "session_id": session_id,
        "scene_index": idx,
        "scene_clip": new_clip,
        "scene_clips": scenes,
    }
    if auto_reassemble:
        assembled = reassemble_youtube_session(session_id, vault=v)
        if not assembled.get("ok"):
            return {
                "ok": False,
                "error": str(assembled.get("error") or "Yeniden birleştirme başarısız."),
                "error_code": str(assembled.get("error_code") or "FFMPEG_FAILED"),
                "scene_clip": new_clip,
                "scene_clips": scenes,
            }
        result["video"] = assembled
    return result


def get_youtube_session(session_id: str) -> dict[str, Any]:
    """Load a persisted YouTube session and return its manifest & valid cached scene clips."""
    try:
        session_dir = validate_session_dir(session_id)
        manifest = load_session_manifest(session_id)
    except Exception as exc:
        return {"ok": False, "error": str(exc), "error_code": "SESSION_ERROR"}

    valid_clips: list[dict[str, Any]] = []
    for sc in manifest.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        clip_p = str(sc.get("clip_path") or "")
        exists = False
        if clip_p:
            try:
                _validate_session_clip(session_dir, clip_p)
                exists = True
            except Exception:
                exists = False
        entry = dict(sc)
        entry["exists"] = exists
        valid_clips.append(entry)

    return {
        "ok": True,
        "session_id": session_id,
        "manifest": manifest,
        "scene_clips": valid_clips,
    }

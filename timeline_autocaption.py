"""Timeline-aligned Whisper Auto-Captioning (MOD-02T) for Prometheus (STUDIO-01)."""

from __future__ import annotations

import subprocess
import uuid
from pathlib import Path
from typing import Any

from audio_engine import AUDIO_DIR, probe_media_info
from process_manager import JobCancelledError, default_subprocess_flags, run_managed
from timeline_fx import build_atempo_chain
from timeline_studio import AUDIO_EXTS, IMAGE_EXTS, VIDEO_EXTS, _validate_output_media
from timeline_subtitles import apply_caption_template
from vault import Vault
from video_generators import _get_ffmpeg_exe

MAX_TIMELINE_CAPTIONS = 40


def _clamp_float(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default
    if num != num:
        return default
    return max(lo, min(hi, num))


def _chunk_words(text: str, max_words: int, max_chars: int) -> list[str]:
    words = [w for w in str(text or "").strip().split() if w]
    if not words:
        return []
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for w in words:
        next_len = cur_len + (1 if cur else 0) + len(w)
        if cur and (len(cur) >= max_words or next_len > max_chars):
            chunks.append(" ".join(cur))
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len = next_len
    if cur:
        chunks.append(" ".join(cur))
    return chunks


def split_cues_for_captions(
    raw_cues: list[dict[str, Any]],
    *,
    max_words: int = 6,
    max_chars: int = 44,
    min_dur: float = 0.45,
    template_id: str = "studio_bar",
) -> list[dict[str, Any]]:
    """Split Whisper transcript cues into punchy, synced, styled T1 caption blocks."""
    mw = max(2, min(16, int(max_words or 6)))
    mc = max(16, min(90, int(max_chars or 44)))
    out: list[dict[str, Any]] = []

    for cue in raw_cues or []:
        if not isinstance(cue, dict):
            continue
        txt = str(cue.get("text") or "").strip()
        if not txt:
            continue
        st = max(0.0, float(cue.get("start_sec") or 0.0))
        en = float(cue.get("end_sec") or (st + 2.5))
        if en < st + min_dur:
            en = st + max(min_dur, 0.8)

        chunks = _chunk_words(txt, mw, mc)
        if not chunks:
            continue
        if len(chunks) == 1:
            base = {
                "start_sec": round(st, 2),
                "end_sec": round(en, 2),
                "text": chunks[0],
            }
            out.append(apply_caption_template(base, template_id))
            continue

        span = max(min_dur * len(chunks), en - st)
        weights = [max(3, len(c)) for c in chunks]
        total_w = float(sum(weights))
        cursor = st
        for idx, (chunk, w) in enumerate(zip(chunks, weights)):
            if idx == len(chunks) - 1:
                c_end = max(cursor + min_dur, st + span)
            else:
                c_dur = max(min_dur, span * (w / total_w))
                c_end = cursor + c_dur
            base = {
                "start_sec": round(cursor, 2),
                "end_sec": round(c_end, 2),
                "text": chunk,
            }
            out.append(apply_caption_template(base, template_id))
            cursor = c_end

    # Respect timeline subtitle engine cap cleanly by merging trailing pairs if > MAX_TIMELINE_CAPTIONS
    while len(out) > MAX_TIMELINE_CAPTIONS:
        last = out.pop()
        prev = out[-1]
        merged_txt = f"{prev['text']} {last['text']}".strip()
        if len(merged_txt) > 160:
            merged_txt = merged_txt[:157].rstrip() + "..."
        prev["text"] = merged_txt
        prev["end_sec"] = round(max(float(prev["end_sec"]), float(last["end_sec"])), 2)

    return out


def _probe_v1_segments(
    clips: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, Any]], bool, float]:
    segments: list[dict[str, Any]] = []
    any_audible = False
    total_dur = 0.0
    for c in (clips or [])[:40]:
        if not isinstance(c, dict):
            continue
        is_img = str(c.get("media_type") or "").lower() == "image"
        raw_p = str(c.get("video_path") or c.get("image_path") or "").strip()
        if not raw_p:
            continue
        src = _validate_output_media(raw_p, VIDEO_EXTS | IMAGE_EXTS)
        if src.suffix.lower() in IMAGE_EXTS:
            is_img = True
        spd = _clamp_float(c.get("speed"), 0.25, 4.0, 1.0)
        muted = bool(c.get("muted"))
        vol = _clamp_float(c.get("volume"), 0.0, 2.0, 1.0)
        if is_img:
            st = max(0.0, float(c.get("start_sec") or 0.0))
            en = float(c.get("end_sec") or 4.0)
            out_dur = max(0.3, min(60.0, (en - st) if en > st + 0.1 else float(c.get("duration") or 4.0)))
            segments.append({"has_audio": False, "path": src, "start": 0.0, "end": out_dur, "speed": 1.0, "out_dur": out_dur})
            total_dur += out_dur
            continue

        info = probe_media_info(src)
        src_dur = float(info.get("duration") or 0.0)
        st = max(0.0, float(c.get("start_sec") or 0.0))
        if src_dur > 0:
            st = min(st, max(0.0, src_dur - 0.1))
            en_raw = float(c.get("end_sec") or src_dur)
            en = max(st + 0.2, min(src_dur, en_raw if en_raw > st + 0.1 else src_dur))
        else:
            en = max(st + 0.5, float(c.get("end_sec") or (st + 5.0)))
        out_dur = max(0.2, (en - st) / spd)
        audible = bool(info.get("has_audio")) and not muted and vol > 0.01
        if audible:
            any_audible = True
        segments.append({"has_audio": audible, "path": src, "start": st, "end": en, "speed": spd, "out_dur": out_dur})
        total_dur += out_dur
    return segments, any_audible, total_dur


def _probe_audio_tracks(
    audio_tracks: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, Any]], float]:
    tracks: list[dict[str, Any]] = []
    max_end = 0.0
    for tr in (audio_tracks or [])[:12]:
        if not isinstance(tr, dict):
            continue
        if bool(tr.get("muted")):
            continue
        vol = _clamp_float(tr.get("volume"), 0.0, 2.0, 1.0)
        if vol <= 0.01:
            continue
        raw_p = str(tr.get("abs_path") or tr.get("path") or "").strip()
        if not raw_p:
            continue
        src = _validate_output_media(raw_p, AUDIO_EXTS | VIDEO_EXTS)
        info = probe_media_info(src)
        if src.suffix.lower() in VIDEO_EXTS and not info.get("has_audio"):
            continue
        src_dur = float(info.get("duration") or 0.0)
        st = max(0.0, float(tr.get("start_sec") or 0.0))
        if src_dur > 0:
            st = min(st, max(0.0, src_dur - 0.1))
            en_raw = float(tr.get("end_sec") or src_dur)
            en = max(st + 0.15, min(src_dur, en_raw if en_raw > st + 0.1 else src_dur))
        else:
            en = max(st + 0.5, float(tr.get("end_sec") or (st + 5.0)))
        spd = _clamp_float(tr.get("speed"), 0.25, 4.0, 1.0)
        off = max(0.0, float(tr.get("offset_sec") or 0.0))
        dur = max(0.15, (en - st) / spd)
        max_end = max(max_end, off + dur)
        tracks.append({"path": src, "start": st, "end": en, "speed": spd, "offset": off, "dur": dur})
    return tracks, max_end


def extract_timeline_audio_for_whisper(
    clips: list[dict[str, Any]] | None,
    audio_tracks: list[dict[str, Any]] | None,
    source_mode: str,
    out_mp3: Path,
) -> tuple[Path, str, float]:
    """Extract timeline-aligned mono 16kHz 48kbps MP3 from V1 and/or A+ tracks."""
    v1_segs, v1_has_audio, v1_dur = _probe_v1_segments(clips)
    a_tracks, a_max_end = _probe_audio_tracks(audio_tracks)

    mode = (source_mode or "auto").strip().lower()
    if mode not in ("auto", "v1", "audio_tracks", "mix"):
        mode = "auto"

    if mode == "auto":
        if v1_has_audio:
            eff_mode = "v1"
        elif a_tracks:
            eff_mode = "audio_tracks"
        else:
            raise ValueError("Kurguda konuşma içeren video (V1) veya ses kanalı (A+) bulunamadı.")
    elif mode == "v1":
        if not v1_has_audio:
            raise ValueError("V1 zaman çizelgesinde sessiz olmayan bir video klibi bulunamadı.")
        eff_mode = "v1"
    elif mode == "audio_tracks":
        if not a_tracks:
            raise ValueError("A+ kanalında sessiz olmayan bir ses parçası bulunamadı.")
        eff_mode = "audio_tracks"
    else:
        if not v1_has_audio and not a_tracks:
            raise ValueError("Kurguda konuşma içeren video veya ses kanalı bulunamadı.")
        eff_mode = "mix" if (v1_has_audio and a_tracks) else ("v1" if v1_has_audio else "audio_tracks")

    total_dur = max(0.5, v1_dur if eff_mode == "v1" else (a_max_end if eff_mode == "audio_tracks" else max(v1_dur, a_max_end)))
    ffmpeg_exe = _get_ffmpeg_exe()
    cmd = [ffmpeg_exe, "-y"]
    fparts: list[str] = []
    mix_labels: list[str] = []
    inp_idx = 0

    if eff_mode in ("v1", "mix") and v1_segs:
        seg_labels: list[str] = []
        for s_idx, seg in enumerate(v1_segs):
            lbl = f"[v1s{s_idx}]"
            if seg["has_audio"]:
                cmd += ["-i", str(seg["path"])]
                atempo = build_atempo_chain(seg["speed"])
                fparts.append(
                    f"[{inp_idx}:a]atrim=start={seg['start']:.3f}:end={seg['end']:.3f},"
                    f"asetpts=PTS-STARTPTS,{atempo},aresample=16000,aformat=channel_layouts=mono,"
                    f"apad=whole_dur={seg['out_dur']:.3f},atrim=0:{seg['out_dur']:.3f}{lbl}"
                )
            else:
                cmd += ["-f", "lavfi", "-t", f"{seg['out_dur']:.3f}", "-i", "anullsrc=r=16000:cl=mono"]
                fparts.append(f"[{inp_idx}:a]aformat=channel_layouts=mono,atrim=0:{seg['out_dur']:.3f}{lbl}")
            seg_labels.append(lbl)
            inp_idx += 1
        if len(seg_labels) == 1:
            fparts.append(f"{seg_labels[0]}acopy[v1mix]")
        else:
            fparts.append(f"{''.join(seg_labels)}concat=n={len(seg_labels)}:v=0:a=1[v1mix]")
        mix_labels.append("[v1mix]")

    if eff_mode in ("audio_tracks", "mix") and a_tracks:
        cmd += ["-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", "anullsrc=r=16000:cl=mono"]
        fparts.append(f"[{inp_idx}:a]aformat=channel_layouts=mono,atrim=0:{total_dur:.3f}[abase]")
        mix_labels.append("[abase]")
        inp_idx += 1
        for t_idx, tr in enumerate(a_tracks):
            cmd += ["-i", str(tr["path"])]
            atempo = build_atempo_chain(tr["speed"])
            delay_ms = max(0, int(round(tr["offset"] * 1000.0)))
            delay_str = f",adelay={delay_ms}|{delay_ms}" if delay_ms > 0 else ""
            lbl = f"[at{t_idx}]"
            fparts.append(
                f"[{inp_idx}:a]atrim=start={tr['start']:.3f}:end={tr['end']:.3f},"
                f"asetpts=PTS-STARTPTS,{atempo},aresample=16000,aformat=channel_layouts=mono"
                f"{delay_str}{lbl}"
            )
            mix_labels.append(lbl)
            inp_idx += 1

    if len(mix_labels) == 1:
        fparts.append(f"{mix_labels[0]}atrim=0:{total_dur:.3f}[aout]")
    else:
        fparts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
            f"atrim=0:{total_dur:.3f}[aout]"
        )

    cmd += [
        "-filter_complex",
        ";".join(fparts),
        "-map",
        "[aout]",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "48k",
        str(out_mp3),
    ]
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    proc = run_managed(
        cmd,
        category="timeline",
        label="autocaption_extract",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=150,
        creationflags=default_subprocess_flags(),
        temp_paths=[out_mp3],
    )
    if proc.returncode != 0 or not out_mp3.is_file() or out_mp3.stat().st_size < 128:
        err_txt = (proc.stderr or b"").decode("utf-8", errors="ignore").strip()[-240:]
        raise RuntimeError(f"Kurgu ses parçası çıkarılamadı: {err_txt}")
    return out_mp3, eff_mode, round(total_dur, 2)


def auto_caption_timeline(
    clips: list[dict[str, Any]] | None,
    audio_tracks: list[dict[str, Any]] | None = None,
    *,
    source_mode: str = "auto",
    language: str = "",
    max_words: int = 6,
    template_id: str = "studio_bar",
    vault: Vault | None = None,
) -> dict[str, Any]:
    """Generate timeline-synced, styled T1 captions via Whisper from V1 video and/or A+ audio."""
    from audio_studio import transcribe_audio

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    tmp_mp3 = AUDIO_DIR / f"_ac_{uuid.uuid4().hex[:8]}.mp3"
    try:
        _, eff_mode, total_dur = extract_timeline_audio_for_whisper(
            clips, audio_tracks, source_mode, tmp_mp3
        )
        tr_res = transcribe_audio(str(tmp_mp3), language=language, vault=vault)
        if not tr_res.get("ok"):
            return {
                "ok": False,
                "error": str(tr_res.get("error") or "Otomatik altyazı başarısız oldu."),
                "error_code": str(tr_res.get("error_code") or "TRANSCRIBE_FAILED"),
            }

        raw_cues = tr_res.get("cues") or []
        if not raw_cues and tr_res.get("text"):
            raw_cues = [{"start_sec": 0.0, "end_sec": max(1.5, total_dur), "text": tr_res["text"]}]
        if not raw_cues:
            return {
                "ok": False,
                "error_code": "NO_SPEECH",
                "error": "Ses kanalında anlaşılır konuşma tespit edilemedi.",
            }

        styled_cues = split_cues_for_captions(
            raw_cues,
            max_words=max_words,
            template_id=template_id,
        )
        return {
            "ok": True,
            "cues": styled_cues,
            "cue_count": len(styled_cues),
            "text": str(tr_res.get("text") or ""),
            "source_used": eff_mode,
            "language": str(tr_res.get("language") or (language or "auto")),
            "template_id": template_id,
            "duration": total_dur,
        }
    except JobCancelledError:
        return {
            "ok": False,
            "cancelled": True,
            "error_code": "CANCELLED",
            "error": "Otomatik altyazı işlemi iptal edildi.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
            "error_code": getattr(exc, "code", "AUTO_CAPTION_FAILED"),
        }
    finally:
        try:
            tmp_mp3.unlink(missing_ok=True)
        except OSError:
            pass

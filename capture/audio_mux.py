"""Deterministic FFmpeg encoder & audio muxer supporting both v1 LockedVideoPlan and v2 VideoSpecV2.

Upgrades over v1:
  - BGM section start offset (-ss bgm_start_offset_sec) + smooth afade in/out
  - Calibrated SFX alignment: delay = target_frame - peak_lag_frames - output_aac_offset_frames
  - Voice mild compression prior to sidechain ducking
  - Explicit -ar 48000 output sample rate (fixes v1 loudnorm 96kHz upsampling)
  - Optional two-pass loudnorm measurement + optional include_bgm=False dual export
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any
from engine.audio.bgm_selector import load_calibrated_aac_offset
from engine.schema_v2 import VideoSpecV2
from engine.schema_v3 import VideoSpecV3
from planner.asset_matcher import AssetMatcher
from planner.schema import LockedVideoPlan

ROOT = Path(__file__).resolve().parent.parent


def _detect_sequence_pattern(seq_dir: Path) -> str:
    sample = next(seq_dir.glob("element-*.jpeg"), None)
    if sample is None:
        sample = next(seq_dir.glob("element-*.png"), None)
    if sample is None:
        raise FileNotFoundError(f"No element-*.jpeg or element-*.png frames found in {seq_dir}")
    stem = sample.stem
    digits = len(stem.split("-")[-1])
    ext = sample.suffix
    return str(seq_dir / f"element-%0{digits}d{ext}")


def _load_sfx_peak_lags() -> dict[str, float]:
    man = ROOT / "assets" / "sfx" / "sfx_manifest.json"
    if not man.exists():
        return {}
    try:
        cues = json.loads(man.read_text(encoding="utf-8")).get("cues", [])
        return {c["id"]: float(c.get("peak_lag_frames", 0.0)) for c in cues}
    except Exception:
        return {}


def _has_nvenc() -> bool:
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    res = subprocess.run([ffmpeg_bin, "-hide_banner", "-encoders"], capture_output=True, text=True, check=False)
    return "h264_nvenc" in (res.stdout or "")


def _write_ffmetadata_chapters(spec: VideoSpecV3, out_meta: Path) -> Path | None:
    seen: list[tuple[str, float, float]] = []
    cur_ch = None
    cur_start = 0.0
    cur_title = ""
    for b in spec.beats:
        if b.chapter_id != cur_ch:
            if cur_ch is not None:
                seen.append((cur_title, cur_start, b.start_sec))
            cur_ch = b.chapter_id
            cur_start = b.start_sec
            cur_title = b.chapter_title
    if cur_ch is not None:
        seen.append((cur_title, cur_start, float(spec.duration_sec or spec.beats[-1].end_sec)))
    if not seen:
        return None
    lines = [";FFMETADATA1"]
    for title, s_sec, e_sec in seen:
        lines.extend([
            "[CHAPTER]",
            "TIMEBASE=1/1000",
            f"START={int(round(s_sec * 1000))}",
            f"END={max(int(round(s_sec * 1000)) + 500, int(round(e_sec * 1000)))}",
            f"title={title}",
        ])
    out_meta.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_meta


def _extract_audio_params(plan: LockedVideoPlan | VideoSpecV2 | VideoSpecV3, matcher: AssetMatcher) -> dict[str, Any]:
    fps = float(plan.fps or 24)
    duration_sec = float(plan.duration_sec or (plan.total_frames / fps))
    if isinstance(plan, VideoSpecV3):
        aac_offset = load_calibrated_aac_offset()
        sfx_lags = _load_sfx_peak_lags()
        sfx_triggers: list[tuple[Path, int, float]] = []
        for beat in plan.beats:
            cue = beat.sfx_cue or ("slash" if beat.transition_in == "manga_slash" else ("paper_flip" if beat.transition_in == "paper_fold" else "paper_slide"))
            rel = matcher.resolve_sfx(cue)
            if rel and (ROOT / rel).exists():
                lag = sfx_lags.get(cue, 0.0)
                target_f = max(0.0, float(beat.start_frame) - lag - aac_offset)
                sfx_triggers.append((ROOT / rel, int(round((target_f / fps) * 1000.0)), 0.48))
            if beat.impact_word_frame > beat.start_frame + 6:
                pop_rel = matcher.resolve_sfx("pop_soft")
                if pop_rel and (ROOT / pop_rel).exists():
                    lag_p = sfx_lags.get("pop_soft", 0.0)
                    tf_p = max(0.0, float(beat.impact_word_frame) - lag_p - aac_offset)
                    sfx_triggers.append((ROOT / pop_rel, int(round((tf_p / fps) * 1000.0)), 0.42))
        return {
            "fps": fps,
            "duration_sec": duration_sec,
            "narration_wav": plan.narration_wav,
            "bgm_rel": plan.bgm.bgm_path,
            "bgm_offset_sec": float(plan.bgm.section_offset_sec),
            "bgm_vol_db": float(plan.bgm.bgm_volume_db),
            "duck_ratio": float(plan.bgm.duck_ratio),
            "fade_in": float(plan.bgm.fade_in_sec),
            "fade_out": float(plan.bgm.fade_out_sec),
            "sfx_triggers": sfx_triggers,
        }
    if isinstance(plan, VideoSpecV2):
        aac_offset = float(plan.audio.output_aac_offset_frames)
        bgm_rel = plan.audio.bgm_path
        bgm_offset_sec = float(plan.audio.bgm_start_offset_sec)
        bgm_vol_db = float(plan.audio.bgm_volume_db)
        duck_ratio = float(plan.audio.duck_ratio)
        fade_in = float(plan.audio.fade_in_sec)
        fade_out = float(plan.audio.fade_out_sec)
        sfx_lags = _load_sfx_peak_lags()

        sfx_triggers: list[tuple[Path, int, float]] = []
        for beat in plan.beats:
            for ev in beat.sfx_events:
                rel = ev.resolved_path or matcher.resolve_sfx(ev.cue_id)
                if not rel:
                    continue
                sfx_path = ROOT / rel
                if not sfx_path.exists():
                    continue
                if ev.trigger_at == "beat_start":
                    base_f = float(beat.start_frame)
                elif ev.trigger_at == "beat_end":
                    base_f = float(max(beat.start_frame, beat.end_frame - 2))
                elif ev.trigger_at == "prop_enter" and beat.props:
                    base_f = float(beat.start_frame + beat.props[0].enter_delay_frames)
                else:
                    base_f = float(beat.impact_word_frame if beat.impact_word_frame > beat.start_frame else beat.start_frame)
                lag = ev.peak_lag_frames if ev.peak_lag_frames > 0 else sfx_lags.get(ev.cue_id, 0.0)
                target_f = max(0.0, base_f + ev.offset_frames - lag - aac_offset)
                delay_ms = int(round((target_f / fps) * 1000.0))
                sfx_triggers.append((sfx_path, delay_ms, float(ev.volume)))

        return {
            "fps": fps,
            "duration_sec": duration_sec,
            "narration_wav": plan.narration_wav,
            "bgm_rel": bgm_rel,
            "bgm_offset_sec": bgm_offset_sec,
            "bgm_vol_db": bgm_vol_db,
            "duck_ratio": duck_ratio,
            "fade_in": fade_in,
            "fade_out": fade_out,
            "sfx_triggers": sfx_triggers,
        }

    # Legacy v1 LockedVideoPlan support
    bgm_rel = plan.bgm_path
    if not bgm_rel or not (ROOT / bgm_rel).exists():
        bgm_rel = matcher.resolve_bgm(plan.bgm_mood)
    sfx_triggers_v1: list[tuple[Path, int, float]] = []
    for beat in plan.beats:
        if beat.sfx_cue == "none":
            continue
        sfx_rel = matcher.resolve_sfx(beat.sfx_cue)
        if not sfx_rel:
            continue
        sfx_path = ROOT / sfx_rel
        if not sfx_path.exists():
            continue
        if beat.sfx_cue in ("slash", "impact_bass", "shatter") and beat.impact_word_frame > beat.start_frame:
            trigger_sec = max(0.0, (beat.impact_word_frame - 1) / fps)
        else:
            trigger_sec = max(0.0, beat.start_frame / fps)
        sfx_triggers_v1.append((sfx_path, int(round(trigger_sec * 1000)), 0.72))

    return {
        "fps": fps,
        "duration_sec": duration_sec,
        "narration_wav": plan.narration_wav,
        "bgm_rel": bgm_rel,
        "bgm_offset_sec": 0.0,
        "bgm_vol_db": -14.0,
        "duck_ratio": 8.0,
        "fade_in": 0.4,
        "fade_out": 1.0,
        "sfx_triggers": sfx_triggers_v1,
    }


def _build_filter_graph(
    params: dict[str, Any],
    *,
    include_bgm: bool,
    bgm_exists: bool,
    loudnorm_filter: str,
) -> tuple[list[str], list[str]]:
    extra_inputs: list[str] = []
    filter_parts: list[str] = []
    mix_labels: list[str] = []

    # Gentle compression on speech so TTS peaks stay controlled over music
    filter_parts.append(
        "[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        "acompressor=threshold=-18dB:ratio=2.5:attack=5:release=60,"
        "asplit=2[narr_sc][narr_mix]"
    )
    mix_labels.append("[narr_mix]")
    input_idx = 2

    if include_bgm and bgm_exists:
        bgm_path = ROOT / params["bgm_rel"]
        extra_inputs.extend(["-stream_loop", "-1"])
        if params["bgm_offset_sec"] > 0.0:
            extra_inputs.extend(["-ss", f"{params['bgm_offset_sec']:.3f}"])
        extra_inputs.extend(["-i", str(bgm_path)])
        bgm_idx = input_idx
        input_idx += 1

        dur = max(2.0, float(params["duration_sec"]))
        fi = min(dur * 0.25, float(params["fade_in"]))
        fo = min(dur * 0.35, float(params["fade_out"]))
        fo_start = max(0.0, dur - fo)
        vol_db = params["bgm_vol_db"]
        vol_str = f"{int(vol_db)}dB" if float(vol_db).is_integer() else f"{vol_db:.1f}dB"

        filter_parts.append(
            f"[{bgm_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"volume={vol_str},"
            f"afade=t=in:st=0:d={fi:.2f},"
            f"afade=t=out:st={fo_start:.2f}:d={fo:.2f}[bgm_q]"
        )
        filter_parts.append(
            f"[bgm_q][narr_sc]sidechaincompress=threshold=0.02:ratio={params['duck_ratio']:.1f}:attack=20:release=300[bgm_duck]"
        )
        mix_labels.append("[bgm_duck]")
    else:
        filter_parts.append("[narr_sc]anullsink")

    for sfx_path, delay_ms, vol in params["sfx_triggers"]:
        extra_inputs.extend(["-i", str(sfx_path)])
        sfx_idx = input_idx
        input_idx += 1
        sfx_label = f"[sfx{sfx_idx}]"
        filter_parts.append(
            f"[{sfx_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms},volume={vol:.2f}{sfx_label}"
        )
        mix_labels.append(sfx_label)

    inputs_str = "".join(mix_labels)
    filter_parts.append(
        f"{inputs_str}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"{loudnorm_filter},alimiter=limit=0.95[aout]"
    )
    return extra_inputs, filter_parts


def build_ffmpeg_mux_command(
    video_or_seq: Path,
    plan: LockedVideoPlan | VideoSpecV2 | VideoSpecV3,
    output_mp4: Path,
    matcher: AssetMatcher | None = None,
    *,
    include_bgm: bool = True,
    loudnorm_filter: str = "loudnorm=I=-14:TP=-1.5:LRA=11",
    use_nvenc: bool = False,
    ffmetadata_path: Path | None = None,
) -> list[str]:
    """Builds deterministic FFmpeg mux command with 48 kHz AAC lock, optional NVENC & chapters."""
    matcher = matcher or AssetMatcher()
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    params = _extract_audio_params(plan, matcher)
    fps = float(params["fps"])

    narration_path = Path(params["narration_wav"])
    if not narration_path.is_absolute():
        narration_path = ROOT / narration_path

    bgm_path = ROOT / params["bgm_rel"]
    bgm_exists = bool(params["bgm_rel"] and bgm_path.exists())

    is_seq = video_or_seq.is_dir()
    if is_seq:
        pattern = _detect_sequence_pattern(video_or_seq)
        cmd: list[str] = [ffmpeg_bin, "-y", "-framerate", str(int(fps)), "-i", pattern, "-i", str(narration_path)]
    else:
        cmd = [ffmpeg_bin, "-y", "-i", str(video_or_seq), "-i", str(narration_path)]

    extra_inputs, filter_parts = _build_filter_graph(
        params,
        include_bgm=include_bgm,
        bgm_exists=bgm_exists,
        loudnorm_filter=loudnorm_filter,
    )
    cmd.extend(extra_inputs)

    meta_idx = None
    if ffmetadata_path and ffmetadata_path.exists():
        meta_idx = 2 + (1 if (include_bgm and bgm_exists) else 0) + len(params["sfx_triggers"])
        cmd.extend(["-i", str(ffmetadata_path)])

    if is_seq:
        if use_nvenc and _has_nvenc():
            video_encode_args = ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        else:
            video_encode_args = ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    else:
        video_encode_args = ["-c:v", "copy"]

    map_meta = ["-map_metadata", str(meta_idx)] if meta_idx is not None else []
    cmd.extend([
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        "0:v:0",
        "-map",
        "[aout]",
        *map_meta,
        *video_encode_args,
        "-c:a",
        "aac",
        "-ar",
        "48000",
        "-b:a",
        "192k",
        "-shortest",
        str(output_mp4),
    ])
    return cmd


def _measure_two_pass_loudnorm(
    video_or_seq: Path,
    plan: LockedVideoPlan | VideoSpecV2 | VideoSpecV3,
    matcher: AssetMatcher,
    *,
    include_bgm: bool,
) -> str:
    """Pass 1 of two-pass loudnorm (lemo-opuscar TECHNIQUE.md §6) returning linear loudnorm filter string."""
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    params = _extract_audio_params(plan, matcher)
    narration_path = Path(params["narration_wav"])
    if not narration_path.is_absolute():
        narration_path = ROOT / narration_path
    bgm_path = ROOT / params["bgm_rel"]
    bgm_exists = bool(params["bgm_rel"] and bgm_path.exists())

    if video_or_seq.is_dir():
        pattern = _detect_sequence_pattern(video_or_seq)
        cmd = [ffmpeg_bin, "-y", "-framerate", str(int(params["fps"])), "-i", pattern, "-i", str(narration_path)]
    else:
        cmd = [ffmpeg_bin, "-y", "-i", str(video_or_seq), "-i", str(narration_path)]

    extra_inputs, filter_parts = _build_filter_graph(
        params,
        include_bgm=include_bgm,
        bgm_exists=bgm_exists,
        loudnorm_filter="loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
    )
    cmd.extend(extra_inputs)
    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "[aout]", "-ar", "48000", "-f", "null", "-"])
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode == 0:
        m = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", res.stderr)
        if m:
            try:
                stats = json.loads(m.group(0))
                return (
                    f"loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:"
                    f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
                    f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
                    f"offset={stats['target_offset']}"
                )
            except Exception:
                pass
    return "loudnorm=I=-14:TP=-1.5:LRA=11"


def mux_final_audio(
    video_or_seq: Path,
    plan: LockedVideoPlan | VideoSpecV2 | VideoSpecV3,
    output_mp4: Path,
    *,
    include_bgm: bool = True,
    two_pass: bool = True,
    use_nvenc: bool = False,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    matcher = AssetMatcher()
    ln_filter = (
        _measure_two_pass_loudnorm(video_or_seq, plan, matcher, include_bgm=include_bgm)
        if two_pass
        else "loudnorm=I=-14:TP=-1.5:LRA=11"
    )
    meta_path: Path | None = None
    if isinstance(plan, VideoSpecV3):
        meta_path = _write_ffmetadata_chapters(plan, output_mp4.with_suffix(".ffmetadata.txt"))

    cmd = build_ffmpeg_mux_command(
        video_or_seq,
        plan,
        output_mp4,
        matcher=matcher,
        include_bgm=include_bgm,
        loudnorm_filter=ln_filter,
        use_nvenc=use_nvenc,
        ffmetadata_path=meta_path,
    )
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 and use_nvenc:
        # Clean automatic fallback to CPU libx264 if NVENC driver fails in sandbox/headless mode
        cmd = build_ffmpeg_mux_command(
            video_or_seq,
            plan,
            output_mp4,
            matcher=matcher,
            include_bgm=include_bgm,
            loudnorm_filter=ln_filter,
            use_nvenc=False,
            ffmetadata_path=meta_path,
        )
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg audio mux failed ({res.returncode}):\n{res.stderr}")
    return output_mp4

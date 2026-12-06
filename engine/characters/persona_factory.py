"""Distinct host character + bound signature voice factory (1 unique host per video)."""

from __future__ import annotations

import colorsys
from pathlib import Path
from typing import Iterable
from engine.schema_v2 import CharacterPersona, VoiceSignature
from planner.guardrails import color_delta_e

PERSONA_ARCHETYPES: dict[str, CharacterPersona] = {
    "dr_milo": CharacterPersona(
        persona_id="dr_milo",
        display_name="Dr. Milo",
        rig_backend="articulated_25d",
        body_build="average",
        face_shape="oval",
        skin_hex="#E0AC84",
        hair_style="curly_fade",
        hair_hex="#231D1A",
        hair_highlight_hex="#4B3E37",
        eye_style="friendly_oval",
        eye_hex="#2B4C7E",
        facial_hair="stubble",
        accessory="round_glasses",
        outfit_style="sweater",
        outfit_top_hex="#3E6B5C",
        outfit_bottom_hex="#1E242B",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="am_michael:0.7,bm_daniel:0.3",
            speed=1.05,
            pause_scale=1.0,
            gender_presentation="masculine",
            energy_profile="warm_friendly",
        ),
    ),
    "sora_host": CharacterPersona(
        persona_id="sora_host",
        display_name="Sora",
        rig_backend="articulated_25d",
        body_build="slim",
        face_shape="heart",
        skin_hex="#FFE0C8",
        hair_style="wavy_bob",
        hair_hex="#3A243B",
        hair_highlight_hex="#D946EF",
        eye_style="expressive_round",
        eye_hex="#0F766E",
        facial_hair="none",
        accessory="none",
        outfit_style="jacket",
        outfit_top_hex="#2563EB",
        outfit_bottom_hex="#1E293B",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="af_bella:0.75,af_sky:0.25",
            speed=1.06,
            pause_scale=0.95,
            gender_presentation="feminine",
            energy_profile="energetic_host",
        ),
    ),
    "prof_clara": CharacterPersona(
        persona_id="prof_clara",
        display_name="Prof. Clara",
        rig_backend="articulated_25d",
        body_build="average",
        face_shape="angular",
        skin_hex="#F5D0B8",
        hair_style="high_ponytail",
        hair_hex="#5C2D1B",
        hair_highlight_hex="#A0522D",
        eye_style="sharp_almond",
        eye_hex="#1D4ED8",
        facial_hair="none",
        accessory="rect_glasses",
        outfit_style="blazer",
        outfit_top_hex="#334155",
        outfit_bottom_hex="#0F172A",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="bf_emma:0.8,bf_alice:0.2",
            speed=1.04,
            pause_scale=1.0,
            gender_presentation="feminine",
            energy_profile="crisp_explainer",
        ),
    ),
    "leo_maker": CharacterPersona(
        persona_id="leo_maker",
        display_name="Leo",
        rig_backend="articulated_25d",
        body_build="slim",
        face_shape="angular",
        skin_hex="#F7D6BD",
        hair_style="messy_quiff",
        hair_hex="#2B2E4A",
        hair_highlight_hex="#38BDF8",
        eye_style="wide_anime",
        eye_hex="#0369A1",
        facial_hair="none",
        accessory="headphones",
        outfit_style="hoodie",
        outfit_top_hex="#E11D48",
        outfit_bottom_hex="#1F2937",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="am_liam:0.65,am_puck:0.35",
            speed=1.07,
            pause_scale=0.92,
            gender_presentation="masculine",
            energy_profile="energetic_host",
        ),
    ),
    "nadia_lab": CharacterPersona(
        persona_id="nadia_lab",
        display_name="Nadia",
        rig_backend="articulated_25d",
        body_build="average",
        face_shape="oval",
        skin_hex="#8D5534",
        hair_style="afro_puff",
        hair_hex="#1A1517",
        hair_highlight_hex="#F59E0B",
        eye_style="expressive_round",
        eye_hex="#1E293B",
        facial_hair="none",
        accessory="earrings",
        outfit_style="lab_coat",
        outfit_top_hex="#F8FAFC",
        outfit_bottom_hex="#1E293B",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="af_nova:0.7,af_sarah:0.3",
            speed=1.05,
            pause_scale=1.0,
            gender_presentation="feminine",
            energy_profile="warm_friendly",
        ),
    ),
    "arthur_noir": CharacterPersona(
        persona_id="arthur_noir",
        display_name="Arthur",
        rig_backend="articulated_25d",
        body_build="broad",
        face_shape="square",
        skin_hex="#EBC3A4",
        hair_style="slick_back",
        hair_hex="#27272A",
        hair_highlight_hex="#71717A",
        eye_style="sharp_almond",
        eye_hex="#14532D",
        facial_hair="goatee",
        accessory="bowtie",
        outfit_style="trenchcoat",
        outfit_top_hex="#57534E",
        outfit_bottom_hex="#1C1917",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="bm_george:0.7,bm_lewis:0.3",
            speed=1.02,
            pause_scale=1.05,
            gender_presentation="masculine",
            energy_profile="witty_skeptic",
        ),
    ),
    "maya_cafe": CharacterPersona(
        persona_id="maya_cafe",
        display_name="Maya",
        rig_backend="articulated_25d",
        body_build="compact",
        face_shape="round",
        skin_hex="#C6885E",
        hair_style="twin_buns",
        hair_hex="#291A16",
        hair_highlight_hex="#EA580C",
        eye_style="friendly_oval",
        eye_hex="#1E3A8A",
        facial_hair="none",
        accessory="round_glasses",
        outfit_style="apron",
        outfit_top_hex="#92400E",
        outfit_bottom_hex="#292524",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="af_aoede:0.6,af_jessica:0.4",
            speed=1.05,
            pause_scale=0.98,
            gender_presentation="feminine",
            energy_profile="warm_friendly",
        ),
    ),
    "devon_tech": CharacterPersona(
        persona_id="devon_tech",
        display_name="Devon",
        rig_backend="articulated_25d",
        body_build="average",
        face_shape="square",
        skin_hex="#A56943",
        hair_style="short_crop",
        hair_hex="#171717",
        hair_highlight_hex="#22D3EE",
        eye_style="comic_minimal",
        eye_hex="#0F172A",
        facial_hair="short_beard",
        accessory="rect_glasses",
        outfit_style="turtleneck",
        outfit_top_hex="#1E293B",
        outfit_bottom_hex="#0F172A",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="am_echo:0.65,am_eric:0.35",
            speed=1.05,
            pause_scale=1.0,
            gender_presentation="masculine",
            energy_profile="crisp_explainer",
        ),
    ),
    "hana_story": CharacterPersona(
        persona_id="hana_story",
        display_name="Hana",
        rig_backend="articulated_25d",
        body_build="slim",
        face_shape="oval",
        skin_hex="#FCE0CB",
        hair_style="long_sweep",
        hair_hex="#1E293B",
        hair_highlight_hex="#FB7185",
        eye_style="wide_anime",
        eye_hex="#4338CA",
        facial_hair="none",
        accessory="earrings",
        outfit_style="trenchcoat",
        outfit_top_hex="#475569",
        outfit_bottom_hex="#1E293B",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="bf_isabella:0.6,bf_lily:0.4",
            speed=1.03,
            pause_scale=1.06,
            gender_presentation="feminine",
            energy_profile="calm_storyteller",
        ),
    ),
    "sam_coach": CharacterPersona(
        persona_id="sam_coach",
        display_name="Sam",
        rig_backend="articulated_25d",
        body_build="broad",
        face_shape="round",
        skin_hex="#F0C3A0",
        hair_style="bald_clean",
        hair_hex="#3F3F46",
        hair_highlight_hex="#F59E0B",
        eye_style="friendly_oval",
        eye_hex="#15803D",
        facial_hair="short_beard",
        accessory="cap",
        outfit_style="tshirt",
        outfit_top_hex="#0D9488",
        outfit_bottom_hex="#1E293B",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="am_adam:0.6,bm_fable:0.4",
            speed=1.06,
            pause_scale=0.95,
            gender_presentation="masculine",
            energy_profile="energetic_host",
        ),
    ),
    "kai_cosmos": CharacterPersona(
        persona_id="kai_cosmos",
        display_name="Kai",
        rig_backend="articulated_25d",
        body_build="slim",
        face_shape="heart",
        skin_hex="#E5B999",
        hair_style="messy_quiff",
        hair_hex="#312E81",
        hair_highlight_hex="#38BDF8",
        eye_style="expressive_round",
        eye_hex="#0284C7",
        facial_hair="none",
        accessory="beanie",
        outfit_style="jacket",
        outfit_top_hex="#4F46E5",
        outfit_bottom_hex="#111827",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="am_puck:0.5,bm_daniel:0.5",
            speed=1.04,
            pause_scale=1.02,
            gender_presentation="masculine",
            energy_profile="warm_friendly",
        ),
    ),
    "vera_historian": CharacterPersona(
        persona_id="vera_historian",
        display_name="Vera",
        rig_backend="articulated_25d",
        body_build="average",
        face_shape="oval",
        skin_hex="#D99B72",
        hair_style="wavy_bob",
        hair_hex="#3B1D1A",
        hair_highlight_hex="#B45309",
        eye_style="sharp_almond",
        eye_hex="#047857",
        facial_hair="none",
        accessory="round_glasses",
        outfit_style="sweater",
        outfit_top_hex="#B45309",
        outfit_bottom_hex="#1C1917",
        voice=VoiceSignature(
            engine="kokoro",
            voice_spec="af_kore:0.65,bf_alice:0.35",
            speed=1.03,
            pause_scale=1.05,
            gender_presentation="feminine",
            energy_profile="calm_storyteller",
        ),
    ),
}


def get_persona(persona_id: str) -> CharacterPersona:
    key = persona_id.strip().lower()
    if key not in PERSONA_ARCHETYPES:
        raise ValueError(f"Unknown persona_id '{persona_id}'. Available: {sorted(PERSONA_ARCHETYPES)}")
    return PERSONA_ARCHETYPES[key].model_copy(deep=True)


def _contrast_adjust(hex_color: str, against_hex: str, min_delta: float = 24.0) -> str:
    if color_delta_e(hex_color, against_hex) >= min_delta:
        return hex_color
    bg_lum = _hex_luminance(against_hex)
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    hue, sat, val = colorsys.rgb_to_hsv(r, g, b)
    new_val = 0.18 if bg_lum > 0.45 else 0.84
    new_sat = max(0.25, sat)
    rr, gg, bb = colorsys.hsv_to_rgb(hue, new_sat, new_val)
    return f"#{int(rr * 255):02X}{int(gg * 255):02X}{int(bb * 255):02X}"


def _hex_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ensure_persona_background_contrast(
    persona: CharacterPersona,
    bg_colors: Iterable[str],
) -> CharacterPersona:
    """Adjusts hair/outfit colors gently when a dark background would swallow dark hair or jacket."""
    bgs = [c for c in bg_colors if c.startswith("#") and len(c) == 7]
    if not bgs:
        return persona

    eye_hex = persona.eye_hex
    if color_delta_e(persona.skin_hex, eye_hex) < 26.0:
        eye_hex = "#1D4ED8"

    hair_hex = persona.hair_hex
    outfit_top = persona.outfit_top_hex
    for bg in bgs:
        if color_delta_e(hair_hex, bg) < 20.0:
            hair_hex = _contrast_adjust(hair_hex, bg, min_delta=24.0)
        if color_delta_e(outfit_top, bg) < 20.0:
            outfit_top = _contrast_adjust(outfit_top, bg, min_delta=24.0)

    return persona.model_copy(
        update={
            "eye_hex": eye_hex,
            "hair_hex": hair_hex,
            "outfit_top_hex": outfit_top,
        }
    )


def cast_persona_for_video(
    topic: str,
    *,
    tone: str = "",
    avoid_persona_ids: list[str] | None = None,
    allowed_persona_ids: list[str] | None = None,
    voice_override: str | None = None,
    tts_engine: str = "kokoro",
    ref_audio: str | Path | None = None,
    ref_text: str | None = None,
) -> CharacterPersona:
    """Casts one distinct host + matched signature voice suited to topic while avoiding recent repeats."""
    avoid = set(avoid_persona_ids or [])
    pool_keys = [k for k in (allowed_persona_ids or list(PERSONA_ARCHETYPES.keys())) if k in PERSONA_ARCHETYPES]
    if not pool_keys:
        pool_keys = list(PERSONA_ARCHETYPES.keys())

    low = f"{topic} {tone}".lower()
    if any(k in low for k in ("coffee", "cafe", "breakfast", "morning", "sleep", "drink", "food", "habit")):
        ranked = ["dr_milo", "maya_cafe", "sora_host", "sam_coach", "prof_clara", "leo_maker"]
    elif any(k in low for k in ("brain", "biology", "medical", "neuron", "science", "body", "eye", "dna", "cell")):
        ranked = ["nadia_lab", "dr_milo", "prof_clara", "devon_tech", "sora_host", "kai_cosmos"]
    elif any(k in low for k in ("history", "mystery", "paradox", "legend", "marathon", "crime", "1904", "secret")):
        ranked = ["arthur_noir", "vera_historian", "hana_story", "prof_clara", "dr_milo"]
    elif any(k in low for k in ("bridge", "physics", "gravity", "space", "cosmos", "tech", "code", "traffic")):
        ranked = ["devon_tech", "kai_cosmos", "prof_clara", "nadia_lab", "leo_maker"]
    else:
        ranked = list(pool_keys)

    candidates = [k for k in ranked if k in pool_keys and k not in avoid]
    if not candidates:
        candidates = [k for k in pool_keys if k not in avoid]
    if not candidates:
        candidates = ranked or pool_keys

    chosen = get_persona(candidates[0])

    # Apply explicit user voice override cleanly while preserving gender coherence
    if tts_engine == "qwen3" and ref_audio:
        chosen = chosen.model_copy(
            update={
                "voice": chosen.voice.model_copy(
                    update={
                        "engine": "qwen3",
                        "voice_spec": str(ref_audio),
                        "ref_text": ref_text,
                    }
                )
            }
        )
    elif voice_override:
        ov_low = voice_override.lower()
        is_fem = any(tok.strip().startswith(("af_", "bf_", "ef_", "ff_", "hf_", "if_", "jf_", "pf_", "zf_")) for tok in ov_low.replace("+", ",").split(","))
        is_masc = any(tok.strip().startswith(("am_", "bm_", "em_", "hm_", "im_", "jm_", "pm_", "zm_")) for tok in ov_low.replace("+", ",").split(","))
        # If user explicitly passed a voice of a specific gender, pick a matching persona archetype!
        if is_masc and chosen.voice.gender_presentation != "masculine":
            masc_cands = [k for k in candidates if PERSONA_ARCHETYPES[k].voice.gender_presentation == "masculine"]
            if masc_cands:
                chosen = get_persona(masc_cands[0])
            else:
                chosen = get_persona("dr_milo")
        elif is_fem and chosen.voice.gender_presentation != "feminine":
            fem_cands = [k for k in candidates if PERSONA_ARCHETYPES[k].voice.gender_presentation == "feminine"]
            if fem_cands:
                chosen = get_persona(fem_cands[0])
            else:
                chosen = get_persona("sora_host")

        chosen = chosen.model_copy(
            update={
                "voice": chosen.voice.model_copy(
                    update={
                        "engine": "kokoro",
                        "voice_spec": voice_override,
                    }
                )
            }
        )

    return chosen

"""Canonical VideoSpec v2 Scene Graph IR — topic- and visual-style-agnostic adapter contract."""

from __future__ import annotations

import re
from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator

MALE_VOICE_PREFIXES = ("am_", "bm_", "em_", "hm_", "im_", "jm_", "pm_", "zm_")
FEMALE_VOICE_PREFIXES = ("af_", "bf_", "ef_", "ff_", "hf_", "if_", "jf_", "pf_", "zf_")

HairStyleV2 = Literal[
    "short_crop",
    "curly_fade",
    "messy_quiff",
    "slick_back",
    "long_sweep",
    "wavy_bob",
    "high_ponytail",
    "twin_buns",
    "afro_puff",
    "bald_clean",
]

OutfitStyleV2 = Literal[
    "hoodie",
    "blazer",
    "tshirt",
    "trenchcoat",
    "lab_coat",
    "sweater",
    "apron",
    "jacket",
    "turtleneck",
]

EyeStyleV2 = Literal[
    "expressive_round",
    "sharp_almond",
    "friendly_oval",
    "comic_minimal",
    "wide_anime",
]

FacialHairV2 = Literal["none", "stubble", "short_beard", "mustache", "goatee"]
AccessoryV2 = Literal[
    "none",
    "round_glasses",
    "rect_glasses",
    "headphones",
    "beanie",
    "cap",
    "earrings",
    "bowtie",
    "stethoscope",
]

GestureV2 = Literal[
    "relaxed_idle",
    "wave_hi",
    "point_prop",
    "shrug_confused",
    "palm_present",
    "think_chin",
    "hands_up_shock",
    "arms_crossed",
    "count_fingers",
    "thumbs_up",
    "slump_tired",
    "sip_cup",
]

EmotionV2 = Literal[
    "warm",
    "curious",
    "surprised",
    "skeptical",
    "tired",
    "frustrated",
    "confident",
    "excited",
    "empathetic",
]

CameraMoveV2 = Literal[
    "static_clean",
    "push_in_slow",
    "pull_out_reveal",
    "pedestal_up",
    "pedestal_down",
    "tilt_up",
    "tilt_down",
    "truck_left",
    "truck_right",
    "orbit_subtle",
    "whip_left",
    "whip_right",
    "dutch_accent",
    "rack_focus_prop",
]

BackgroundPresetV2 = Literal[
    "bedroom_morning_sun",
    "cafe_counter",
    "neural_synapse_lab",
    "office_2pm_slump",
    "morning_terrace",
    "city_skyline",
    "chalkboard_studio",
    "blueprint_grid",
    "nature_horizon",
    "cosmos_nebula",
    "abstract_kinetic_mesh",
    "kamishibai_diorama",
    "retro_grid_80s",
    "cozy_library",
    "kitchen_counter",
    "minimal_gradient",
]


class ThemeTokens(BaseModel):
    theme_id: str = Field(..., min_length=2, max_length=60)
    bg_primary: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    bg_secondary: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    surface_hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    ink_hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_primary: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_secondary: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    caption_style: Literal["pill_card", "bold_kinetic", "editorial_bar", "chalk_hand", "minimal_glow"]
    font_display: str = Field(..., min_length=2, max_length=120)
    font_body: str = Field(..., min_length=2, max_length=120)
    paper_grain: float = Field(0.0, ge=0.0, le=1.0)
    outline_px: float = Field(4.0, ge=0.0, le=10.0)
    allow_manga_sfx_text: bool = False  # Opt-in only; never leaked onto non-manga videos.


class VoiceSignature(BaseModel):
    engine: Literal["kokoro", "qwen3"] = "kokoro"
    voice_spec: str = Field(..., min_length=2, max_length=240)
    speed: float = Field(1.05, ge=0.85, le=1.25)
    pause_scale: float = Field(1.0, ge=0.6, le=1.6)
    gender_presentation: Literal["masculine", "feminine", "androgynous"]
    energy_profile: Literal[
        "warm_friendly",
        "crisp_explainer",
        "energetic_host",
        "calm_storyteller",
        "witty_skeptic",
    ]
    ref_text: str | None = None


class CharacterPersona(BaseModel):
    persona_id: str = Field(..., min_length=2, max_length=60)
    display_name: str = Field(..., min_length=2, max_length=60)
    rig_backend: Literal["articulated_25d", "open_peeps_rig", "vrm_3d"] = "articulated_25d"
    body_build: Literal["slim", "average", "broad", "compact"]
    face_shape: Literal["oval", "round", "angular", "heart", "square"]
    skin_hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    hair_style: HairStyleV2
    hair_hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    hair_highlight_hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    eye_style: EyeStyleV2
    eye_hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    facial_hair: FacialHairV2 = "none"
    accessory: AccessoryV2 = "none"
    outfit_style: OutfitStyleV2
    outfit_top_hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    outfit_bottom_hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$")
    voice: VoiceSignature

    @model_validator(mode="after")
    def validate_voice_persona_coherence(self) -> "CharacterPersona":
        if self.voice.engine == "kokoro" and not self.voice.voice_spec.lower().endswith(".npy"):
            tokens = [
                t.split(":")[0].split("*")[0].strip().lower()
                for t in re.split(r"[,+]", self.voice.voice_spec)
                if t.strip()
            ]
            if self.voice.gender_presentation == "masculine" and any(
                t.startswith(FEMALE_VOICE_PREFIXES) for t in tokens
            ):
                raise ValueError(
                    f"Masculine persona '{self.persona_id}' cannot use female Kokoro voice '{self.voice.voice_spec}'."
                )
            if self.voice.gender_presentation == "feminine":
                if any(t.startswith(MALE_VOICE_PREFIXES) for t in tokens):
                    raise ValueError(
                        f"Feminine persona '{self.persona_id}' cannot use male Kokoro voice '{self.voice.voice_spec}'."
                    )
                if self.facial_hair != "none":
                    raise ValueError(
                        f"Feminine persona '{self.persona_id}' should not pair with facial_hair='{self.facial_hair}'."
                    )
        return self


class BackgroundSpec(BaseModel):
    bg_type: Literal["procedural_env", "layered_svg_diorama", "depth_plate_25d", "abstract_motion"] = "procedural_env"
    preset_id: str = Field(..., min_length=2, max_length=60)
    time_of_day: Literal["dawn", "morning", "noon", "afternoon", "sunset", "night", "studio"] = "studio"
    palette_override: list[str] = Field(default_factory=list, max_length=4)
    ambient_motion: Literal[
        "none",
        "sunbeams_drift",
        "floating_particles",
        "steam_rise",
        "rain_streaks",
        "neural_pulses",
        "cloud_pan",
        "grid_scroll",
    ] = "floating_particles"
    diorama_layers: list[str] = Field(default_factory=list, max_length=4)
    plate_image_path: str = ""
    depth_map_path: str = ""


class StagedProp(BaseModel):
    prop_id: str = Field(..., min_length=1, max_length=40)
    query: str = Field(..., min_length=1, max_length=60)
    resolved_path: str = ""
    kind: Literal["svg", "glb", "emoji_badge", "none"] = "none"
    slot: Literal[
        "top_left",
        "top_right",
        "mid_right",
        "mid_left",
        "held_right_hand",
        "orbit_halo",
        "background_float",
    ] = "top_right"
    enter_anim: Literal["pop_spring", "slide_in", "drop_bounce", "fade_scale", "orbit_in"] = "pop_spring"
    enter_delay_frames: int = Field(0, ge=0, le=96)
    scale: float = Field(1.0, ge=0.3, le=2.0)
    reusable_anchor: bool = False


class MotionGraphicPrimitive(BaseModel):
    kind: Literal[
        "none",
        "progress_meter",
        "stat_counter",
        "split_compare",
        "timeline_bar",
        "callout_card",
        "bullet_checklist",
        "flow_arrow",
        "alert_banner",
    ] = "none"
    title: str = ""
    subtitle: str = ""
    value: float = 0.0
    max_value: float = 100.0
    unit: str = "%"
    items: list[str] = Field(default_factory=list, max_length=4)
    left_label: str = ""
    right_label: str = ""
    position: Literal["top_card", "upper_split", "side_callout", "center_stage"] = "top_card"


class CharacterAction(BaseModel):
    stance: Literal["centered", "left_third", "right_third", "close_bust", "lean_in", "offscreen_narrator"] = "left_third"
    gesture_start: GestureV2 = "relaxed_idle"
    gesture_end: GestureV2 = "palm_present"
    emotion_start: EmotionV2 = "warm"
    emotion_end: EmotionV2 = "curious"
    gaze_target: Literal["viewer", "prop_right", "prop_left", "up_think", "down_glance"] = "viewer"
    motion_intensity: float = Field(0.75, ge=0.0, le=1.0)


class CameraSpec(BaseModel):
    move: CameraMoveV2 = "push_in_slow"
    start_zoom: float = Field(1.0, ge=0.7, le=1.6)
    end_zoom: float = Field(1.08, ge=0.7, le=1.6)
    hold_end_frames: int = Field(8, ge=0, le=48)
    handheld_shake: float = Field(0.0, ge=0.0, le=0.03)


class SfxEvent(BaseModel):
    cue_id: str = Field(..., min_length=1, max_length=48)
    resolved_path: str = ""
    trigger_at: Literal["beat_start", "impact_word", "prop_enter", "beat_end"] = "impact_word"
    offset_frames: int = Field(0, ge=-24, le=48)
    volume: float = Field(0.65, ge=0.0, le=1.2)
    peak_lag_frames: float = Field(0.0, ge=0.0, le=48.0)


class SceneBeatV2(BaseModel):
    beat_id: int = Field(..., ge=1, le=40)
    role: str = Field(..., min_length=2, max_length=120)
    narration: str = Field(..., min_length=4, max_length=320)
    impact_word: str = Field(..., min_length=1, max_length=40)
    target_pace: Literal["snappy", "normal", "breathe_hold"] = "normal"
    background: BackgroundSpec
    character_action: CharacterAction = Field(default_factory=CharacterAction)
    camera: CameraSpec = Field(default_factory=CameraSpec)
    props: list[StagedProp] = Field(default_factory=list, max_length=4)
    physics_preset: Literal["none", "prop_rain", "prop_stack", "card_shatter"] = "none"
    physics_prop_id: str = ""
    motion_graphic: MotionGraphicPrimitive = Field(default_factory=MotionGraphicPrimitive)
    sfx_events: list[SfxEvent] = Field(default_factory=list, max_length=4)
    transition_in: Literal["cut", "whip_blur", "slide_wipe", "iris_pop", "paper_fold", "cross_dissolve"] = "cut"
    jp_sfx: str = ""  # Populated ONLY if theme.allow_manga_sfx_text is True
    # Locked timing & alignment fields populated by compiler / audio_lock:
    start_sec: float = 0.0
    end_sec: float = 0.0
    start_frame: int = 0
    end_frame: int = 0
    impact_word_frame: int = 0
    words: list[dict[str, Any]] = Field(default_factory=list)
    visemes: list[dict[str, Any]] = Field(default_factory=list)


class AudioProgramV2(BaseModel):
    bgm_track_id: str
    bgm_path: str
    bgm_bpm: float = Field(..., ge=40.0, le=220.0)
    bgm_section_id: str = "groove_a"
    bgm_start_offset_sec: float = Field(0.0, ge=0.0)
    bgm_volume_db: float = Field(-16.0, ge=-32.0, le=-6.0)
    duck_ratio: float = Field(7.0, ge=1.0, le=20.0)
    fade_in_sec: float = Field(0.6, ge=0.0, le=4.0)
    fade_out_sec: float = Field(1.4, ge=0.0, le=6.0)
    output_aac_offset_frames: float = Field(1.28, ge=0.0, le=10.0)


class VideoSpecV2(BaseModel):
    version: Literal["2.0"] = "2.0"
    job_id: str = ""
    topic: str
    title: str
    aspect: Literal["9:16", "16:9", "1:1"] = "9:16"
    width: int = 1080
    height: int = 1920
    fps: int = 24
    channel_profile_id: str = "general_open"
    theme: ThemeTokens
    character: CharacterPersona
    audio: AudioProgramV2
    beats: list[SceneBeatV2] = Field(..., min_length=1, max_length=40)
    narration_wav: str = ""
    total_frames: int = 0
    duration_sec: float = 0.0
    credits: list[str] = Field(default_factory=list)
    facts_notes: list[str] = Field(default_factory=list)

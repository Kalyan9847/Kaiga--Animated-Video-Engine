from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

StyleMood = Literal["kamishibai_paper"]
BgmMood = Literal["action", "moody", "explainer"]
ShotCardType = Literal[
    "CharacterHookCard",
    "SlashRevealCard",
    "ManhwaWhipCard",
    "PhysicsDropCard",
    "ExplainerDiagramCard",
    "SplitMangaPanelCard",
]
CameraMoveType = Literal[
    "dolly_push_in",
    "dolly_pull_out",
    "low_angle_orbit",
    "whip_pan_left",
    "whip_pan_right",
    "dutch_tilt",
    "top_down_drop",
    "static_tension",
]
PoseType = Literal[
    "idle",
    "pointing",
    "shocked",
    "arms_crossed",
    "sword_slash",
    "head_tilt",
]
EmotionType = Literal["neutral", "shocked", "angry", "smug", "sad", "excited"]
PropShaderMode = Literal["cel_ink", "realistic_pbr"]
PhysicsPresetType = Literal["none", "clone_stack", "gravity_pour", "panel_shatter"]
SfxCueType = Literal[
    "none",
    "slash",
    "whip",
    "impact_bass",
    "ui_pop",
    "whoosh",
    "riser",
    "paper_flip",
    "shatter",
]
JpSfxType = Literal["", "ドドン!", "ザシュ!", "バッ!", "ゴゴゴ", "ピッ!", "ガガーン!", "バン!"]


class CharacterBlueprint(BaseModel):
    skin_hex: str = Field("#FFE2C8", pattern=r"^#[0-9A-Fa-f]{6}$")
    hair_hex: str = Field("#2B314A", pattern=r"^#[0-9A-Fa-f]{6}$")
    hair_tip_hex: str = Field("#FF003C", pattern=r"^#[0-9A-Fa-f]{6}$")
    eye_hex: str = Field("#2563EB", pattern=r"^#[0-9A-Fa-f]{6}$")
    outfit_top_hex: str = Field("#F4F1E8", pattern=r"^#[0-9A-Fa-f]{6}$")
    outfit_bottom_hex: str = Field("#262938", pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_hex: str = Field("#FF003C", pattern=r"^#[0-9A-Fa-f]{6}$")
    hair_style: Literal["spiky", "bob", "long_sweep", "messy"] = "spiky"
    outfit_style: Literal["hoodie", "blazer", "tshirt", "trenchcoat"] = "hoodie"
    use_vrm_orbit: bool = False


class ScriptBeat(BaseModel):
    beat_id: int = Field(..., ge=1, le=40)
    narration: str = Field(..., min_length=6, max_length=160)
    impact_word: str = Field(..., min_length=1, max_length=32)
    emotion: EmotionType = "neutral"


class ScriptDraft(BaseModel):
    title: str = Field(..., min_length=2, max_length=40)
    bgm_mood: BgmMood = "action"
    character: CharacterBlueprint
    beats: list[ScriptBeat] = Field(..., min_length=3, max_length=24)


class ShotDirection(BaseModel):
    beat_id: int = Field(..., ge=1, le=40)
    shot_card: ShotCardType
    camera_move: CameraMoveType
    pose: PoseType
    prop_query: str = Field(..., min_length=1, max_length=40)
    prop_shader: PropShaderMode = "cel_ink"
    physics_preset: PhysicsPresetType = "none"
    sfx_cue: SfxCueType = "none"
    jp_sfx: JpSfxType = ""
    gauge_label: str = Field("", max_length=24)
    gauge_value: int = Field(100, ge=0, le=9999)


class DirectionDraft(BaseModel):
    shots: list[ShotDirection] = Field(..., min_length=3, max_length=24)


class WordTimestamp(BaseModel):
    text: str
    start_sec: float
    end_sec: float
    start_frame: int
    end_frame: int
    is_impact: bool = False


class VisemeSpan(BaseModel):
    viseme: Literal["closed", "aa", "ih", "ou", "ee", "oh"]
    start_frame: int
    end_frame: int


class LockedBeatPlan(BaseModel):
    beat_id: int
    narration: str
    impact_word: str
    emotion: EmotionType
    shot_card: ShotCardType
    camera_move: CameraMoveType
    pose: PoseType
    prop_query: str
    prop_path: str
    prop_kind: Literal["svg", "glb", "none"]
    prop_shader: PropShaderMode
    physics_preset: PhysicsPresetType
    sfx_cue: SfxCueType
    jp_sfx: str
    gauge_label: str = ""
    gauge_value: int = 100
    use_3d_vrm: bool = False
    start_sec: float
    end_sec: float
    start_frame: int
    end_frame: int
    impact_word_frame: int
    impact_flash: bool
    transition_whip: bool
    slash_arc: bool
    words: list[WordTimestamp]
    visemes: list[VisemeSpan]


class LockedVideoPlan(BaseModel):
    version: str = "1.0"
    topic: str
    title: str
    style: StyleMood = "kamishibai_paper"
    bgm_mood: BgmMood
    bgm_path: str
    accent_hex: str
    fps: int = 24
    width: int = 1080
    height: int = 1920
    total_frames: int
    duration_sec: float
    narration_wav: str
    character: CharacterBlueprint
    beats: list[LockedBeatPlan]

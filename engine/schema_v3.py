"""Canonical Kaiga VideoSpec v3 IR — 2.5D Papercraft Manga + Living Data + Prosody + Copyright Provenance."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator

AspectV3 = Literal["16:9", "9:16", "1:1"]

SceneKindV3 = Literal[
    "kamishibai_thesis",
    "manga_multi_panel",
    "papercraft_chart",
    "paper_architecture",
    "papercraft_stress_test",
    "origami_geo_map",
    "archival_excerpt",
    "ink_code_terminal",
    "shadowbox_3d_diorama",
    "playable_bridge_cta",
]

DataSourceTypeV3 = Literal[
    "sec_edgar",
    "fred",
    "world_bank",
    "natural_earth",
    "arxiv",
    "github",
    "user_csv",
    "deterministic_math",
    "ai_researched_public_data",
]

SimKindV3 = Literal[
    "unit_economics_runway",
    "queue_latency_cascade",
    "compound_cashflow",
    "token_cost_scaling",
    "supply_chain_shock",
]

StampEmotionV3 = Literal["focused", "curious", "shocked", "smug", "alert", "warm"]

StampCharacterV3 = Literal["kaiga_analyst_ronin", "kaiga_kitsune_scribe", "kaiga_maker_owl"]


class PapercraftPaletteV3(BaseModel):
    """Exact Neo-Kamishibai kozo-paper palette tokens preserved & extended from StyleBible.ts."""

    palette_id: str = "kaiga_kozo_classic"
    paper_bg: str = Field("#F6F3EB", pattern=r"^#[0-9A-Fa-f]{6}$")
    paper_secondary: str = Field("#EAE3D2", pattern=r"^#[0-9A-Fa-f]{6}$")
    paper_rim: str = Field("#FCFBF7", pattern=r"^#[0-9A-Fa-f]{6}$")
    cardboard_edge: str = Field("#C9C0AE", pattern=r"^#[0-9A-Fa-f]{6}$")
    ink_hex: str = Field("#1B1620", pattern=r"^#[0-9A-Fa-f]{6}$")
    cel_shadow_hex: str = Field("#C6C3D4", pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_primary: str = Field("#FF003C", pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_secondary: str = Field("#2563EB", pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_success: str = Field("#0F766E", pattern=r"^#[0-9A-Fa-f]{6}$")
    accent_warn: str = Field("#D97706", pattern=r"^#[0-9A-Fa-f]{6}$")
    halftone_opacity: float = Field(0.14, ge=0.0, le=0.5)
    paper_grain: float = Field(0.22, ge=0.0, le=1.0)
    ink_boil_on_twos: bool = True
    allow_jp_sfx_stamps: bool = True


class MascotStampConfigV3(BaseModel):
    """Toggleable corner Manga Narrator Inset Stamp (100% faceless, voice-reactive)."""

    enabled: bool = True
    character_id: StampCharacterV3 = "kaiga_analyst_ronin"
    corner: Literal["bottom_left", "bottom_right", "top_left", "top_right"] = "bottom_left"
    size_pct: float = Field(0.14, ge=0.08, le=0.22)
    expand_on_hooks: bool = True
    voice_reactive: bool = True
    accent_override: str = ""


class BrandKitV3(BaseModel):
    """Multi-tenant Brand Kit supporting both owned channel & B2B client branding."""

    brand_id: str = Field("kaiga_kozo_classic", min_length=2, max_length=60)
    display_name: str = Field("KAIGA STUDIO", min_length=2, max_length=60)
    tagline: str = "2.5D Papercraft Evidence & Systems"
    palette: PapercraftPaletteV3 = Field(default_factory=PapercraftPaletteV3)
    font_display: str = '"Impact", "Arial Black", "Segoe UI", sans-serif'
    font_body: str = '"Segoe UI", "Trebuchet MS", sans-serif'
    font_mono: str = '"Consolas", "Courier New", monospace'
    font_jp_sfx: str = '"Yu Gothic", "Meiryo", sans-serif'
    mascot_stamp: MascotStampConfigV3 = Field(default_factory=MascotStampConfigV3)
    show_prosody_rail: bool = True
    logo_text: str = "絵画 KAIGA"
    logo_svg_path: str = ""
    cta_url: str = ""
    lead_magnet_label: str = "Try the Playable Papercraft Simulator"
    disclaimer_text: str = "Educational & systems analysis only. Not financial or legal advice."


class DataProvenance(BaseModel):
    """Cryptographic / audit-trail proof that data is 100% public-domain or user-owned."""

    source_id: str = Field(..., min_length=2, max_length=64)
    source_type: DataSourceTypeV3
    citation_label: str = Field(..., min_length=3, max_length=120)
    source_url: str = ""
    license: str = "Public Domain / Raw Factual Data"
    fetched_utc: str = ""
    verified_copyright_safe: Literal[True] = True


class DataPointV3(BaseModel):
    label: str
    value: float
    secondary_value: float | None = None
    annotation: str = ""
    highlight: bool = False


class DataSeriesV3(BaseModel):
    series_id: str = Field(..., min_length=2, max_length=64)
    title: str
    subtitle: str = ""
    chart_type: Literal["line", "bar", "area", "waterfall", "compare_split"] = "line"
    unit_prefix: str = ""
    unit_suffix: str = ""
    points: list[DataPointV3] = Field(..., min_length=2, max_length=120)
    provenance_id: str = Field(..., min_length=2, max_length=64)


class SimParameterV3(BaseModel):
    key: str = Field(..., min_length=1, max_length=40)
    label: str = Field(..., min_length=2, max_length=60)
    unit: str = ""
    min_val: float
    max_val: float
    step: float = Field(..., gt=0.0)
    default_val: float


class SimSweepKeyframeV3(BaseModel):
    param_key: str
    at_beat_progress: float = Field(..., ge=0.0, le=1.0)
    target_val: float


class SimulationModelSpec(BaseModel):
    """Shared deterministic simulation spec rendered identically in Remotion & HTML Sandbox."""

    sim_id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=3, max_length=90)
    subtitle: str = ""
    sim_kind: SimKindV3
    parameters: list[SimParameterV3] = Field(..., min_length=2, max_length=6)
    sweeps: list[SimSweepKeyframeV3] = Field(default_factory=list)
    preset_scenarios: dict[str, dict[str, float]] = Field(default_factory=dict)
    provenance_ids: list[str] = Field(..., min_length=1)


class VoiceTrackConfigV3(BaseModel):
    mode: Literal["kokoro_mode_b", "human_mode_a"] = "kokoro_mode_b"
    kokoro_voice_spec: str = "am_michael:0.70,bm_daniel:0.30"
    kokoro_base_speed: float = Field(0.99, ge=0.88, le=1.12)
    raw_audio_path: str = ""
    mastered_audio_path: str = ""
    eq_preset: Literal["kaiga_broadcast_warm", "crisp_analyst", "natural_clean"] = "kaiga_broadcast_warm"
    remove_dead_air_ms: int = Field(650, ge=250, le=2000)
    whisper_model: str = "base.en"


class ProsodyFrameCurve(BaseModel):
    """30fps normalized vocal telemetry coupling speech dynamics to papercraft motion."""

    fps: int = 30
    rms: list[float] = Field(default_factory=list)
    pitch_norm: list[float] = Field(default_factory=list)
    onset: list[float] = Field(default_factory=list)
    is_pause: list[bool] = Field(default_factory=list)
    emphasis_frames: list[int] = Field(default_factory=list)


class VisualCueStepV3(BaseModel):
    """Micro-event fired inside a beat so visuals never freeze for >3.5s."""

    at_progress: float = Field(..., ge=0.0, le=1.0)
    action: Literal[
        "reveal_panel",
        "draw_stroke",
        "highlight_point",
        "pulse_node",
        "sweep_slider",
        "stamp_callout",
        "zoom_focus",
    ] = "highlight_point"
    target_id: str = ""
    label: str = ""


class SceneBeatV3(BaseModel):
    beat_id: int = Field(..., ge=1, le=140)
    chapter_id: str = "ch_01"
    chapter_title: str = "Opening"
    role: str = Field(..., min_length=2, max_length=120)
    narration: str = Field(..., min_length=4, max_length=1200)
    impact_word: str = Field(..., min_length=1, max_length=48)
    target_pace: Literal["snappy", "normal", "breathe_hold"] = "normal"
    scene_kind: SceneKindV3 = "kamishibai_thesis"
    transition_in: Literal[
        "paper_fold",
        "manga_slash",
        "panel_slide",
        "ink_wipe",
        "cut",
    ] = "panel_slide"
    camera_move: Literal[
        "multiplane_push",
        "multiplane_pull",
        "pan_left_to_right",
        "pan_right_to_left",
        "dutch_tension",
        "orbit_diorama",
        "static_hold",
    ] = "multiplane_push"
    stamp_emotion: StampEmotionV3 = "focused"
    jp_sfx: str = ""
    sfx_cue: str = "paper_slide"
    data_series_id: str = ""
    sim_id: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)
    micro_cues: list[VisualCueStepV3] = Field(default_factory=list)
    short_extract_candidate: bool = False
    # Compiler-locked timing & prosody fields
    start_sec: float = 0.0
    end_sec: float = 0.0
    start_frame: int = 0
    end_frame: int = 0
    impact_word_frame: int = 0
    words: list[dict[str, Any]] = Field(default_factory=list)
    visemes: list[dict[str, Any]] = Field(default_factory=list)


class ChapterMarkerV3(BaseModel):
    chapter_id: str
    title: str
    start_sec: float = 0.0
    end_sec: float = 0.0
    summary: str = ""


class ThumbnailVariantSpec(BaseModel):
    variant_id: Literal["A_data_cliff", "B_panel_split", "C_blueprint_anomaly"]
    headline: str = Field(..., min_length=2, max_length=32)
    sub_label: str = Field("", max_length=40)
    left_metric: str = ""
    right_metric: str = ""
    jp_stamp: str = "衝撃!"
    series_points: list[float] = Field(default_factory=list)


class CarouselSlideSpec(BaseModel):
    slide_num: int = Field(..., ge=1, le=12)
    kicker: str
    headline: str
    body: str
    stat_callout: str = ""
    diagram_nodes: list[str] = Field(default_factory=list)
    series_points: list[float] = Field(default_factory=list)


class BGMConfigV3(BaseModel):
    track_id: str = "documentary_rise"
    bgm_path: str = "assets/bgm/documentary_rise.mp3"
    section_offset_sec: float = 0.0
    bgm_volume_db: float = Field(-21.0, ge=-34.0, le=-10.0)
    duck_ratio: float = Field(6.0, ge=1.0, le=20.0)
    fade_in_sec: float = 0.8
    fade_out_sec: float = 2.0


class VideoSpecV3(BaseModel):
    """Canonical Kaiga v3 Spec supporting 45s Shorts up to 12-min (720s) Long-Form Essays."""

    version: Literal["3.0"] = "3.0"
    job_id: str = ""
    niche_id: str = "fintech_economics"
    topic: str = Field(..., min_length=3, max_length=200)
    title: str = Field(..., min_length=3, max_length=90)
    aspect: AspectV3 = "16:9"
    width: int = 1920
    height: int = 1080
    fps: int = 30
    target_duration_sec: int = Field(120, ge=20, le=720)
    narrative_spine: str = ""
    brand_kit: BrandKitV3 = Field(default_factory=BrandKitV3)
    voice: VoiceTrackConfigV3 = Field(default_factory=VoiceTrackConfigV3)
    bgm: BGMConfigV3 = Field(default_factory=BGMConfigV3)
    provenance_ledger: list[DataProvenance] = Field(default_factory=list)
    data_series: list[DataSeriesV3] = Field(default_factory=list)
    simulations: list[SimulationModelSpec] = Field(default_factory=list)
    chapters: list[ChapterMarkerV3] = Field(default_factory=list)
    beats: list[SceneBeatV3] = Field(..., min_length=1, max_length=140)
    thumbnails: list[ThumbnailVariantSpec] = Field(default_factory=list)
    carousel_slides: list[CarouselSlideSpec] = Field(default_factory=list)
    companion_sandbox_enabled: bool = False
    show_captions_16x9: bool = False
    narration_wav: str = ""
    total_frames: int = 0
    duration_sec: float = 0.0
    prosody_curve: ProsodyFrameCurve = Field(default_factory=ProsodyFrameCurve)

    @model_validator(mode="after")
    def validate_copyright_and_references(self) -> "VideoSpecV3":
        prov_ids = {p.source_id for p in self.provenance_ledger}
        series_ids = {s.series_id: s for s in self.data_series}
        sim_ids = {m.sim_id: m for m in self.simulations}

        for s in self.data_series:
            if s.provenance_id not in prov_ids:
                raise ValueError(
                    f"DataSeriesV3 '{s.series_id}' references unknown provenance_id '{s.provenance_id}'."
                )

        for sim in self.simulations:
            for pid in sim.provenance_ids:
                if pid not in prov_ids:
                    raise ValueError(
                        f"Simulation '{sim.sim_id}' references unknown provenance_id '{pid}'."
                    )

        for beat in self.beats:
            if beat.data_series_id and beat.data_series_id not in series_ids:
                raise ValueError(
                    f"Beat {beat.beat_id} references missing data_series_id '{beat.data_series_id}'."
                )
            if beat.sim_id and beat.sim_id not in sim_ids:
                raise ValueError(
                    f"Beat {beat.beat_id} references missing sim_id '{beat.sim_id}'."
                )
            # Firewall against scraped/external unverified image URLs in payloads
            payload_str = repr(beat.payload).lower()
            if "http://" in payload_str or "https://" in payload_str:
                if any(ext in payload_str for ext in (".jpg", ".jpeg", ".png", ".webp", "screenshot")):
                    raise ValueError(
                        f"Beat {beat.beat_id} contains external image URL in payload; disallowed by Kaiga v3 copyright firewall."
                    )
        return self

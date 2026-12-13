import { VisemeSpan, WordTimestamp } from '../types';
import { SimKind } from './shared/simEngine';

export type AspectV3 = '16:9' | '9:16' | '1:1';

export type SceneKindV3 =
  | 'kamishibai_thesis'
  | 'manga_multi_panel'
  | 'papercraft_chart'
  | 'paper_architecture'
  | 'papercraft_stress_test'
  | 'origami_geo_map'
  | 'archival_excerpt'
  | 'ink_code_terminal'
  | 'shadowbox_3d_diorama'
  | 'playable_bridge_cta';

export interface PapercraftPaletteV3 {
  palette_id: string;
  paper_bg: string;
  paper_secondary: string;
  paper_rim: string;
  cardboard_edge: string;
  ink_hex: string;
  cel_shadow_hex: string;
  accent_primary: string;
  accent_secondary: string;
  accent_success: string;
  accent_warn: string;
  halftone_opacity: number;
  paper_grain: number;
  ink_boil_on_twos: boolean;
  allow_jp_sfx_stamps: boolean;
}

export interface MascotStampConfigV3 {
  enabled: boolean;
  character_id: 'kaiga_analyst_ronin' | 'kaiga_kitsune_scribe' | 'kaiga_maker_owl';
  corner: 'bottom_left' | 'bottom_right' | 'top_left' | 'top_right';
  size_pct: number;
  expand_on_hooks: boolean;
  voice_reactive: boolean;
  accent_override?: string;
}

export interface BrandKitV3 {
  brand_id: string;
  display_name: string;
  tagline: string;
  palette: PapercraftPaletteV3;
  font_display: string;
  font_body: string;
  font_mono: string;
  font_jp_sfx: string;
  mascot_stamp: MascotStampConfigV3;
  show_prosody_rail: boolean;
  logo_text: string;
  logo_svg_path?: string;
  cta_url?: string;
  lead_magnet_label: string;
  disclaimer_text?: string;
}

export interface DataProvenanceV3 {
  source_id: string;
  source_type: string;
  citation_label: string;
  source_url?: string;
  license: string;
  fetched_utc?: string;
  verified_copyright_safe: boolean;
}

export interface DataPointV3 {
  label: string;
  value: number;
  secondary_value?: number | null;
  annotation?: string;
  highlight?: boolean;
}

export interface DataSeriesV3 {
  series_id: string;
  title: string;
  subtitle?: string;
  chart_type: 'line' | 'bar' | 'area' | 'waterfall' | 'compare_split';
  unit_prefix?: string;
  unit_suffix?: string;
  points: DataPointV3[];
  provenance_id: string;
}

export interface SimParameterV3 {
  key: string;
  label: string;
  unit: string;
  min_val: number;
  max_val: number;
  step: number;
  default_val: number;
}

export interface SimSweepKeyframeV3 {
  param_key: string;
  at_beat_progress: number;
  target_val: number;
}

export interface SimulationModelSpecV3 {
  sim_id: string;
  title: string;
  subtitle?: string;
  sim_kind: SimKind;
  parameters: SimParameterV3[];
  sweeps: SimSweepKeyframeV3[];
  preset_scenarios?: Record<string, Record<string, number>>;
  provenance_ids: string[];
}

export interface ProsodyFrameCurveV3 {
  fps: number;
  rms: number[];
  pitch_norm: number[];
  onset: number[];
  is_pause: boolean[];
  emphasis_frames: number[];
}

export interface VisualCueStepV3 {
  at_progress: number;
  action: string;
  target_id?: string;
  label?: string;
}

export interface SceneBeatV3 {
  beat_id: number;
  chapter_id: string;
  chapter_title: string;
  role: string;
  narration: string;
  impact_word: string;
  target_pace: 'snappy' | 'normal' | 'breathe_hold';
  scene_kind: SceneKindV3;
  transition_in: 'paper_fold' | 'manga_slash' | 'panel_slide' | 'ink_wipe' | 'cut';
  camera_move:
    | 'multiplane_push'
    | 'multiplane_pull'
    | 'pan_left_to_right'
    | 'pan_right_to_left'
    | 'dutch_tension'
    | 'orbit_diorama'
    | 'static_hold';
  stamp_emotion: 'focused' | 'curious' | 'shocked' | 'smug' | 'alert' | 'warm';
  jp_sfx?: string;
  sfx_cue?: string;
  data_series_id?: string;
  sim_id?: string;
  payload: Record<string, any>;
  micro_cues?: VisualCueStepV3[];
  short_extract_candidate?: boolean;
  start_sec: number;
  end_sec: number;
  start_frame: number;
  end_frame: number;
  impact_word_frame: number;
  words: WordTimestamp[];
  visemes: VisemeSpan[];
}

export interface ChapterMarkerV3 {
  chapter_id: string;
  title: string;
  start_sec: number;
  end_sec: number;
  summary?: string;
}

export interface ThumbnailVariantSpecV3 {
  variant_id: 'A_data_cliff' | 'B_panel_split' | 'C_blueprint_anomaly';
  headline: string;
  sub_label?: string;
  left_metric?: string;
  right_metric?: string;
  jp_stamp?: string;
  series_points?: number[];
}

export interface CarouselSlideSpecV3 {
  slide_num: number;
  kicker: string;
  headline: string;
  body: string;
  stat_callout?: string;
  diagram_nodes?: string[];
  series_points?: number[];
}

export interface VideoSpecV3 {
  version: '3.0';
  job_id: string;
  niche_id: string;
  topic: string;
  title: string;
  aspect: AspectV3;
  width: number;
  height: number;
  fps: number;
  target_duration_sec: number;
  narrative_spine?: string;
  brand_kit: BrandKitV3;
  provenance_ledger: DataProvenanceV3[];
  data_series: DataSeriesV3[];
  simulations: SimulationModelSpecV3[];
  chapters: ChapterMarkerV3[];
  beats: SceneBeatV3[];
  thumbnails: ThumbnailVariantSpecV3[];
  carousel_slides: CarouselSlideSpecV3[];
  companion_sandbox_enabled: boolean;
  show_captions_16x9: boolean;
  narration_wav: string;
  total_frames: number;
  duration_sec: number;
  prosody_curve: ProsodyFrameCurveV3;
  // Optional bundled natural-earth geojson injected during compile for offline maps
  geo_countries?: any;
}

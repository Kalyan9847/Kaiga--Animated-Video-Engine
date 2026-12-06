export type StyleMood = 'kamishibai_paper';

export type BgmMood = 'action' | 'moody' | 'explainer';

export type ShotCardType =
  | 'CharacterHookCard'
  | 'SlashRevealCard'
  | 'ManhwaWhipCard'
  | 'PhysicsDropCard'
  | 'ExplainerDiagramCard'
  | 'SplitMangaPanelCard';

export type CameraMoveType =
  | 'dolly_push_in'
  | 'dolly_pull_out'
  | 'low_angle_orbit'
  | 'whip_pan_left'
  | 'whip_pan_right'
  | 'dutch_tilt'
  | 'top_down_drop'
  | 'static_tension';

export type PoseType =
  | 'idle'
  | 'pointing'
  | 'shocked'
  | 'arms_crossed'
  | 'sword_slash'
  | 'head_tilt';

export type EmotionType =
  | 'neutral'
  | 'shocked'
  | 'angry'
  | 'smug'
  | 'sad'
  | 'excited';

export type PropShaderMode = 'cel_ink' | 'realistic_pbr';

export type PhysicsPresetType =
  | 'none'
  | 'clone_stack'
  | 'gravity_pour'
  | 'panel_shatter';

export type SfxCueType =
  | 'none'
  | 'slash'
  | 'whip'
  | 'impact_bass'
  | 'ui_pop'
  | 'whoosh'
  | 'riser'
  | 'paper_flip'
  | 'shatter';

export type VisemeCode = 'closed' | 'aa' | 'ih' | 'ou' | 'ee' | 'oh';

export interface WordTimestamp {
  text: string;
  start_sec: number;
  end_sec: number;
  start_frame: number;
  end_frame: number;
  is_impact?: boolean;
}

export interface VisemeSpan {
  viseme: VisemeCode;
  start_frame: number;
  end_frame: number;
}

export interface CharacterPalette {
  skin_hex: string;
  hair_hex: string;
  hair_tip_hex: string;
  eye_hex: string;
  outfit_top_hex: string;
  outfit_bottom_hex: string;
  accent_hex: string;
  hair_style: 'spiky' | 'bob' | 'long_sweep' | 'messy';
  outfit_style: 'hoodie' | 'blazer' | 'tshirt' | 'trenchcoat';
  use_vrm_orbit?: boolean;
}

export interface BeatPlan {
  beat_id: number;
  narration: string;
  impact_word: string;
  emotion: EmotionType;
  shot_card: ShotCardType;
  camera_move: CameraMoveType;
  pose: PoseType;
  prop_query: string;
  prop_path: string;
  prop_kind: 'svg' | 'glb' | 'none';
  prop_shader: PropShaderMode;
  physics_preset: PhysicsPresetType;
  sfx_cue: SfxCueType;
  jp_sfx: string;
  gauge_label?: string;
  gauge_value?: number;
  use_3d_vrm?: boolean;
  start_sec: number;
  end_sec: number;
  start_frame: number;
  end_frame: number;
  impact_word_frame: number;
  impact_flash: boolean;
  transition_whip: boolean;
  slash_arc: boolean;
  words: WordTimestamp[];
  visemes: VisemeSpan[];
}

export interface LockedVideoPlan {
  version: string;
  topic: string;
  title: string;
  style: StyleMood;
  bgm_mood: BgmMood;
  bgm_path: string;
  accent_hex: string;
  fps: number;
  width: number;
  height: number;
  total_frames: number;
  duration_sec: number;
  narration_wav: string;
  character: CharacterPalette;
  beats: BeatPlan[];
}

// =========================================================================
// VideoSpec v2 (Universal Composable Scene Graph IR)
// =========================================================================

export interface ThemeTokens {
  theme_id: string;
  bg_primary: string;
  bg_secondary: string;
  surface_hex: string;
  ink_hex: string;
  accent_primary: string;
  accent_secondary: string;
  caption_style: 'pill_card' | 'bold_kinetic' | 'editorial_bar' | 'chalk_hand' | 'minimal_glow';
  font_display: string;
  font_body: string;
  paper_grain: number;
  outline_px: number;
  allow_manga_sfx_text: boolean;
}

export type HairStyleV2 =
  | 'short_crop'
  | 'curly_fade'
  | 'messy_quiff'
  | 'slick_back'
  | 'long_sweep'
  | 'wavy_bob'
  | 'high_ponytail'
  | 'twin_buns'
  | 'afro_puff'
  | 'bald_clean';

export type OutfitStyleV2 =
  | 'hoodie'
  | 'blazer'
  | 'tshirt'
  | 'trenchcoat'
  | 'lab_coat'
  | 'sweater'
  | 'apron'
  | 'jacket'
  | 'turtleneck';

export type EyeStyleV2 =
  | 'expressive_round'
  | 'sharp_almond'
  | 'friendly_oval'
  | 'comic_minimal'
  | 'wide_anime';

export type FacialHairV2 = 'none' | 'stubble' | 'short_beard' | 'mustache' | 'goatee';
export type AccessoryV2 =
  | 'none'
  | 'round_glasses'
  | 'rect_glasses'
  | 'headphones'
  | 'beanie'
  | 'cap'
  | 'earrings'
  | 'bowtie'
  | 'stethoscope';

export type GestureV2 =
  | 'relaxed_idle'
  | 'wave_hi'
  | 'point_prop'
  | 'shrug_confused'
  | 'palm_present'
  | 'think_chin'
  | 'hands_up_shock'
  | 'arms_crossed'
  | 'count_fingers'
  | 'thumbs_up'
  | 'slump_tired'
  | 'sip_cup';

export type EmotionV2 =
  | 'warm'
  | 'curious'
  | 'surprised'
  | 'skeptical'
  | 'tired'
  | 'frustrated'
  | 'confident'
  | 'excited'
  | 'empathetic';

export type CameraMoveV2 =
  | 'static_clean'
  | 'push_in_slow'
  | 'pull_out_reveal'
  | 'pedestal_up'
  | 'pedestal_down'
  | 'tilt_up'
  | 'tilt_down'
  | 'truck_left'
  | 'truck_right'
  | 'orbit_subtle'
  | 'whip_left'
  | 'whip_right'
  | 'dutch_accent'
  | 'rack_focus_prop';

export interface VoiceSignature {
  engine: 'kokoro' | 'qwen3';
  voice_spec: string;
  speed: number;
  pause_scale: number;
  gender_presentation: 'masculine' | 'feminine' | 'androgynous';
  energy_profile: string;
}

export interface CharacterPersona {
  persona_id: string;
  display_name: string;
  rig_backend: 'articulated_25d' | 'open_peeps_rig' | 'vrm_3d';
  body_build: 'slim' | 'average' | 'broad' | 'compact';
  face_shape: 'oval' | 'round' | 'angular' | 'heart' | 'square';
  skin_hex: string;
  hair_style: HairStyleV2;
  hair_hex: string;
  hair_highlight_hex: string;
  eye_style: EyeStyleV2;
  eye_hex: string;
  facial_hair: FacialHairV2;
  accessory: AccessoryV2;
  outfit_style: OutfitStyleV2;
  outfit_top_hex: string;
  outfit_bottom_hex: string;
  voice: VoiceSignature;
}

export interface BackgroundSpec {
  bg_type: 'procedural_env' | 'layered_svg_diorama' | 'depth_plate_25d' | 'abstract_motion';
  preset_id: string;
  time_of_day: 'dawn' | 'morning' | 'noon' | 'afternoon' | 'sunset' | 'night' | 'studio';
  palette_override: string[];
  ambient_motion:
    | 'none'
    | 'sunbeams_drift'
    | 'floating_particles'
    | 'steam_rise'
    | 'rain_streaks'
    | 'neural_pulses'
    | 'cloud_pan'
    | 'grid_scroll';
  diorama_layers?: string[];
  plate_image_path?: string;
  depth_map_path?: string;
}

export interface StagedProp {
  prop_id: string;
  query: string;
  resolved_path: string;
  kind: 'svg' | 'glb' | 'emoji_badge' | 'none';
  slot:
    | 'top_left'
    | 'top_right'
    | 'mid_right'
    | 'mid_left'
    | 'held_right_hand'
    | 'orbit_halo'
    | 'background_float';
  enter_anim: 'pop_spring' | 'slide_in' | 'drop_bounce' | 'fade_scale' | 'orbit_in';
  enter_delay_frames: number;
  scale: number;
  reusable_anchor?: boolean;
}

export interface MotionGraphicPrimitive {
  kind:
    | 'none'
    | 'progress_meter'
    | 'stat_counter'
    | 'split_compare'
    | 'timeline_bar'
    | 'callout_card'
    | 'bullet_checklist'
    | 'flow_arrow'
    | 'alert_banner';
  title: string;
  subtitle?: string;
  value: number;
  max_value: number;
  unit: string;
  items: string[];
  left_label?: string;
  right_label?: string;
  position: 'top_card' | 'upper_split' | 'side_callout' | 'center_stage';
}

export interface CharacterAction {
  stance: 'centered' | 'left_third' | 'right_third' | 'close_bust' | 'lean_in' | 'offscreen_narrator';
  gesture_start: GestureV2;
  gesture_end: GestureV2;
  emotion_start: EmotionV2;
  emotion_end: EmotionV2;
  gaze_target: 'viewer' | 'prop_right' | 'prop_left' | 'up_think' | 'down_glance';
  motion_intensity: number;
}

export interface CameraSpec {
  move: CameraMoveV2;
  start_zoom: number;
  end_zoom: number;
  hold_end_frames: number;
  handheld_shake: number;
}

export interface SceneBeatV2 {
  beat_id: number;
  role: string;
  narration: string;
  impact_word: string;
  target_pace: 'snappy' | 'normal' | 'breathe_hold';
  background: BackgroundSpec;
  character_action: CharacterAction;
  camera: CameraSpec;
  props: StagedProp[];
  physics_preset: 'none' | 'prop_rain' | 'prop_stack' | 'card_shatter';
  physics_prop_id?: string;
  motion_graphic: MotionGraphicPrimitive;
  transition_in: 'cut' | 'whip_blur' | 'slide_wipe' | 'iris_pop' | 'paper_fold' | 'cross_dissolve';
  jp_sfx?: string;
  start_sec: number;
  end_sec: number;
  start_frame: number;
  end_frame: number;
  impact_word_frame: number;
  words: WordTimestamp[];
  visemes: VisemeSpan[];
}

export interface VideoSpecV2 {
  version: '2.0';
  job_id?: string;
  topic: string;
  title: string;
  aspect: '9:16' | '16:9' | '1:1';
  width: number;
  height: number;
  fps: number;
  channel_profile_id?: string;
  theme: ThemeTokens;
  character: CharacterPersona;
  beats: SceneBeatV2[];
  narration_wav: string;
  total_frames: number;
  duration_sec: number;
}

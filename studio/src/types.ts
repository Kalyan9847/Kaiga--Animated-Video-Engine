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

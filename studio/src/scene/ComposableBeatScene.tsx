import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { CharacterPersona, SceneBeatV2, ThemeTokens } from '../types';
import { resolveThemeTokens } from '../styles/ThemeRegistry';
import { BackgroundRouter } from '../backgrounds/BackgroundRouter';
import { CameraRigV2 } from '../stage/CameraRigV2';
import { Articulated25DRig } from '../characters/Articulated25DRig';
import { VRMRuntimeRig } from '../characters/VRMRuntimeRig';
import { MultiPropStage } from '../stage/MultiPropStage';
import { PhysicsStage } from '../stage/PhysicsStage';
import { MotionGraphicOverlay } from '../overlays/MotionGraphicOverlay';
import { KineticCaptionLayer } from '../overlays/KineticCaptionLayer';

interface ComposableBeatSceneProps {
  beat: SceneBeatV2;
  persona: CharacterPersona;
  theme: ThemeTokens;
  planTitle: string;
  width: number;
  height: number;
}

function stanceToPosition(stance: SceneBeatV2['character_action']['stance']): [number, number, number] {
  if (stance === 'left_third') return [-0.28, -0.34, 0];
  if (stance === 'right_third') return [0.28, -0.34, 0];
  if (stance === 'close_bust') return [0, -0.24, 0.32];
  if (stance === 'lean_in') return [0, -0.28, 0.22];
  return [0, -0.34, 0];
}

function mapEmotionToV1(emo: string): 'neutral' | 'shocked' | 'angry' | 'smug' | 'sad' | 'excited' {
  if (emo === 'surprised') return 'shocked';
  if (emo === 'frustrated') return 'angry';
  if (emo === 'confident' || emo === 'skeptical') return 'smug';
  if (emo === 'tired' || emo === 'empathetic') return 'sad';
  if (emo === 'excited') return 'excited';
  return 'neutral';
}

function mapPhysicsToV1(preset: SceneBeatV2['physics_preset']): 'none' | 'clone_stack' | 'gravity_pour' | 'panel_shatter' {
  if (preset === 'prop_stack') return 'clone_stack';
  if (preset === 'prop_rain') return 'gravity_pour';
  if (preset === 'card_shatter') return 'panel_shatter';
  return 'none';
}

export const ComposableBeatScene: React.FC<ComposableBeatSceneProps> = ({
  beat,
  persona,
  theme: rawTheme,
  planTitle,
  width,
  height,
}) => {
  const frame = useCurrentFrame();
  const theme = resolveThemeTokens(rawTheme);
  const durationFrames = Math.max(1, beat.end_frame - beat.start_frame);
  const impactOffset = beat.impact_word_frame - beat.start_frame;

  const whipActive = beat.transition_in === 'whip_blur' && frame < 6;
  const whipOpacity = whipActive ? interpolate(frame, [0, 1, 5], [0.75, 0.45, 0], { extrapolateRight: 'clamp' }) : 0;
  const slideOffset =
    beat.transition_in === 'slide_wipe' && frame < 7
      ? interpolate(frame, [0, 6], [120, 0], { extrapolateRight: 'clamp' })
      : 0;

  const charPos = stanceToPosition(beat.character_action.stance);
  const charScale = beat.character_action.stance === 'close_bust' ? 1.08 : 0.96;
  const physicsProp = beat.props?.find((p) => p.prop_id === beat.physics_prop_id) || beat.props?.[0];

  return (
    <AbsoluteFill style={{ transform: `translateX(${slideOffset}px)` }}>
      <ThreeCanvas
        width={width}
        height={height}
        flat
        shadows="percentage"
        camera={{ position: [0, 0.16, 5.35], fov: 38 }}
      >
        <BackgroundRouter background={beat.background} theme={theme} />
        <CameraRigV2
          cameraSpec={beat.camera}
          durationFrames={durationFrames}
          baseTarget={[0, 0.14, 0]}
          baseDistance={5.35}
          impactOffsetFrames={impactOffset}
        />

        {beat.character_action.stance !== 'offscreen_narrator' && (
          persona.rig_backend === 'vrm_3d' ? (
            <VRMRuntimeRig
              palette={{
                skin_hex: persona.skin_hex,
                hair_hex: persona.hair_hex,
                hair_tip_hex: persona.hair_highlight_hex,
                eye_hex: persona.eye_hex,
                outfit_top_hex: persona.outfit_top_hex,
                outfit_bottom_hex: persona.outfit_bottom_hex,
                accent_hex: theme.accent_primary,
                hair_style: 'long_sweep',
                outfit_style: 'hoodie',
              }}
              pose={beat.character_action.gesture_end === 'point_prop' ? 'pointing' : 'idle'}
              emotion={mapEmotionToV1(beat.character_action.emotion_end)}
              visemes={beat.visemes}
              beatStartFrame={beat.start_frame}
              position={[charPos[0], -1.25, charPos[2]]}
              scale={1.68}
            />
          ) : (
            <Articulated25DRig
              persona={persona}
              action={beat.character_action}
              visemes={beat.visemes}
              beatStartFrame={beat.start_frame}
              durationFrames={durationFrames}
              impactOffsetFrames={impactOffset}
              inkColor="#1A1822"
              accentColor={theme.accent_primary}
              position={charPos}
              scale={charScale}
            />
          )
        )}

        <MultiPropStage
          propsList={beat.props}
          stance={beat.character_action.stance}
          theme={theme}
        />

        {beat.physics_preset !== 'none' && (
          <PhysicsStage
            preset={mapPhysicsToV1(beat.physics_preset)}
            durationFrames={durationFrames}
            accentHex={theme.accent_primary}
            impactFrameOffset={impactOffset}
            propPath={physicsProp?.kind === 'svg' ? physicsProp.resolved_path : undefined}
            origin={[beat.character_action.stance === 'left_third' ? 0.55 : -0.55, -0.05, 0.35]}
          />
        )}
      </ThreeCanvas>

      {/* Motion Graphic Widgets (meters, counters, splits, timelines, checklists) */}
      <MotionGraphicOverlay graphic={beat.motion_graphic} theme={theme} durationFrames={durationFrames} />

      {/* Transition Whip Overlay */}
      {whipActive && (
        <div
          style={{
            position: 'absolute',
            inset: -60,
            opacity: whipOpacity,
            transform: `scale(${1.12 - frame * 0.02})`,
            background: `repeating-conic-gradient(from ${frame * 8}deg at 50% 48%, rgba(15,23,42,0.16) 0deg 1.5deg, transparent 1.5deg 10deg)`,
            pointerEvents: 'none',
          }}
        />
      )}

      {/* Clean Subtle Theme Frame */}
      <div
        style={{
          position: 'absolute',
          inset: 12,
          border: `${Math.max(2, Math.round(theme.outline_px))}px solid ${theme.ink_hex}`,
          borderRadius: 8,
          pointerEvents: 'none',
          opacity: 0.72,
        }}
      />

      <KineticCaptionLayer
        words={beat.words}
        beatStartFrame={beat.start_frame}
        theme={theme}
        jpSfx={beat.jp_sfx || ''}
        topBanner={beat.beat_id === 1 && beat.motion_graphic.kind === 'none' ? planTitle : undefined}
      />
    </AbsoluteFill>
  );
};

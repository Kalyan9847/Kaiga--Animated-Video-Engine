import React from 'react';
import { AbsoluteFill } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { BeatPlan, CharacterPalette } from '../types';
import { KAMISHIBAI_STYLE } from '../styles/StyleBible';
import { PaperStage } from '../stage/PaperStage';
import { CameraRig } from '../stage/CameraRig';
import { Anime2DRig } from '../characters/Anime2DRig';
import { VRMRuntimeRig } from '../characters/VRMRuntimeRig';
import { PropLayer } from '../stage/PropLayer';
import { FXLayer } from '../stage/FXLayer';
import { MangaOverlay } from '../stage/MangaOverlay';

export interface ShotCardProps {
  beat: BeatPlan;
  character: CharacterPalette;
  accentHex: string;
  planTitle: string;
  width: number;
  height: number;
}

/**
 * Shot Card 1: CharacterHookCard
 * Tight dramatic framing on the anime hero + title slam banner + speed lines on impact.
 */
export const CharacterHookCard: React.FC<ShotCardProps> = ({
  beat,
  character,
  accentHex,
  planTitle,
  width,
  height,
}) => {
  const durationFrames = Math.max(1, beat.end_frame - beat.start_frame);
  const impactOffset = beat.impact_word_frame - beat.start_frame;

  return (
    <AbsoluteFill>
      <ThreeCanvas
        width={width}
        height={height}
        flat
        shadows="percentage"
        camera={{ position: [0, 0.28, 4.95], fov: 37 }}
      >
        <PaperStage accentHex={accentHex} variant="dramatic" />
        <CameraRig
          move={beat.camera_move}
          durationFrames={durationFrames}
          baseTarget={[0, 0.25, 0]}
          baseDistance={4.95}
          impactFrameOffset={impactOffset}
        />

        {beat.use_3d_vrm ? (
          <VRMRuntimeRig
            palette={character}
            pose={beat.pose}
            emotion={beat.emotion}
            visemes={beat.visemes}
            beatStartFrame={beat.start_frame}
            position={[0, -1.25, 0]}
            scale={1.72}
          />
        ) : (
          <Anime2DRig
            palette={character}
            pose={beat.pose}
            emotion={beat.emotion}
            visemes={beat.visemes}
            beatStartFrame={beat.start_frame}
            position={[0, -0.22, 0]}
            scale={1.06}
          />
        )}

        {beat.prop_kind !== 'none' && beat.prop_path && (
          <PropLayer
            propPath={beat.prop_path}
            propKind={beat.prop_kind}
            shaderMode={beat.prop_shader}
            accentHex={accentHex}
            position={[0.46, 0.42, 0.35]}
            scale={0.62}
          />
        )}
      </ThreeCanvas>

      <FXLayer
        accentHex={accentHex}
        emotion={beat.emotion}
        transitionWhip={beat.transition_whip}
        slashArc={beat.slash_arc}
        impactFlash={beat.impact_flash}
        impactFrameOffset={impactOffset}
        forceSpeedLines
      />

      <MangaOverlay
        words={beat.words}
        beatStartFrame={beat.start_frame}
        accentHex={accentHex}
        jpSfx={beat.jp_sfx}
        topBanner={beat.beat_id === 1 ? planTitle : undefined}
      />
    </AbsoluteFill>
  );
};

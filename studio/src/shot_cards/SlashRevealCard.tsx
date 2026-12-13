import React from 'react';
import { AbsoluteFill } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { ShotCardProps } from './CharacterHookCard';
import { PaperStage } from '../stage/PaperStage';
import { CameraRig } from '../stage/CameraRig';
import { Anime2DRig } from '../characters/Anime2DRig';
import { PropLayer } from '../stage/PropLayer';
import { FXLayer } from '../stage/FXLayer';
import { MangaOverlay } from '../stage/MangaOverlay';
import { KAMISHIBAI_STYLE } from '../styles/StyleBible';

/**
 * Shot Card 2: SlashRevealCard
 * HOWCOW-inspired 12fps pose snap + white curved slash smear arc +
 * foreground hero prop (supports realistic_pbr contrast gag or cel_ink).
 */
export const SlashRevealCard: React.FC<ShotCardProps> = ({
  beat,
  character,
  accentHex,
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
        camera={{ position: [0, 0.15, 5.45], fov: 38 }}
      >
        <PaperStage accentHex={accentHex} variant="dramatic" />
        <CameraRig
          move={beat.camera_move}
          durationFrames={durationFrames}
          baseTarget={[0.02, 0.12, 0]}
          baseDistance={5.45}
          impactFrameOffset={impactOffset}
        />

        <Anime2DRig
          palette={character}
          pose={beat.pose}
          emotion={beat.emotion}
          visemes={beat.visemes}
          beatStartFrame={beat.start_frame}
          position={[-0.34, -0.24, KAMISHIBAI_STYLE.depthPlanes.heroZ]}
          scale={0.90}
        />

        {/* Cut-paper pedestal block in foreground for contrast prop */}
        <mesh position={[0.44, -0.96, 1.05]} castShadow receiveShadow>
          <boxGeometry args={[0.68, 0.54, 0.68]} />
          <meshStandardMaterial color={KAMISHIBAI_STYLE.paperRim} roughness={0.92} />
        </mesh>

        {beat.prop_kind !== 'none' && beat.prop_path && (
          <PropLayer
            propPath={beat.prop_path}
            propKind={beat.prop_kind}
            shaderMode={beat.prop_shader}
            accentHex={accentHex}
            position={[0.44, -0.34, 1.08]}
            scale={0.72}
          />
        )}
      </ThreeCanvas>

      <FXLayer
        accentHex={accentHex}
        emotion={beat.emotion}
        transitionWhip={beat.transition_whip}
        slashArc
        impactFlash={beat.impact_flash}
        impactFrameOffset={impactOffset}
      />

      <MangaOverlay
        words={beat.words}
        beatStartFrame={beat.start_frame}
        accentHex={accentHex}
        jpSfx={beat.jp_sfx || 'ザシュ!'}
      />
    </AbsoluteFill>
  );
};

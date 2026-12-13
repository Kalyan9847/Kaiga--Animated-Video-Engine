import React from 'react';
import { AbsoluteFill } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { ShotCardProps } from './CharacterHookCard';
import { PaperStage } from '../stage/PaperStage';
import { CameraRig } from '../stage/CameraRig';
import { Anime2DRig } from '../characters/Anime2DRig';
import { VRMRuntimeRig } from '../characters/VRMRuntimeRig';
import { PropLayer } from '../stage/PropLayer';
import { FXLayer } from '../stage/FXLayer';
import { MangaOverlay } from '../stage/MangaOverlay';
import { KAMISHIBAI_STYLE } from '../styles/StyleBible';

/**
 * Shot Card 3: ManhwaWhipCard
 * Clean multi-plane paper-cut manhwa framing + radial zoom-blur whip cut
 * + deep background prop silhouette for strong 2.5D parallax.
 */
export const ManhwaWhipCard: React.FC<ShotCardProps> = ({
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
        camera={{ position: [0, 0.2, 4.95], fov: 38 }}
      >
        <PaperStage accentHex={accentHex} variant="default" />
        <CameraRig
          move={beat.camera_move}
          durationFrames={durationFrames}
          baseTarget={[0, 0.18, 0]}
          baseDistance={4.95}
          impactFrameOffset={impactOffset}
        />

        {/* Midground oversized cut-paper prop behind character for crisp depth parallax */}
        {beat.prop_kind !== 'none' && beat.prop_path && (
          <PropLayer
            propPath={beat.prop_path}
            propKind={beat.prop_kind}
            shaderMode={beat.prop_shader}
            accentHex={accentHex}
            position={[-0.78, 0.68, -1.35]}
            scale={1.38}
          />
        )}

        {/* Accent vertical bookmark banner behind hero */}
        <mesh position={[0.42, 0.1, -0.55]} rotation={[0, 0, -0.05]} castShadow>
          <planeGeometry args={[1.65, 4.2]} />
          <meshStandardMaterial color={accentHex} roughness={0.85} />
        </mesh>

        {beat.use_3d_vrm ? (
          <VRMRuntimeRig
            palette={character}
            pose={beat.pose}
            emotion={beat.emotion}
            visemes={beat.visemes}
            beatStartFrame={beat.start_frame}
            position={[0.22, -1.35, 0.1]}
            scale={1.68}
          />
        ) : (
          <Anime2DRig
            palette={character}
            pose={beat.pose}
            emotion={beat.emotion}
            visemes={beat.visemes}
            beatStartFrame={beat.start_frame}
            position={[0.28, -0.22, KAMISHIBAI_STYLE.depthPlanes.heroZ]}
            scale={1.04}
          />
        )}
      </ThreeCanvas>

      <FXLayer
        accentHex={accentHex}
        emotion={beat.emotion}
        transitionWhip
        slashArc={beat.slash_arc}
        impactFlash={beat.impact_flash}
        impactFrameOffset={impactOffset}
      />

      <MangaOverlay
        words={beat.words}
        beatStartFrame={beat.start_frame}
        accentHex={accentHex}
        jpSfx={beat.jp_sfx}
      />
    </AbsoluteFill>
  );
};

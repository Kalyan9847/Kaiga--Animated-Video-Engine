import React from 'react';
import { AbsoluteFill } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { ShotCardProps } from './CharacterHookCard';
import { PaperStage } from '../stage/PaperStage';
import { CameraRig } from '../stage/CameraRig';
import { Anime2DRig } from '../characters/Anime2DRig';
import { PropLayer } from '../stage/PropLayer';
import { PhysicsStage } from '../stage/PhysicsStage';
import { FXLayer } from '../stage/FXLayer';
import { MangaOverlay } from '../stage/MangaOverlay';

/**
 * Shot Card 4: PhysicsDropCard
 * Deterministic pre-baked Rapier physics gag (clone_stack, gravity_pour, panel_shatter)
 * paired with our 12fps reacting anime character and cel-shaded/PBR prop.
 */
export const PhysicsDropCard: React.FC<ShotCardProps> = ({
  beat,
  character,
  accentHex,
  width,
  height,
}) => {
  const durationFrames = Math.max(1, beat.end_frame - beat.start_frame);
  const impactOffset = beat.impact_word_frame - beat.start_frame;
  const physicsPreset = beat.physics_preset === 'none' ? 'clone_stack' : beat.physics_preset;

  return (
    <AbsoluteFill>
      <ThreeCanvas
        width={width}
        height={height}
        flat
        shadows="percentage"
        camera={{ position: [0, 0.35, 6.25], fov: 40 }}
      >
        <PaperStage accentHex={accentHex} variant="default" />
        <CameraRig
          move={beat.camera_move}
          durationFrames={durationFrames}
          baseTarget={[0, 0.05, 0.15]}
          baseDistance={6.25}
          impactFrameOffset={impactOffset}
        />

        <Anime2DRig
          palette={character}
          pose={beat.pose}
          emotion={beat.emotion}
          visemes={beat.visemes}
          beatStartFrame={beat.start_frame}
          position={[-0.58, -0.22, -0.2]}
          scale={0.88}
        />

        <PhysicsStage
          preset={physicsPreset}
          durationFrames={durationFrames}
          accentHex={accentHex}
          impactFrameOffset={impactOffset}
          origin={[0.38, -0.05, 0.3]}
        />

        {beat.prop_kind !== 'none' && beat.prop_path && (
          <PropLayer
            propPath={beat.prop_path}
            propKind={beat.prop_kind}
            shaderMode={beat.prop_shader}
            accentHex={accentHex}
            position={[0.44, 0.78, 0.25]}
            scale={0.56}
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
      />

      <MangaOverlay
        words={beat.words}
        beatStartFrame={beat.start_frame}
        accentHex={accentHex}
        jpSfx={beat.jp_sfx || 'ドドン!'}
      />
    </AbsoluteFill>
  );
};

import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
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
 * Shot Card 5: ExplainerDiagramCard
 * Tiny Cosmos-style kinetic paper gauge & counter card + pointing anime host + hero prop.
 */
export const ExplainerDiagramCard: React.FC<ShotCardProps> = ({
  beat,
  character,
  accentHex,
  width,
  height,
}) => {
  const frame = useCurrentFrame();
  const durationFrames = Math.max(1, beat.end_frame - beat.start_frame);
  const impactOffset = beat.impact_word_frame - beat.start_frame;

  const targetVal = typeof beat.gauge_value === 'number' ? beat.gauge_value : 100;
  const label = beat.gauge_label || beat.impact_word.toUpperCase() || 'POWER';

  const progress = interpolate(frame, [2, Math.max(6, Math.round(durationFrames * 0.68))], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });
  const displayVal = Math.round(targetVal * progress);
  const targetRatio = targetVal <= 100 ? Math.max(2, targetVal) : 100;
  const barPct = Math.round(Math.min(100, Math.max(2, progress * targetRatio)));

  return (
    <AbsoluteFill>
      <ThreeCanvas
        width={width}
        height={height}
        flat
        shadows="percentage"
        camera={{ position: [0, 0.2, 5.5], fov: 38 }}
      >
        <PaperStage accentHex={accentHex} variant="diagram" />
        <CameraRig
          move={beat.camera_move}
          durationFrames={durationFrames}
          baseTarget={[0, 0.15, 0]}
          baseDistance={5.5}
          impactFrameOffset={impactOffset}
        />

        <Anime2DRig
          palette={character}
          pose={beat.pose === 'idle' ? 'pointing' : beat.pose}
          emotion={beat.emotion}
          visemes={beat.visemes}
          beatStartFrame={beat.start_frame}
          position={[-0.38, -0.34, KAMISHIBAI_STYLE.depthPlanes.heroZ]}
          scale={0.86}
        />

        {beat.prop_kind !== 'none' && beat.prop_path && (
          <PropLayer
            propPath={beat.prop_path}
            propKind={beat.prop_kind}
            shaderMode={beat.prop_shader}
            accentHex={accentHex}
            position={[0.52, -0.2, 1.15]}
            scale={0.84}
          />
        )}
      </ThreeCanvas>

      {/* Cut-Paper Animated Counter & Meter Card in Upper Safe Zone */}
      <div
        style={{
          position: 'absolute',
          top: 150,
          left: 72,
          right: 72,
          backgroundColor: KAMISHIBAI_STYLE.paperRim,
          border: `6px solid ${KAMISHIBAI_STYLE.inkColor}`,
          boxShadow: `10px 10px 0px ${KAMISHIBAI_STYLE.inkColor}`,
          borderRadius: 12,
          padding: '22px 28px',
          transform: `rotate(-1.2deg) scale(${0.92 + 0.08 * progress})`,
          pointerEvents: 'none',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'baseline',
            marginBottom: 14,
          }}
        >
          <span
            style={{
              fontFamily: KAMISHIBAI_STYLE.typography.displayFamily,
              fontSize: 34,
              fontWeight: 900,
              color: KAMISHIBAI_STYLE.inkColor,
              letterSpacing: 1.5,
            }}
          >
            {label}
          </span>
          <span
            style={{
              fontFamily: KAMISHIBAI_STYLE.typography.displayFamily,
              fontSize: 58,
              fontWeight: 900,
              color: accentHex,
              lineHeight: 1.0,
            }}
          >
            {displayVal}
            {targetVal <= 100 && !label.includes('SEC') ? '%' : 'x'}
          </span>
        </div>
        <div
          style={{
            width: '100%',
            height: 24,
            backgroundColor: KAMISHIBAI_STYLE.paperSecondary,
            border: `4px solid ${KAMISHIBAI_STYLE.inkColor}`,
            borderRadius: 8,
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              width: `${barPct}%`,
              height: '100%',
              backgroundColor: accentHex,
            }}
          />
        </div>
      </div>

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
        jpSfx={beat.jp_sfx}
        jpSfxTop={395}
      />
    </AbsoluteFill>
  );
};

import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';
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
 * Shot Card 6: SplitMangaPanelCard
 * Diagonal cut-paper manga gutters separating character reaction & hero prop focus.
 */
export const SplitMangaPanelCard: React.FC<ShotCardProps> = ({
  beat,
  character,
  accentHex,
  width,
  height,
}) => {
  const frame = useCurrentFrame();
  const durationFrames = Math.max(1, beat.end_frame - beat.start_frame);
  const impactOffset = beat.impact_word_frame - beat.start_frame;

  const panelSlide = interpolate(frame, [0, 7], [140, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill>
      <ThreeCanvas
        width={width}
        height={height}
        flat
        shadows="percentage"
        camera={{ position: [0, 0.22, 5.55], fov: 38 }}
      >
        <PaperStage accentHex={accentHex} variant="dramatic" />
        <CameraRig
          move={beat.camera_move}
          durationFrames={durationFrames}
          baseTarget={[0, 0.14, 0]}
          baseDistance={5.55}
          impactFrameOffset={impactOffset}
        />

        <Anime2DRig
          palette={character}
          pose={beat.pose}
          emotion={beat.emotion}
          visemes={beat.visemes}
          beatStartFrame={beat.start_frame}
          position={[-0.28, -0.36, KAMISHIBAI_STYLE.depthPlanes.heroZ]}
          scale={0.92}
        />

        {beat.prop_kind !== 'none' && beat.prop_path && (
          <PropLayer
            propPath={beat.prop_path}
            propKind={beat.prop_kind}
            shaderMode={beat.prop_shader}
            accentHex={accentHex}
            position={[0.34, 0.56, 0.40]}
            scale={0.68}
          />
        )}
      </ThreeCanvas>

      {/* Tilted Top & Bottom Cut-Paper Manga Panel Gutters (clear of character chest!) */}
      <svg
        width="1080"
        height="1920"
        viewBox="0 0 1080 1920"
        style={{
          position: 'absolute',
          inset: 0,
          pointerEvents: 'none',
          transform: `translateY(${panelSlide * 0.2}px)`,
        }}
      >
        <polygon
          points="0,310 1080,195 1080,224 0,339"
          fill={KAMISHIBAI_STYLE.paperRim}
          stroke={KAMISHIBAI_STYLE.inkColor}
          strokeWidth="7"
        />
        <polygon
          points="0,1515 1080,1435 1080,1464 0,1544"
          fill={accentHex}
          stroke={KAMISHIBAI_STYLE.inkColor}
          strokeWidth="7"
        />
        <rect
          x="52"
          y="72"
          width="330"
          height="64"
          rx="6"
          fill={KAMISHIBAI_STYLE.paperRim}
          stroke={KAMISHIBAI_STYLE.inkColor}
          strokeWidth="6"
        />
        <text
          x="217"
          y="116"
          textAnchor="middle"
          fontFamily={KAMISHIBAI_STYLE.typography.displayFamily}
          fontSize="30"
          fontWeight="900"
          fill={KAMISHIBAI_STYLE.inkColor}
        >
          PANEL #{String(beat.beat_id).padStart(2, '0')}
        </text>
      </svg>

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
        jpSfx={beat.jp_sfx || 'バン!'}
        jpSfxTop={425}
      />
    </AbsoluteFill>
  );
};

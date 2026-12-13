import React from 'react';
import { AbsoluteFill, Composition, Sequence, useVideoConfig } from 'remotion';
import { BeatPlan, LockedVideoPlan, VideoSpecV2 } from './types';
import { DEFAULT_PLAN } from './defaultPlan';
import { resolveThemeTokens } from './styles/ThemeRegistry';
import { ComposableBeatScene } from './scene/ComposableBeatScene';
import { CharacterHookCard } from './shot_cards/CharacterHookCard';
import { SlashRevealCard } from './shot_cards/SlashRevealCard';
import { ManhwaWhipCard } from './shot_cards/ManhwaWhipCard';
import { PhysicsDropCard } from './shot_cards/PhysicsDropCard';
import { ExplainerDiagramCard } from './shot_cards/ExplainerDiagramCard';
import { SplitMangaPanelCard } from './shot_cards/SplitMangaPanelCard';
import { KaigaV3Composition } from './v3/KaigaV3Composition';
import { ThumbnailCanvas } from './v3/ThumbnailCanvas';
import { CarouselCanvas } from './v3/CarouselCanvas';
import { DEFAULT_SPEC_V3 } from './v3/defaultSpecV3';
import { VideoSpecV3 } from './v3/types_v3';

const SHOT_COMPONENTS: Record<BeatPlan['shot_card'], React.FC<any>> = {
  CharacterHookCard,
  SlashRevealCard,
  ManhwaWhipCard,
  PhysicsDropCard,
  ExplainerDiagramCard,
  SplitMangaPanelCard,
};

export const KineticMangaComposition: React.FC<Record<string, unknown>> = (rawProps) => {
  const { width, height } = useVideoConfig();

  // Seamless dispatch: VideoSpecV2 ("2.0") uses composable style-agnostic renderer; v1 stays compatible
  if ((rawProps as any)?.version === '2.0') {
    const spec = rawProps as unknown as VideoSpecV2;
    const theme = resolveThemeTokens(spec.theme);
    return (
      <AbsoluteFill style={{ backgroundColor: theme.bg_primary }}>
        {(spec.beats || []).map((beat) => {
          const duration = Math.max(1, beat.end_frame - beat.start_frame);
          return (
            <Sequence key={beat.beat_id} from={beat.start_frame} durationInFrames={duration}>
              <ComposableBeatScene
                beat={beat}
                persona={spec.character}
                theme={theme}
                planTitle={spec.title}
                width={width}
                height={height}
              />
            </Sequence>
          );
        })}
      </AbsoluteFill>
    );
  }

  const plan = rawProps as unknown as LockedVideoPlan;
  return (
    <AbsoluteFill style={{ backgroundColor: '#F6F3EB' }}>
      {(plan.beats || []).map((beat) => {
        const Card = SHOT_COMPONENTS[beat.shot_card] || ManhwaWhipCard;
        const duration = Math.max(1, beat.end_frame - beat.start_frame);
        return (
          <Sequence
            key={beat.beat_id}
            from={beat.start_frame}
            durationInFrames={duration}
          >
            <Card
              beat={beat}
              character={plan.character}
              accentHex={plan.accent_hex}
              planTitle={plan.title}
              width={width}
              height={height}
            />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="KineticMangaShort"
        component={KineticMangaComposition}
        durationInFrames={DEFAULT_PLAN.total_frames}
        fps={DEFAULT_PLAN.fps}
        width={DEFAULT_PLAN.width}
        height={DEFAULT_PLAN.height}
        defaultProps={DEFAULT_PLAN as unknown as Record<string, unknown>}
        calculateMetadata={({ props }) => {
          const p = props as unknown as LockedVideoPlan;
          return {
            durationInFrames: Math.max(1, p.total_frames || 360),
            fps: p.fps || 24,
            width: p.width || 1080,
            height: p.height || 1920,
          };
        }}
      />
      <Composition
        id="KaigaV3Landscape"
        component={KaigaV3Composition}
        durationInFrames={DEFAULT_SPEC_V3.total_frames}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={DEFAULT_SPEC_V3 as unknown as Record<string, unknown>}
        calculateMetadata={({ props }) => {
          const s = props as unknown as VideoSpecV3;
          return {
            durationInFrames: Math.max(1, s.total_frames || 150),
            fps: s.fps || 30,
            width: s.width || 1920,
            height: s.height || 1080,
          };
        }}
      />
      <Composition
        id="KaigaV3VerticalShort"
        component={KaigaV3Composition}
        durationInFrames={DEFAULT_SPEC_V3.total_frames}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ ...DEFAULT_SPEC_V3, aspect: '9:16', width: 1080, height: 1920 } as unknown as Record<string, unknown>}
        calculateMetadata={({ props }) => {
          const s = props as unknown as VideoSpecV3;
          return {
            durationInFrames: Math.max(1, s.total_frames || 150),
            fps: s.fps || 30,
            width: 1080,
            height: 1920,
          };
        }}
      />
      <Composition
        id="KaigaV3Thumbnail"
        component={ThumbnailCanvas}
        durationInFrames={3}
        fps={1}
        width={1280}
        height={720}
        defaultProps={DEFAULT_SPEC_V3 as unknown as Record<string, unknown>}
      />
      <Composition
        id="KaigaV3CarouselSlide"
        component={CarouselCanvas}
        durationInFrames={Math.max(1, DEFAULT_SPEC_V3.carousel_slides.length)}
        fps={1}
        width={1080}
        height={1350}
        defaultProps={DEFAULT_SPEC_V3 as unknown as Record<string, unknown>}
        calculateMetadata={({ props }) => {
          const s = props as unknown as VideoSpecV3;
          return {
            durationInFrames: Math.max(1, s.carousel_slides?.length || 1),
            fps: 1,
            width: 1080,
            height: 1350,
          };
        }}
      />
    </>
  );
};

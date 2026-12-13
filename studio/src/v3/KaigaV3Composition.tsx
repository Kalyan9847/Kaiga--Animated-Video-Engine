import React from 'react';
import { AbsoluteFill, Sequence, useCurrentFrame, useVideoConfig } from 'remotion';
import { SceneBeatV3, VideoSpecV3 } from './types_v3';
import { PaperSurface } from './shared/PaperSurface';
import { MangaNarratorStamp } from './shared/MangaNarratorStamp';
import { getSafeStageRect } from './shared/LayoutSafeZones';
import { useProsodySample } from './shared/ProsodyHooks';
import { KaigaCaptionLayer } from './overlays/KaigaCaptionLayer';
import { KamishibaiThesisScene } from './scenes/KamishibaiThesisScene';
import { MangaMultiPanelScene } from './scenes/MangaMultiPanelScene';
import { PapercraftChartScene } from './scenes/PapercraftChartScene';
import { PaperArchitectureScene } from './scenes/PaperArchitectureScene';
import { PapercraftStressTestScene } from './scenes/PapercraftStressTestScene';
import { OrigamiGeoMapScene } from './scenes/OrigamiGeoMapScene';
import { ArchivalExcerptScene } from './scenes/ArchivalExcerptScene';
import { InkCodeTerminalScene } from './scenes/InkCodeTerminalScene';
import { Shadowbox3DDioramaScene } from './scenes/Shadowbox3DDioramaScene';
import { PlayableBridgeCTAScene } from './scenes/PlayableBridgeCTAScene';

const BeatDispatcher: React.FC<{
  beat: SceneBeatV3;
  spec: VideoSpecV3;
  width: number;
  height: number;
}> = ({ beat, spec, width, height }) => {
  const localFrame = useCurrentFrame();
  const absFrame = beat.start_frame + localFrame;
  const prosody = useProsodySample(spec.prosody_curve, absFrame, spec.fps || 30);

  const isVertical = height > width;
  const showCaptions = isVertical || Boolean(spec.show_captions_16x9);
  const safe = getSafeStageRect(width, height, spec.brand_kit, showCaptions);

  const series = spec.data_series?.find((s) => s.series_id === beat.data_series_id);
  const sim = spec.simulations?.find((m) => m.sim_id === beat.sim_id) || spec.simulations?.[0];
  const citation =
    (series && spec.provenance_ledger?.find((p) => p.source_id === series.provenance_id)) ||
    (beat.scene_kind === 'papercraft_stress_test' &&
      sim &&
      spec.provenance_ledger?.find((p) => p.source_id === sim.provenance_ids?.[0])) ||
    (beat.scene_kind === 'origami_geo_map' &&
      spec.provenance_ledger?.find((p) => p.source_type === 'natural_earth')) ||
    null;

  const renderScene = () => {
    switch (beat.scene_kind) {
      case 'kamishibai_thesis':
        return <KamishibaiThesisScene beat={beat} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      case 'manga_multi_panel':
        return <MangaMultiPanelScene beat={beat} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      case 'papercraft_chart':
        return <PapercraftChartScene beat={beat} series={series} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      case 'paper_architecture':
        return <PaperArchitectureScene beat={beat} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      case 'papercraft_stress_test':
        return <PapercraftStressTestScene beat={beat} sim={sim} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      case 'origami_geo_map':
        return (
          <OrigamiGeoMapScene
            beat={beat}
            brand={spec.brand_kit}
            prosody={prosody}
            safe={safe}
            geoCountries={spec.geo_countries}
          />
        );
      case 'archival_excerpt':
        return <ArchivalExcerptScene beat={beat} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      case 'ink_code_terminal':
        return <InkCodeTerminalScene beat={beat} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      case 'shadowbox_3d_diorama':
        return <Shadowbox3DDioramaScene beat={beat} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      case 'playable_bridge_cta':
        return <PlayableBridgeCTAScene beat={beat} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
      default:
        return <KamishibaiThesisScene beat={beat} brand={spec.brand_kit} prosody={prosody} safe={safe} />;
    }
  };

  return (
    <PaperSurface
      brand={spec.brand_kit}
      beat={beat}
      prosody={prosody}
      width={width}
      height={height}
      citation={citation}
    >
      {renderScene()}
      <MangaNarratorStamp brand={spec.brand_kit} beat={beat} prosody={prosody} width={width} height={height} />
      <KaigaCaptionLayer
        beat={beat}
        brand={spec.brand_kit}
        prosody={prosody}
        width={width}
        height={height}
        forceShow={showCaptions}
      />
    </PaperSurface>
  );
};

export const KaigaV3Composition: React.FC<Record<string, unknown>> = (rawProps) => {
  const { width, height } = useVideoConfig();
  const spec = rawProps as unknown as VideoSpecV3;
  const pal = spec.brand_kit?.palette;

  return (
    <AbsoluteFill style={{ backgroundColor: pal?.paper_bg || '#F6F3EB' }}>
      {(spec.beats || []).map((beat) => {
        const dur = Math.max(1, beat.end_frame - beat.start_frame);
        return (
          <Sequence key={beat.beat_id} from={beat.start_frame} durationInFrames={dur}>
            <BeatDispatcher beat={beat} spec={spec} width={width} height={height} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

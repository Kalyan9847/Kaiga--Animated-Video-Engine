import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { ExternalLink, Sliders } from 'lucide-react';
import { BrandKitV3, SceneBeatV3 } from '../types_v3';
import { SafeStageRect } from '../shared/LayoutSafeZones';
import { ProsodySample } from '../shared/ProsodyHooks';

interface SceneProps {
  beat: SceneBeatV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  safe: SafeStageRect;
}

/**
 * Scene 10: PlayableBridgeCTAScene
 * Signature Playable Episode CTA converting viewers to the free interactive HTML simulator,
 * long-form essay (on Shorts), or B2B brand magnet.
 */
export const PlayableBridgeCTAScene: React.FC<SceneProps> = ({ beat, brand, prosody, safe }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;

  const spr = spring({ frame, fps, config: { damping: 14, stiffness: 145 } });
  const headline = String(beat.payload?.headline || brand.lead_magnet_label || 'TEST YOUR OWN NUMBERS LIVE').toUpperCase();
  const sub = String(beat.payload?.subline || 'Link in the description — run the interactive Kaiga Stress-Test Simulator yourself.');
  const badge = String(beat.payload?.badge || 'PLAYABLE EPISODE');

  return (
    <div
      style={{
        position: 'absolute',
        top: safe.top,
        left: safe.left,
        width: safe.contentW,
        height: safe.contentH,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <div
        style={{
          width: safe.isVertical ? '100%' : '84%',
          backgroundColor: pal.paper_rim,
          border: `5px solid ${pal.ink_hex}`,
          boxShadow: `14px 16px 0 ${pal.accent_primary}`,
          borderRadius: 12,
          padding: safe.isVertical ? '30px 24px' : '42px 48px',
          transform: `scale(${0.88 + 0.12 * spr + prosody.emphasisPulse * 0.03})`,
          textAlign: 'center',
        }}
      >
        <div style={{ display: 'inline-flex', alignItems: 'center', gap: 10, backgroundColor: pal.ink_hex, color: pal.paper_rim, padding: '8px 18px', fontFamily: brand.font_mono, fontSize: 16, fontWeight: 900, marginBottom: 20 }}>
          <Sliders size={20} color={pal.accent_primary} />
          <span>{badge}</span>
        </div>

        <div style={{ fontFamily: brand.font_display, fontSize: safe.isVertical ? 44 : 56, fontWeight: 900, lineHeight: 1.08, color: pal.ink_hex }}>
          {headline}
        </div>

        <div style={{ marginTop: 16, fontSize: safe.isVertical ? 24 : 26, fontWeight: 600, color: pal.ink_hex, opacity: 0.85 }}>
          {sub}
        </div>

        <div
          style={{
            marginTop: 28,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 12,
            backgroundColor: pal.accent_primary,
            color: pal.paper_rim,
            border: `4px solid ${pal.ink_hex}`,
            boxShadow: `6px 6px 0 ${pal.ink_hex}`,
            padding: '14px 28px',
            borderRadius: 8,
            fontFamily: brand.font_display,
            fontSize: safe.isVertical ? 26 : 30,
            fontWeight: 900,
          }}
        >
          <span>OPEN INTERACTIVE SANDBOX</span>
          <ExternalLink size={26} />
        </div>
      </div>
    </div>
  );
};

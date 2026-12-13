import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { FileText } from 'lucide-react';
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
 * Scene 7: ArchivalExcerptScene
 * Zero-screenshot copyright-safe archival paper slip rendering public-domain SEC filing
 * quotes or arXiv abstracts with an animated crimson brush-marker highlight sweep.
 */
export const ArchivalExcerptScene: React.FC<SceneProps> = ({ beat, brand, prosody, safe }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;
  const dur = Math.max(1, beat.end_frame - beat.start_frame);

  const docTitle = String(beat.payload?.doc_title || 'PUBLIC RECORD FILING').toUpperCase();
  const docRef = String(beat.payload?.doc_ref || 'FORM 10-K · PUBLIC DOMAIN');
  const excerpt = String(
    beat.payload?.excerpt || 'Primary source record verified and cited directly from public filings.',
  );
  const highlightPhrase = String(beat.payload?.highlight_phrase || beat.impact_word || '');

  const spr = spring({ frame, fps, config: { damping: 14, stiffness: 140 } });
  const highlightProgress = interpolate(frame, [10, Math.min(44, dur * 0.7)], [0, 1], { extrapolateRight: 'clamp' });

  // Split excerpt around highlightPhrase so the highlight animates smoothly behind the exact clause
  let pre = excerpt;
  let mid = '';
  let post = '';
  if (highlightPhrase) {
    const idx = excerpt.toLowerCase().indexOf(highlightPhrase.toLowerCase());
    if (idx >= 0) {
      pre = excerpt.slice(0, idx);
      mid = excerpt.slice(idx, idx + highlightPhrase.length);
      post = excerpt.slice(idx + highlightPhrase.length);
    }
  }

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
          width: safe.isVertical ? '100%' : '86%',
          backgroundColor: pal.paper_rim,
          border: `5px solid ${pal.ink_hex}`,
          boxShadow: `14px 16px 0 ${pal.cardboard_edge}`,
          borderRadius: 6,
          padding: safe.isVertical ? '28px 24px' : '40px 52px',
          transform: `translateY(${(1 - spr) * 32}px) rotate(${-0.6 + prosody.emphasisPulse * 0.4}deg)`,
          position: 'relative',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: `3px solid ${pal.ink_hex}`, paddingBottom: 14, marginBottom: 24 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <FileText size={30} color={pal.accent_primary} strokeWidth={2.5} />
            <span style={{ fontFamily: brand.font_display, fontSize: safe.isVertical ? 26 : 32, fontWeight: 900 }}>
              {docTitle}
            </span>
          </div>
          <span style={{ fontFamily: brand.font_mono, fontSize: 15, fontWeight: 800, backgroundColor: pal.paper_secondary, padding: '4px 12px', border: `2px solid ${pal.ink_hex}` }}>
            {docRef}
          </span>
        </div>

        <div
          style={{
            fontFamily: '"Georgia", serif',
            fontSize: safe.isVertical ? 32 : 38,
            lineHeight: 1.5,
            fontWeight: 600,
            color: pal.ink_hex,
          }}
        >
          “{pre}
          {mid && (
            <span
              style={{
                background: `linear-gradient(90deg, rgba(255,0,60,0.28) ${highlightProgress * 100}%, transparent ${highlightProgress * 100}%)`,
                borderBottom: `4px solid ${pal.accent_primary}`,
                padding: '0 4px',
                fontWeight: 900,
              }}
            >
              {mid}
            </span>
          )}
          {post}”
        </div>
      </div>
    </div>
  );
};

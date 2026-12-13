import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { CarouselSlideSpecV3, VideoSpecV3 } from './types_v3';

/**
 * 1080x1350 Portrait Business-Manga Carousel Slide Renderer for LinkedIn / X PDF exports.
 */
export const CarouselCanvas: React.FC<Record<string, unknown>> = (rawProps) => {
  const frame = useCurrentFrame();
  const spec = rawProps as unknown as VideoSpecV3;
  const brand = spec.brand_kit;
  const pal = brand.palette;

  const slides: CarouselSlideSpecV3[] = spec.carousel_slides?.length
    ? spec.carousel_slides
    : [
        {
          slide_num: 1,
          kicker: 'KAIGA BRIEFING',
          headline: spec.title,
          body: spec.narrative_spine || spec.topic,
          stat_callout: 'SWIPE FOR SYSTEM BREAKDOWN →',
        },
      ];
  const slide = slides[Math.min(slides.length - 1, Math.max(0, frame))];
  const pts = slide.series_points || [];
  const maxV = pts.length ? Math.max(1, ...pts) : 1;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: pal.paper_bg,
        color: pal.ink_hex,
        fontFamily: brand.font_body,
        padding: 46,
      }}
    >
      <div
        style={{
          width: '100%',
          height: '100%',
          backgroundColor: pal.paper_rim,
          border: `6px solid ${pal.ink_hex}`,
          boxShadow: `14px 16px 0 ${pal.cardboard_edge}`,
          borderRadius: 12,
          padding: 48,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ backgroundColor: pal.accent_primary, color: pal.paper_rim, border: `3px solid ${pal.ink_hex}`, padding: '6px 16px', fontFamily: brand.font_mono, fontSize: 20, fontWeight: 900 }}>
            {slide.kicker}
          </span>
          <span style={{ fontFamily: brand.font_mono, fontSize: 22, fontWeight: 900 }}>
            {String(slide.slide_num).padStart(2, '0')} / {String(slides.length).padStart(2, '0')}
          </span>
        </div>

        <div>
          <div style={{ fontFamily: brand.font_display, fontSize: 64, fontWeight: 900, lineHeight: 1.06 }}>
            {slide.headline}
          </div>
          <div style={{ marginTop: 26, fontSize: 34, lineHeight: 1.45, fontWeight: 600, opacity: 0.9 }}>
            {slide.body}
          </div>

          {pts.length >= 2 && (
            <svg width="880" height="240" viewBox="0 0 880 240" style={{ marginTop: 30, backgroundColor: pal.paper_secondary, border: `3px solid ${pal.ink_hex}`, borderRadius: 8 }}>
              <line x1="40" y1="215" x2="840" y2="215" stroke={pal.ink_hex} strokeWidth="3" />
              {pts.map((v, i) => {
                const slot = 780 / Math.max(1, pts.length);
                const bw = Math.max(28, Math.min(120, slot * 0.68));
                const bx = 50 + i * slot + (slot - bw) / 2;
                const bh = Math.max(24, (v / maxV) * 175);
                return (
                  <rect
                    key={i}
                    x={bx}
                    y={215 - bh}
                    width={bw}
                    height={bh}
                    rx="4"
                    fill={i === pts.length - 1 ? pal.accent_primary : pal.accent_secondary}
                    stroke={pal.ink_hex}
                    strokeWidth="3"
                  />
                );
              })}
            </svg>
          )}

          {slide.diagram_nodes && slide.diagram_nodes.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, marginTop: 28 }}>
              {slide.diagram_nodes.map((node, idx) => (
                <div
                  key={idx}
                  style={{
                    backgroundColor: pal.paper_secondary,
                    border: `3px solid ${pal.ink_hex}`,
                    boxShadow: `4px 4px 0 ${pal.cardboard_edge}`,
                    padding: '12px 20px',
                    fontFamily: brand.font_mono,
                    fontSize: 22,
                    fontWeight: 900,
                  }}
                >
                  {idx + 1}. {node}
                </div>
              ))}
            </div>
          )}
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: `4px solid ${pal.ink_hex}`, paddingTop: 22 }}>
          <span style={{ fontFamily: brand.font_display, fontSize: 28, fontWeight: 900, color: pal.accent_primary }}>
            {slide.stat_callout || brand.lead_magnet_label}
          </span>
          <span style={{ fontFamily: brand.font_mono, fontSize: 20, fontWeight: 900 }}>{brand.logo_text}</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};

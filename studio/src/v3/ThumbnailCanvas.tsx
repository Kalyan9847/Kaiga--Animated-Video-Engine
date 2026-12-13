import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { ThumbnailVariantSpecV3, VideoSpecV3 } from './types_v3';

/**
 * Renders 3 distinct A/B-testable High-CTR 1280x720 Neo-Kamishibai Papercraft Thumbnails:
 *   Frame 0 -> Variant A (Data Cliff Curve + Bold 3-Word Stamp)
 *   Frame 1 -> Variant B (Split Manga Diagonal Panel Contrast)
 *   Frame 2 -> Variant C (Blueprint / Node Anomaly Spotlight)
 */
export const ThumbnailCanvas: React.FC<Record<string, unknown>> = (rawProps) => {
  const frame = useCurrentFrame();
  const spec = rawProps as unknown as VideoSpecV3;
  const pal = spec.brand_kit.palette;
  const brand = spec.brand_kit;
  const variants: ThumbnailVariantSpecV3[] = spec.thumbnails?.length
    ? spec.thumbnails
    : [
        { variant_id: 'A_data_cliff', headline: spec.title, sub_label: 'EVIDENCE', jp_stamp: '衝撃!', series_points: [18, 32, 65, 140] },
        { variant_id: 'B_panel_split', headline: spec.title, left_metric: 'BEFORE', right_metric: 'AFTER', jp_stamp: '警告!' },
        { variant_id: 'C_blueprint_anomaly', headline: spec.title, sub_label: 'INTERACTIVE MODEL', jp_stamp: '危険!' },
      ];

  const v = variants[Math.min(variants.length - 1, Math.max(0, frame))];
  const pts = v.series_points?.length ? v.series_points : [16, 24, 48, 92, 185];
  const maxV = Math.max(1, ...pts);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: pal.paper_bg,
        color: pal.ink_hex,
        fontFamily: brand.font_display,
        border: `10px solid ${pal.ink_hex}`,
        overflow: 'hidden',
      }}
    >
      <svg width="0" height="0" style={{ position: 'absolute' }}>
        <defs>
          <pattern id="thumb-halftone" width="14" height="14" patternUnits="userSpaceOnUse">
            <circle cx="4" cy="4" r="2.2" fill={pal.ink_hex} opacity="0.13" />
          </pattern>
        </defs>
      </svg>

      {/* Halftone background wash */}
      <svg width="1280" height="720" style={{ position: 'absolute', inset: 0 }}>
        <rect width="1280" height="720" fill="url(#thumb-halftone)" />
        {/* Peripheral Speed Lines */}
        {Array.from({ length: 24 }).map((_, i) => {
          const a = (i / 24) * Math.PI * 2;
          return (
            <line
              key={i}
              x1={640 + Math.cos(a) * 380}
              y1={360 + Math.sin(a) * 240}
              x2={640 + Math.cos(a) * 840}
              y2={360 + Math.sin(a) * 840}
              stroke={i % 4 === 0 ? pal.accent_primary : pal.ink_hex}
              strokeWidth={i % 4 === 0 ? 5 : 2.5}
              opacity="0.22"
            />
          );
        })}
      </svg>

      {v.variant_id === 'B_panel_split' ? (
        <div style={{ position: 'absolute', inset: 36, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 26 }}>
          <div style={{ backgroundColor: pal.paper_rim, border: `6px solid ${pal.ink_hex}`, boxShadow: `10px 12px 0 ${pal.cardboard_edge}`, borderRadius: 12, padding: 36, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
            <div style={{ fontFamily: brand.font_mono, fontSize: 24, fontWeight: 900, color: pal.accent_secondary }}>ILLUSION</div>
            <div style={{ fontSize: 76, fontWeight: 900, lineHeight: 1.05, marginTop: 14 }}>{v.left_metric || '+80%'}</div>
          </div>
          <div style={{ backgroundColor: pal.ink_hex, color: pal.paper_rim, border: `6px solid ${pal.ink_hex}`, boxShadow: `10px 12px 0 ${pal.accent_primary}`, borderRadius: 12, padding: 36, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
            <div style={{ fontFamily: brand.font_mono, fontSize: 24, fontWeight: 900, color: pal.accent_primary }}>REALITY</div>
            <div style={{ fontSize: 76, fontWeight: 900, lineHeight: 1.05, color: pal.accent_primary, marginTop: 14 }}>{v.right_metric || 'BREAK'}</div>
          </div>
          <div style={{ position: 'absolute', bottom: 26, left: '50%', transform: 'translateX(-50%)', backgroundColor: pal.paper_rim, border: `5px solid ${pal.ink_hex}`, padding: '10px 30px', fontSize: 42, fontWeight: 900, whiteSpace: 'nowrap' }}>
            {v.headline}
          </div>
        </div>
      ) : v.variant_id === 'C_blueprint_anomaly' ? (
        <div style={{ position: 'absolute', inset: 40, display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 36 }}>
          <div style={{ flex: 1.1, backgroundColor: pal.paper_rim, border: `6px solid ${pal.ink_hex}`, boxShadow: `12px 14px 0 ${pal.cardboard_edge}`, padding: '36px 38px', borderRadius: 12 }}>
            {v.sub_label && <div style={{ backgroundColor: pal.ink_hex, color: pal.paper_rim, display: 'inline-block', padding: '6px 14px', fontFamily: brand.font_mono, fontSize: 20, fontWeight: 900, marginBottom: 16 }}>{v.sub_label}</div>}
            <div style={{ fontSize: 74, fontWeight: 900, lineHeight: 1.02 }}>{v.headline}</div>
          </div>
          <svg width="460" height="440" viewBox="0 0 460 440">
            <rect x="20" y="30" width="160" height="100" rx="10" fill={pal.paper_rim} stroke={pal.ink_hex} strokeWidth="6" />
            <rect x="260" y="30" width="170" height="100" rx="10" fill={pal.paper_rim} stroke={pal.ink_hex} strokeWidth="6" />
            <rect x="130" y="250" width="210" height="120" rx="10" fill={pal.accent_primary} stroke={pal.ink_hex} strokeWidth="6" />
            <line x1="100" y1="130" x2="210" y2="250" stroke={pal.ink_hex} strokeWidth="8" />
            <line x1="340" y1="130" x2="255" y2="250" stroke={pal.ink_hex} strokeWidth="8" />
            <text x="100" y="90" textAnchor="middle" fontSize="26" fontWeight="900" fill={pal.ink_hex}>INPUT</text>
            <text x="345" y="90" textAnchor="middle" fontSize="26" fontWeight="900" fill={pal.ink_hex}>SCALE</text>
            <text x="235" y="322" textAnchor="middle" fontSize="34" fontWeight="900" fill={pal.paper_rim}>FAIL POINT</text>
          </svg>
        </div>
      ) : (
        <div style={{ position: 'absolute', inset: 40, display: 'flex', alignItems: 'center', gap: 32 }}>
          <div style={{ flex: 1.15, backgroundColor: pal.paper_rim, border: `6px solid ${pal.ink_hex}`, boxShadow: `12px 14px 0 ${pal.accent_primary}`, padding: '38px 40px', borderRadius: 12 }}>
            {v.sub_label && <div style={{ color: pal.accent_primary, fontFamily: brand.font_mono, fontSize: 22, fontWeight: 900, marginBottom: 12 }}>{v.sub_label}</div>}
            <div style={{ fontSize: 78, fontWeight: 900, lineHeight: 1.02 }}>{v.headline}</div>
          </div>
          <svg width="460" height="460" viewBox="0 0 460 460" style={{ backgroundColor: pal.paper_secondary, border: `6px solid ${pal.ink_hex}`, borderRadius: 12 }}>
            <line x1="28" y1="410" x2="432" y2="410" stroke={pal.ink_hex} strokeWidth="4" />
            {pts.map((val, idx) => {
              const slot = 384 / Math.max(1, pts.length);
              const bw = Math.max(20, Math.min(68, slot * 0.72));
              const bx = 38 + idx * slot + (slot - bw) / 2;
              const bh = Math.max(26, (val / maxV) * 320);
              const by = 410 - bh;
              const hot = idx === pts.length - 1;
              return (
                <rect
                  key={idx}
                  x={bx}
                  y={by}
                  width={bw}
                  height={bh}
                  rx="6"
                  fill={hot ? pal.accent_primary : pal.accent_secondary}
                  stroke={pal.ink_hex}
                  strokeWidth="4"
                />
              );
            })}
          </svg>
        </div>
      )}

      {/* Corner JP Manga Stamp */}
      {v.jp_stamp && (
        <div
          style={{
            position: 'absolute',
            top: 22,
            right: 28,
            transform: 'rotate(-6deg)',
            backgroundColor: pal.paper_rim,
            border: `4px solid ${pal.ink_hex}`,
            boxShadow: `6px 6px 0 ${pal.accent_primary}`,
            padding: '4px 16px',
            borderRadius: 6,
            fontFamily: brand.font_jp_sfx,
            fontSize: 44,
            fontWeight: 900,
            color: pal.accent_primary,
            lineHeight: 1.05,
          }}
        >
          {v.jp_stamp}
        </div>
      )}
    </AbsoluteFill>
  );
};

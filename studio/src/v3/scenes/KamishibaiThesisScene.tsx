import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { BrandKitV3, SceneBeatV3 } from '../types_v3';
import { SafeStageRect } from '../shared/LayoutSafeZones';
import { buildInkBrushPath, onTwosFrame, ProsodySample } from '../shared/ProsodyHooks';

interface SceneProps {
  beat: SceneBeatV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  safe: SafeStageRect;
}

/**
 * Scene 1: KamishibaiThesisScene
 * Bold layered cut-paper thesis splash with hand-inked crimson brush underline,
 * contrasting stat cards, and prosody-timed kinetic stamp reveals.
 */
export const KamishibaiThesisScene: React.FC<SceneProps> = ({ beat, brand, prosody, safe }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;
  const qFrame = onTwosFrame(frame, fps);

  const kicker = String(beat.payload?.kicker || beat.role || 'THE THESIS').toUpperCase();
  const headline = String(beat.payload?.headline || beat.impact_word || 'SYSTEMS BREAK').toUpperCase();
  const subline = String(beat.payload?.subline || '');
  const heroMetric = String(beat.payload?.hero_metric || '');
  const metricLabel = String(beat.payload?.metric_label || '');
  const tags: string[] = Array.isArray(beat.payload?.tags) ? beat.payload.tags : [];

  const cardSpr = spring({ frame, fps, config: { damping: 14, stiffness: 135, mass: 0.7 } });
  const statSpr = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 12, stiffness: 150 } });
  const underlineW = Math.min(1, Math.max(0, (frame - 10) / 14));

  const brushPts: [number, number][] = [
    [0, 14],
    [160 * underlineW, 8 + Math.sin(qFrame * 0.15) * 1.5],
    [340 * underlineW, 14],
    [520 * underlineW, 9],
  ];
  const brushPath = underlineW > 0.05 ? buildInkBrushPath(brushPts, 11, 0.5) : '';

  return (
    <div
      style={{
        position: 'absolute',
        top: safe.top,
        left: safe.left,
        width: safe.contentW,
        height: safe.contentH,
        display: 'flex',
        flexDirection: safe.isVertical ? 'column' : 'row',
        alignItems: 'center',
        justifyContent: 'center',
        gap: safe.isVertical ? 28 : 42,
      }}
    >
      {/* Main Layered Cut-Paper Thesis Card */}
      <div
        style={{
          flex: safe.isVertical ? 'none' : 1.35,
          width: safe.isVertical ? '100%' : 'auto',
          backgroundColor: pal.paper_rim,
          border: `5px solid ${pal.ink_hex}`,
          boxShadow: `12px 14px 0 ${pal.cardboard_edge}`,
          borderRadius: 10,
          padding: safe.isVertical ? '32px 28px' : '42px 48px',
          transform: `translateY(${(1 - cardSpr) * 38}px) rotate(${-0.8 + prosody.emphasisPulse * 0.7}deg)`,
          position: 'relative',
        }}
      >
        <div
          style={{
            display: 'inline-block',
            backgroundColor: pal.accent_primary,
            color: pal.paper_rim,
            fontFamily: brand.font_mono,
            fontSize: safe.isVertical ? 16 : 18,
            fontWeight: 900,
            padding: '5px 14px',
            border: `3px solid ${pal.ink_hex}`,
            marginBottom: 18,
            letterSpacing: 1.5,
          }}
        >
          {kicker}
        </div>

        <div
          style={{
            fontFamily: brand.font_display,
            fontSize: safe.isVertical ? 54 : 68,
            fontWeight: 900,
            lineHeight: 1.06,
            color: pal.ink_hex,
            letterSpacing: 0.5,
          }}
        >
          {headline}
        </div>

        {brushPath && (
          <svg width="540" height="26" viewBox="0 0 540 26" style={{ marginTop: 10, maxWidth: '100%' }}>
            <path d={brushPath} fill={pal.accent_primary} />
          </svg>
        )}

        {subline && (
          <div
            style={{
              marginTop: 18,
              fontSize: safe.isVertical ? 26 : 28,
              fontWeight: 600,
              lineHeight: 1.38,
              color: pal.ink_hex,
              opacity: 0.88,
            }}
          >
            {subline}
          </div>
        )}

        {tags.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 22 }}>
            {tags.slice(0, 3).map((t, idx) => {
              const tSpr = spring({ frame: Math.max(0, frame - 16 - idx * 6), fps, config: { damping: 14, stiffness: 160 } });
              return (
                <span
                  key={idx}
                  style={{
                    backgroundColor: pal.paper_secondary,
                    border: `2.5px solid ${pal.ink_hex}`,
                    padding: '6px 14px',
                    fontFamily: brand.font_mono,
                    fontSize: 16,
                    fontWeight: 800,
                    transform: `scale(${tSpr})`,
                  }}
                >
                  {t}
                </span>
              );
            })}
          </div>
        )}
      </div>

      {/* Hero Paper Stat Stamp Card (if present) */}
      {heroMetric && (
        <div
          style={{
            flex: safe.isVertical ? 'none' : 0.78,
            width: safe.isVertical ? '100%' : 'auto',
            backgroundColor: pal.paper_secondary,
            border: `5px solid ${pal.ink_hex}`,
            boxShadow: `10px 12px 0 ${pal.ink_hex}`,
            borderRadius: 10,
            padding: safe.isVertical ? '26px 28px' : '38px 34px',
            textAlign: 'center',
            transform: `scale(${0.84 + 0.16 * statSpr + prosody.emphasisPulse * 0.05}) rotate(${1.5}deg)`,
          }}
        >
          <div
            style={{
              fontFamily: brand.font_display,
              fontSize: safe.isVertical ? 76 : 92,
              fontWeight: 900,
              color: pal.accent_primary,
              lineHeight: 1.0,
              WebkitTextStroke: `2px ${pal.ink_hex}`,
            }}
          >
            {heroMetric}
          </div>
          {metricLabel && (
            <div
              style={{
                marginTop: 12,
                fontFamily: brand.font_mono,
                fontSize: safe.isVertical ? 20 : 22,
                fontWeight: 800,
                textTransform: 'uppercase',
                color: pal.ink_hex,
              }}
            >
              {metricLabel}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

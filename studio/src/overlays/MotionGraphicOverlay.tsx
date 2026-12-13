import React from 'react';
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { MotionGraphicPrimitive, ThemeTokens } from '../types';

interface MotionGraphicOverlayProps {
  graphic?: MotionGraphicPrimitive;
  theme: ThemeTokens;
  durationFrames: number;
}

/**
 * 8 accurate, theme-styled motion graphics primitives.
 * Fixes the ExplainerDiagramCard barPct bug (progress_meter now fills accurately to value/max_value!).
 */
export const MotionGraphicOverlay: React.FC<MotionGraphicOverlayProps> = ({
  graphic,
  theme,
  durationFrames,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!graphic || graphic.kind === 'none') return null;

  const spr = spring({ frame, fps, config: { damping: 14, stiffness: 130, mass: 0.75 } });
  const progress = interpolate(frame, [2, Math.max(8, Math.round(durationFrames * 0.62))], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });

  const cardStyle: React.CSSProperties = {
    position: 'absolute',
    top: 72,
    left: 56,
    right: 56,
    backgroundColor: theme.surface_hex,
    border: `${Math.max(2, Math.round(theme.outline_px))}px solid ${theme.ink_hex}`,
    boxShadow: `8px 8px 0px ${theme.ink_hex}`,
    borderRadius: 16,
    padding: '16px 22px',
    transform: `translateY(${(1 - spr) * -32}px) scale(${0.92 + 0.08 * spr})`,
    pointerEvents: 'none',
    color: theme.ink_hex,
    fontFamily: theme.font_body,
  };

  if (graphic.kind === 'progress_meter') {
    const maxV = graphic.max_value > 0 ? graphic.max_value : 100;
    const targetPct = Math.max(2, Math.min(100, (graphic.value / maxV) * 100));
    const displayVal = Math.round(graphic.value * progress);
    const barWidthPct = targetPct * progress;

    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        <div style={cardStyle}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 12 }}>
            <span style={{ fontFamily: theme.font_display, fontSize: 34, fontWeight: 900, letterSpacing: 1 }}>
              {graphic.title.toUpperCase()}
            </span>
            <span style={{ fontFamily: theme.font_display, fontSize: 52, fontWeight: 900, color: theme.accent_primary, lineHeight: 1 }}>
              {displayVal}
              {graphic.unit || '%'}
            </span>
          </div>
          <div
            style={{
              width: '100%',
              height: 24,
              backgroundColor: theme.bg_secondary,
              border: `3px solid ${theme.ink_hex}`,
              borderRadius: 10,
              overflow: 'hidden',
            }}
          >
            <div style={{ width: `${barWidthPct}%`, height: '100%', backgroundColor: theme.accent_primary, borderRadius: 6 }} />
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  if (graphic.kind === 'stat_counter') {
    const val = Math.round(graphic.value * progress);
    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        <div style={{ ...cardStyle, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <div style={{ fontFamily: theme.font_display, fontSize: 30, fontWeight: 800 }}>{graphic.title.toUpperCase()}</div>
            {graphic.subtitle && <div style={{ fontSize: 22, opacity: 0.78, marginTop: 4 }}>{graphic.subtitle}</div>}
          </div>
          <div style={{ fontFamily: theme.font_display, fontSize: 64, fontWeight: 900, color: theme.accent_primary }}>
            {val}
            {graphic.unit || ''}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  if (graphic.kind === 'split_compare') {
    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        <div style={{ ...cardStyle, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          <div style={{ padding: '14px 16px', borderRadius: 10, backgroundColor: theme.bg_secondary, border: `2px solid ${theme.ink_hex}` }}>
            <div style={{ fontSize: 24, fontWeight: 900, color: theme.accent_secondary }}>{graphic.left_label || 'BEFORE'}</div>
            <div style={{ fontSize: 26, fontWeight: 700, marginTop: 6 }}>{graphic.items?.[0] || graphic.title}</div>
          </div>
          <div style={{ padding: '14px 16px', borderRadius: 10, backgroundColor: theme.bg_secondary, border: `2px solid ${theme.accent_primary}` }}>
            <div style={{ fontSize: 24, fontWeight: 900, color: theme.accent_primary }}>{graphic.right_label || 'AFTER'}</div>
            <div style={{ fontSize: 26, fontWeight: 700, marginTop: 6 }}>{graphic.items?.[1] || graphic.subtitle || 'Fixed'}</div>
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  if (graphic.kind === 'timeline_bar') {
    const steps = graphic.items && graphic.items.length > 0 ? graphic.items : ['Wake Up', 'Wait 60-90m', 'Steady Energy'];
    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        <div style={cardStyle}>
          {graphic.title && <div style={{ fontFamily: theme.font_display, fontSize: 28, fontWeight: 900, marginBottom: 14 }}>{graphic.title.toUpperCase()}</div>}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', position: 'relative' }}>
            <div style={{ position: 'absolute', left: 16, right: 16, top: 14, height: 6, backgroundColor: theme.bg_secondary, borderRadius: 4 }}>
              <div style={{ width: `${progress * 100}%`, height: '100%', backgroundColor: theme.accent_primary, borderRadius: 4 }} />
            </div>
            {steps.slice(0, 4).map((st, idx) => {
              const active = progress >= idx / Math.max(1, steps.length - 1);
              return (
                <div key={idx} style={{ zIndex: 2, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
                  <div
                    style={{
                      width: 30,
                      height: 30,
                      borderRadius: '50%',
                      backgroundColor: active ? theme.accent_primary : theme.surface_hex,
                      border: `4px solid ${theme.ink_hex}`,
                    }}
                  />
                  <span style={{ fontSize: 22, fontWeight: 800, color: active ? theme.ink_hex : '#777' }}>{st}</span>
                </div>
              );
            })}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  if (graphic.kind === 'bullet_checklist' || graphic.kind === 'flow_arrow') {
    const rows = graphic.items?.length ? graphic.items : [graphic.title];
    return (
      <AbsoluteFill style={{ pointerEvents: 'none' }}>
        <div style={cardStyle}>
          <div style={{ fontFamily: theme.font_display, fontSize: 28, fontWeight: 900, marginBottom: 10 }}>{graphic.title.toUpperCase()}</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {rows.slice(0, 4).map((it, idx) => {
              const itemSpr = spring({ frame: Math.max(0, frame - idx * 6), fps, config: { damping: 14, stiffness: 140 } });
              return (
                <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: 12, opacity: itemSpr, transform: `translateX(${(1 - itemSpr) * 18}px)` }}>
                  <span style={{ width: 28, height: 28, borderRadius: 8, backgroundColor: theme.accent_primary, color: '#FFF', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontWeight: 900, fontSize: 18 }}>
                    {graphic.kind === 'flow_arrow' ? '→' : '✓'}
                  </span>
                  <span style={{ fontSize: 26, fontWeight: 700 }}>{it}</span>
                </div>
              );
            })}
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // callout_card / alert_banner
  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <div
        style={{
          ...cardStyle,
          borderColor: graphic.kind === 'alert_banner' ? theme.accent_primary : theme.ink_hex,
        }}
      >
        <div style={{ fontFamily: theme.font_display, fontSize: 32, fontWeight: 900, color: theme.accent_primary }}>
          {graphic.title.toUpperCase()}
        </div>
        {graphic.subtitle && <div style={{ fontSize: 26, fontWeight: 600, marginTop: 6 }}>{graphic.subtitle}</div>}
      </div>
    </AbsoluteFill>
  );
};

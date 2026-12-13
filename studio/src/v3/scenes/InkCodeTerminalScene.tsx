import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { Terminal } from 'lucide-react';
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
 * Scene 8: InkCodeTerminalScene
 * Archival cardstock code/trace terminal & latency waterfall for Tech / AI Systems episodes.
 */
export const InkCodeTerminalScene: React.FC<SceneProps> = ({ beat, brand, prosody, safe }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;

  const title = String(beat.payload?.title || beat.role).toUpperCase();
  const lines: Array<{ code: string; badge?: string; hot?: boolean }> =
    Array.isArray(beat.payload?.lines) && beat.payload.lines.length > 0
      ? beat.payload.lines.slice(0, 7)
      : [
          { code: 'const promptTokens = contextWindow * turns;', badge: 'O(N^2)' },
          { code: 'const cacheHit = 0.12; // uncached loop', badge: 'BOTTLENECK', hot: true },
          { code: 'return monthlyCostPerUser(promptTokens, cacheHit);', badge: 'MARGIN < 0', hot: true },
        ];

  return (
    <div
      style={{
        position: 'absolute',
        top: safe.top,
        left: safe.left,
        width: safe.contentW,
        height: safe.contentH,
        backgroundColor: pal.ink_hex,
        color: pal.paper_rim,
        border: `5px solid ${pal.ink_hex}`,
        boxShadow: `12px 14px 0 ${pal.cardboard_edge}`,
        borderRadius: 10,
        padding: safe.isVertical ? '24px 20px' : '28px 36px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: `2px solid rgba(255,255,255,0.2)`, paddingBottom: 14 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <Terminal size={28} color={pal.accent_primary} />
          <span style={{ fontFamily: brand.font_display, fontSize: safe.isVertical ? 28 : 34, fontWeight: 900 }}>
            {title}
          </span>
        </div>
        <span style={{ fontFamily: brand.font_mono, fontSize: 14, color: pal.accent_secondary }}>KAIGA // TRACE</span>
      </div>

      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 14 }}>
        {lines.map((ln, idx) => {
          const spr = spring({ frame: Math.max(0, frame - idx * 5), fps, config: { damping: 14, stiffness: 155 } });
          return (
            <div
              key={idx}
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: 14,
                backgroundColor: ln.hot ? 'rgba(255, 0, 60, 0.22)' : 'rgba(255, 255, 255, 0.06)',
                borderLeft: `6px solid ${ln.hot ? pal.accent_primary : pal.accent_secondary}`,
                padding: '14px 18px',
                borderRadius: 6,
                opacity: spr,
                transform: `translateX(${(1 - spr) * 28}px) scale(${ln.hot ? 1 + prosody.emphasisPulse * 0.02 : 1})`,
              }}
            >
              <code style={{ fontFamily: brand.font_mono, fontSize: safe.isVertical ? 20 : 24, fontWeight: 700, wordBreak: 'break-word' }}>
                {ln.code}
              </code>
              {ln.badge && (
                <span
                  style={{
                    backgroundColor: ln.hot ? pal.accent_primary : pal.paper_rim,
                    color: ln.hot ? pal.paper_rim : pal.ink_hex,
                    fontFamily: brand.font_mono,
                    fontSize: 14,
                    fontWeight: 900,
                    padding: '4px 10px',
                    borderRadius: 4,
                    flexShrink: 0,
                  }}
                >
                  {ln.badge}
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

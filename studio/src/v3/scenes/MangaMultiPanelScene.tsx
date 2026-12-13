import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { AlertTriangle, ArrowRight, CheckCircle2, Cpu, DollarSign, Layers, ShieldAlert, TrendingUp } from 'lucide-react';
import { BrandKitV3, SceneBeatV3 } from '../types_v3';
import { SafeStageRect } from '../shared/LayoutSafeZones';
import { ProsodySample } from '../shared/ProsodyHooks';

interface SceneProps {
  beat: SceneBeatV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  safe: SafeStageRect;
}

function pickPanelIcon(name: string, color: string, size = 38) {
  const k = (name || '').toLowerCase();
  if (k.includes('alert') || k.includes('risk') || k.includes('crash')) return <AlertTriangle size={size} color={color} strokeWidth={2.5} />;
  if (k.includes('shield') || k.includes('safe')) return <ShieldAlert size={size} color={color} strokeWidth={2.5} />;
  if (k.includes('money') || k.includes('cash') || k.includes('dollar')) return <DollarSign size={size} color={color} strokeWidth={2.5} />;
  if (k.includes('cpu') || k.includes('server') || k.includes('code')) return <Cpu size={size} color={color} strokeWidth={2.5} />;
  if (k.includes('check') || k.includes('fix') || k.includes('ok')) return <CheckCircle2 size={size} color={color} strokeWidth={2.5} />;
  if (k.includes('trend') || k.includes('growth')) return <TrendingUp size={size} color={color} strokeWidth={2.5} />;
  return <Layers size={size} color={color} strokeWidth={2.5} />;
}

/**
 * Scene 2: MangaMultiPanelScene
 * Signature Business-Manga sequential panel layout (Step 1 -> Step 2 -> Twist/Payoff).
 * Panels reveal dynamically synchronized with narration timing so movement never stalls.
 */
export const MangaMultiPanelScene: React.FC<SceneProps> = ({ beat, brand, prosody, safe }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;
  const dur = Math.max(1, beat.end_frame - beat.start_frame);

  const rawPanels: Array<{ step?: string; title: string; detail: string; metric?: string; icon?: string; highlight?: boolean }> =
    Array.isArray(beat.payload?.panels) && beat.payload.panels.length > 0
      ? beat.payload.panels
      : [
          { step: 'PANEL 01', title: beat.role, detail: beat.impact_word, icon: 'layers' },
          { step: 'PANEL 02', title: 'MECHANISM', detail: 'Sequential cause & effect', icon: 'trend', highlight: true },
        ];
  const panels = rawPanels.slice(0, 3);
  const stagger = Math.min(11, Math.max(4, Math.floor((dur * 0.45) / panels.length)));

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
        alignItems: 'stretch',
        justifyContent: 'center',
        gap: safe.isVertical ? 18 : 22,
      }}
    >
      {panels.map((p, idx) => {
        const triggerF = idx * stagger;
        const spr = spring({ frame: Math.max(0, frame - triggerF), fps, config: { damping: 14, stiffness: 155, mass: 0.7 } });
        const isActiveNow = frame >= triggerF && (idx === panels.length - 1 || frame < (idx + 1) * stagger);
        const isHot = Boolean(p.highlight) || isActiveNow;

        return (
          <React.Fragment key={idx}>
            <div
              style={{
                flex: 1,
                backgroundColor: isHot ? pal.paper_rim : pal.paper_secondary,
                border: `4.5px solid ${isHot ? pal.ink_hex : pal.ink_hex}`,
                boxShadow: isHot
                  ? `10px 12px 0 ${p.highlight ? pal.accent_primary : pal.cardboard_edge}`
                  : `6px 8px 0 ${pal.cardboard_edge}`,
                borderRadius: 8,
                padding: safe.isVertical ? '20px 22px' : '28px 26px',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                opacity: spr,
                transform: `translateY(${(1 - spr) * 32}px) scale(${isActiveNow ? 1 + prosody.emphasisPulse * 0.025 : 0.98})`,
                position: 'relative',
                overflow: 'hidden',
              }}
            >
              {/* Diagonal Corner Manga Index Tab */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span
                  style={{
                    backgroundColor: p.highlight ? pal.accent_primary : pal.ink_hex,
                    color: pal.paper_rim,
                    fontFamily: brand.font_mono,
                    fontSize: 14,
                    fontWeight: 900,
                    padding: '4px 10px',
                    letterSpacing: 1,
                  }}
                >
                  {p.step || `PANEL 0${idx + 1}`}
                </span>
                <div
                  style={{
                    width: 54,
                    height: 54,
                    borderRadius: 8,
                    backgroundColor: pal.paper_bg,
                    border: `3px solid ${pal.ink_hex}`,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                  }}
                >
                  {pickPanelIcon(p.icon || p.title, p.highlight ? pal.accent_primary : pal.ink_hex, 30)}
                </div>
              </div>

              <div style={{ marginTop: 14 }}>
                <div
                  style={{
                    fontFamily: brand.font_display,
                    fontSize: safe.isVertical ? 32 : 34,
                    fontWeight: 900,
                    lineHeight: 1.12,
                    color: pal.ink_hex,
                  }}
                >
                  {p.title}
                </div>
                <div
                  style={{
                    marginTop: 10,
                    fontSize: safe.isVertical ? 22 : 22,
                    fontWeight: 600,
                    lineHeight: 1.38,
                    color: pal.ink_hex,
                    opacity: 0.88,
                  }}
                >
                  {p.detail}
                </div>
              </div>

              {p.metric && (
                <div
                  style={{
                    marginTop: 16,
                    paddingTop: 12,
                    borderTop: `2.5px dashed ${pal.cardboard_edge}`,
                    fontFamily: brand.font_display,
                    fontSize: safe.isVertical ? 34 : 38,
                    fontWeight: 900,
                    color: p.highlight ? pal.accent_primary : pal.accent_secondary,
                  }}
                >
                  {p.metric}
                </div>
              )}
            </div>

            {!safe.isVertical && idx < panels.length - 1 && (
              <div style={{ display: 'flex', alignItems: 'center', opacity: spr }}>
                <ArrowRight size={30} color={pal.accent_primary} strokeWidth={3.2} />
              </div>
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
};

import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { Cloud, Database, Globe, Lock, Server, ShieldAlert, Wallet, Zap } from 'lucide-react';
import { BrandKitV3, SceneBeatV3 } from '../types_v3';
import { SafeStageRect } from '../shared/LayoutSafeZones';
import { ProsodySample } from '../shared/ProsodyHooks';

interface SceneProps {
  beat: SceneBeatV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  safe: SafeStageRect;
}

function archIcon(icon: string, color: string) {
  const k = (icon || '').toLowerCase();
  if (k.includes('db') || k.includes('data')) return <Database size={32} color={color} strokeWidth={2.5} />;
  if (k.includes('wallet') || k.includes('bank') || k.includes('pay')) return <Wallet size={32} color={color} strokeWidth={2.5} />;
  if (k.includes('lock') || k.includes('auth')) return <Lock size={32} color={color} strokeWidth={2.5} />;
  if (k.includes('cloud')) return <Cloud size={32} color={color} strokeWidth={2.5} />;
  if (k.includes('globe')) return <Globe size={32} color={color} strokeWidth={2.5} />;
  if (k.includes('alert') || k.includes('bottleneck')) return <ShieldAlert size={32} color={color} strokeWidth={2.5} />;
  if (k.includes('zap') || k.includes('fast')) return <Zap size={32} color={color} strokeWidth={2.5} />;
  return <Server size={32} color={color} strokeWidth={2.5} />;
}

/**
 * Scene 4: PaperArchitectureScene
 * Animated cut-paper node-edge topology with flowing paper-cut packets along Bezier curves
 * and pulsing bottleneck indicators timed to voice energy.
 */
export const PaperArchitectureScene: React.FC<SceneProps> = ({ beat, brand, prosody, safe }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;

  const title = String(beat.payload?.title || beat.role).toUpperCase();
  const nodes: Array<{ id: string; label: string; sub?: string; icon?: string; status?: 'normal' | 'bottleneck' | 'active' }> =
    Array.isArray(beat.payload?.nodes) && beat.payload.nodes.length >= 2
      ? beat.payload.nodes.slice(0, 5)
      : [
          { id: 'n1', label: 'CLIENT', sub: 'Request Stream', icon: 'globe', status: 'normal' },
          { id: 'n2', label: 'GATEWAY', sub: 'Auth + Queue', icon: 'lock', status: 'active' },
          { id: 'n3', label: 'LEDGER DB', sub: 'Contention Point', icon: 'db', status: 'bottleneck' },
        ];

  const svgW = safe.isVertical ? 880 : 1260;
  const svgH = safe.isVertical ? 760 : 520;
  const coords = nodes.map((_, i) => {
    const t = nodes.length === 1 ? 0.5 : i / (nodes.length - 1);
    if (safe.isVertical) {
      return { x: i % 2 === 0 ? svgW * 0.34 : svgW * 0.66, y: 120 + t * (svgH - 240) };
    }
    return { x: 155 + t * (svgW - 310), y: svgH * 0.5 + (i % 2 === 0 ? -38 : 42) };
  });

  return (
    <div
      style={{
        position: 'absolute',
        top: safe.top,
        left: safe.left,
        width: safe.contentW,
        height: safe.contentH,
        backgroundColor: pal.paper_rim,
        border: `5px solid ${pal.ink_hex}`,
        boxShadow: `12px 14px 0 ${pal.cardboard_edge}`,
        borderRadius: 10,
        padding: safe.isVertical ? '22px 20px' : '26px 34px',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ fontFamily: brand.font_display, fontSize: safe.isVertical ? 32 : 38, fontWeight: 900 }}>
          {title}
        </div>
        <div style={{ fontFamily: brand.font_mono, fontSize: 15, fontWeight: 800, backgroundColor: pal.paper_secondary, border: `2.5px solid ${pal.ink_hex}`, padding: '4px 12px' }}>
          LIVE SYSTEM TOPOLOGY
        </div>
      </div>

      <div style={{ flex: 1, position: 'relative', minHeight: 0 }}>
        <svg viewBox={`0 0 ${svgW} ${svgH}`} style={{ width: '100%', height: '100%' }}>
          {/* Connecting Hand-Inked Paths + Animated Flowing Packets */}
          {coords.slice(0, -1).map((c0, i) => {
            const c1 = coords[i + 1];
            const mx = (c0.x + c1.x) * 0.5;
            const my = (c0.y + c1.y) * 0.5 - (safe.isVertical ? 0 : 45);
            const pathD = `M ${c0.x} ${c0.y} Q ${mx} ${my} ${c1.x} ${c1.y}`;
            // 2 packets continuously circulating per edge
            return (
              <g key={`edge-${i}`}>
                <path d={pathD} fill="none" stroke={pal.cardboard_edge} strokeWidth="10" strokeLinecap="round" />
                <path d={pathD} fill="none" stroke={pal.ink_hex} strokeWidth="4" strokeDasharray="12 8" strokeDashoffset={-frame * 1.8} />
                {[0, 0.5].map((phase, pIdx) => {
                  const u = ((frame * 0.022 + phase + i * 0.17) % 1);
                  const px = (1 - u) * (1 - u) * c0.x + 2 * (1 - u) * u * mx + u * u * c1.x;
                  const py = (1 - u) * (1 - u) * c0.y + 2 * (1 - u) * u * my + u * u * c1.y;
                  return (
                    <circle
                      key={pIdx}
                      cx={px}
                      cy={py}
                      r={9 + prosody.rms * 3}
                      fill={nodes[i + 1].status === 'bottleneck' ? pal.accent_primary : pal.accent_secondary}
                      stroke={pal.ink_hex}
                      strokeWidth="3"
                    />
                  );
                })}
              </g>
            );
          })}

          {/* Layered Cut-Paper Nodes */}
          {nodes.map((n, i) => {
            const c = coords[i];
            const spr = spring({ frame: Math.max(0, frame - i * 6), fps, config: { damping: 14, stiffness: 150 } });
            const isBottleneck = n.status === 'bottleneck';
            const boxW = safe.isVertical ? 280 : 250;
            const boxH = 128;
            const pulse = isBottleneck ? 1 + Math.sin(frame * 0.22) * 0.03 + prosody.emphasisPulse * 0.05 : 1;

            return (
              <g key={n.id || i} transform={`translate(${c.x}, ${c.y}) scale(${spr * pulse})`}>
                {/* Cardboard edge */}
                <rect x={-boxW / 2 + 7} y={-boxH / 2 + 8} width={boxW} height={boxH} rx="10" fill={isBottleneck ? pal.accent_primary : pal.cardboard_edge} />
                {/* Cardstock face */}
                <rect
                  x={-boxW / 2}
                  y={-boxH / 2}
                  width={boxW}
                  height={boxH}
                  rx="10"
                  fill={isBottleneck ? '#FFF1F2' : pal.paper_bg}
                  stroke={pal.ink_hex}
                  strokeWidth="4"
                />
                <foreignObject x={-boxW / 2 + 16} y={-boxH / 2 + 16} width={boxW - 32} height={boxH - 32}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 14, height: '100%' }}>
                    <div
                      style={{
                        width: 52,
                        height: 52,
                        borderRadius: 8,
                        backgroundColor: pal.paper_rim,
                        border: `3px solid ${pal.ink_hex}`,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        flexShrink: 0,
                      }}
                    >
                      {archIcon(n.icon || n.status || n.label, isBottleneck ? pal.accent_primary : pal.ink_hex)}
                    </div>
                    <div>
                      <div style={{ fontFamily: brand.font_display, fontSize: 22, fontWeight: 900, color: pal.ink_hex, lineHeight: 1.1 }}>
                        {n.label}
                      </div>
                      {n.sub && (
                        <div style={{ fontFamily: brand.font_mono, fontSize: 14, fontWeight: 700, color: isBottleneck ? pal.accent_primary : '#555', marginTop: 4 }}>
                          {n.sub}
                        </div>
                      )}
                    </div>
                  </div>
                </foreignObject>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
};

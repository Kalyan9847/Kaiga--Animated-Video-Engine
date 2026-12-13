import React from 'react';
import { Easing, interpolate, staticFile, useCurrentFrame } from 'remotion';
import * as d3Geo from 'd3-geo';
import { BrandKitV3, SceneBeatV3 } from '../types_v3';
import { SafeStageRect } from '../shared/LayoutSafeZones';
import { ProsodySample } from '../shared/ProsodyHooks';
import { useSuspenseResource } from '../../utils/suspenseCache';

interface SceneProps {
  beat: SceneBeatV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  safe: SafeStageRect;
  geoCountries?: any;
}

/**
 * Scene 6: OrigamiGeoMapScene
 * Renders 100% copyright-safe public-domain Natural Earth GeoJSON via d3-geo
 * as layered cut-paper continent silhouettes with animated dashed ink flow arcs.
 */
export const OrigamiGeoMapScene: React.FC<SceneProps> = ({
  beat,
  brand,
  prosody,
  safe,
  geoCountries,
}) => {
  const frame = useCurrentFrame();
  const pal = brand.palette;
  const dur = Math.max(1, beat.end_frame - beat.start_frame);

  const geoData = useSuspenseResource('kaiga:ne_110m_countries', async () => {
    if (geoCountries?.features) return geoCountries;
    const resp = await fetch(staticFile('geo/ne_110m_admin_0_countries.json'));
    return resp.json();
  });

  const title = String(beat.payload?.title || beat.role).toUpperCase();
  const focusIso: string[] = Array.isArray(beat.payload?.focus_iso)
    ? beat.payload.focus_iso.map((s: string) => s.toUpperCase())
    : ['USA', 'GBR', 'DEU', 'IND', 'JPN'];
  const arcs: Array<{ from: [number, number]; to: [number, number]; label?: string }> =
    Array.isArray(beat.payload?.arcs) && beat.payload.arcs.length > 0
      ? beat.payload.arcs
      : [
          { from: [-74.0, 40.7], to: [-0.1, 51.5], label: 'NY -> LON' },
          { from: [-0.1, 51.5], to: [77.2, 28.6], label: 'LON -> DEL' },
          { from: [77.2, 28.6], to: [139.7, 35.7], label: 'DEL -> TYO' },
        ];

  const svgW = safe.isVertical ? 880 : 1240;
  const svgH = safe.isVertical ? 640 : 540;
  const zoomT = interpolate(frame, [0, dur], [1.0, 1.12], {
    extrapolateRight: 'clamp',
    easing: Easing.inOut(Easing.ease),
  });

  const projection = d3Geo
    .geoNaturalEarth1()
    .scale((safe.isVertical ? 175 : 235) * zoomT)
    .translate([svgW * 0.5, svgH * 0.54]);
  const pathGen = d3Geo.geoPath(projection);
  const arcDraw = interpolate(frame, [6, Math.min(48, dur * 0.7)], [0, 1], { extrapolateRight: 'clamp' });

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
        padding: safe.isVertical ? '20px 20px' : '24px 32px',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ fontFamily: brand.font_display, fontSize: safe.isVertical ? 30 : 38, fontWeight: 900 }}>
          {title}
        </div>
        <span style={{ fontFamily: brand.font_mono, fontSize: 14, fontWeight: 800, backgroundColor: pal.paper_secondary, border: `2.5px solid ${pal.ink_hex}`, padding: '4px 12px' }}>
          NATURAL EARTH · PUBLIC DOMAIN
        </span>
      </div>

      <div style={{ flex: 1, minHeight: 0 }}>
        <svg viewBox={`0 0 ${svgW} ${svgH}`} style={{ width: '100%', height: '100%' }}>
          <rect width={svgW} height={svgH} fill="#E7EFEF" rx="8" stroke={pal.ink_hex} strokeWidth="3" />
          {/* Cardboard Map Shadow Stack */}
          <g transform="translate(5, 6)">
            {(geoData?.features || []).map((f: any, idx: number) => (
              <path key={`sh-${idx}`} d={pathGen(f) || ''} fill={pal.cardboard_edge} />
            ))}
          </g>
          {/* Die-Cut Landmasses */}
          {(geoData?.features || []).map((f: any, idx: number) => {
            const iso = String(f?.properties?.ISO_A3 || f?.properties?.ADM0_A3 || '').toUpperCase();
            const isFocus = focusIso.includes(iso);
            return (
              <path
                key={`c-${idx}`}
                d={pathGen(f) || ''}
                fill={isFocus ? pal.paper_rim : pal.paper_secondary}
                stroke={pal.ink_hex}
                strokeWidth={isFocus ? 2.2 : 1.1}
              />
            );
          })}
          {/* Animated Ink Flow Arcs */}
          {arcs.map((a, idx) => {
            const p0 = projection(a.from);
            const p1 = projection(a.to);
            if (!p0 || !p1) return null;
            const mx = (p0[0] + p1[0]) * 0.5;
            const my = Math.min(p0[1], p1[1]) - 68;
            const d = `M ${p0[0]} ${p0[1]} Q ${mx} ${my} ${p1[0]} ${p1[1]}`;
            const localU = Math.max(0, Math.min(1, arcDraw * arcs.length - idx * 0.5));
            const pulseR = 8 + prosody.rms * 4;
            return (
              <g key={`arc-${idx}`} opacity={localU > 0.05 ? 1 : 0}>
                <path d={d} fill="none" stroke={pal.paper_rim} strokeWidth="8" strokeLinecap="round" />
                <path
                  d={d}
                  fill="none"
                  stroke={pal.accent_primary}
                  strokeWidth="4.2"
                  strokeDasharray="10 6"
                  strokeDashoffset={-frame * 2.2}
                />
                <circle cx={p0[0]} cy={p0[1]} r={pulseR} fill={pal.accent_secondary} stroke={pal.ink_hex} strokeWidth="2.5" />
                <circle cx={p1[0]} cy={p1[1]} r={pulseR} fill={pal.accent_primary} stroke={pal.ink_hex} strokeWidth="2.5" />
                {a.label && (
                  <g transform={`translate(${mx - 48}, ${my - 14})`}>
                    <rect width="96" height="24" rx="4" fill={pal.ink_hex} />
                    <text x="48" y="16" textAnchor="middle" fontFamily={brand.font_mono} fontSize="12" fontWeight="900" fill={pal.paper_rim}>
                      {a.label}
                    </text>
                  </g>
                )}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
};

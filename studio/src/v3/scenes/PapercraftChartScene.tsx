import React from 'react';
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import * as d3Scale from 'd3-scale';
import * as d3Shape from 'd3-shape';
import { BrandKitV3, DataSeriesV3, SceneBeatV3 } from '../types_v3';
import { SafeStageRect } from '../shared/LayoutSafeZones';
import { ProsodySample } from '../shared/ProsodyHooks';

interface PapercraftChartSceneProps {
  beat: SceneBeatV3;
  series?: DataSeriesV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  safe: SafeStageRect;
}

/**
 * Scene 3: PapercraftChartScene
 * D3 mathematical scale/path engine rendered as tactile layered cut-paper shapes
 * with die-cut off-white rims, Ben-Day halftone fills, and animated callouts.
 */
export const PapercraftChartScene: React.FC<PapercraftChartSceneProps> = ({
  beat,
  series,
  brand,
  prosody,
  safe,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pal = brand.palette;
  const dur = Math.max(1, beat.end_frame - beat.start_frame);

  const pts = series?.points?.length
    ? series.points
    : [
        { label: 'Y1', value: 12 },
        { label: 'Y2', value: 28 },
        { label: 'Y3', value: 61 },
        { label: 'Y4', value: 130, highlight: true, annotation: 'Inflection' },
      ];

  const chartTitle = series?.title || String(beat.payload?.title || beat.role).toUpperCase();
  const chartSub = series?.subtitle || String(beat.payload?.subtitle || '');
  const chartType = series?.chart_type || 'bar';
  const unitPre = series?.unit_prefix || '';
  const unitSuf = series?.unit_suffix || '';

  const cardW = safe.contentW;
  const cardH = safe.contentH;
  const svgW = safe.isVertical ? 880 : 1220;
  const svgH = safe.isVertical ? 640 : 520;
  const padL = 96;
  const padR = 46;
  const padT = 56;
  const padB = 76;
  const plotW = svgW - padL - padR;
  const plotH = svgH - padT - padB;

  const vals = pts.map((p) => p.value);
  const minVal = Math.min(0, ...vals);
  const maxVal = Math.max(1, ...vals) * 1.15;

  const yScale = d3Scale.scaleLinear().domain([minVal, maxVal]).range([padT + plotH, padT]);
  const xBand = d3Scale.scaleBand<number>().domain(pts.map((_, i) => i)).range([padL, padL + plotW]).padding(0.26);
  const drawProg = interpolate(frame, [4, Math.min(dur * 0.72, 48)], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });

  // Compute D3 line/area geometry when chartType is line or area
  const xPoints = pts.map((_, i) => (xBand(i) ?? padL) + xBand.bandwidth() * 0.5);
  const lineGen = d3Shape
    .line<number>()
    .x((_, i) => xPoints[i])
    .y((v) => yScale(v))
    .curve(d3Shape.curveMonotoneX);
  const areaGen = d3Shape
    .area<number>()
    .x((_, i) => xPoints[i])
    .y0(yScale(minVal))
    .y1((v) => yScale(v))
    .curve(d3Shape.curveMonotoneX);

  const lineD = lineGen(vals) || '';
  const areaD = areaGen(vals) || '';

  return (
    <div
      style={{
        position: 'absolute',
        top: safe.top,
        left: safe.left,
        width: cardW,
        height: cardH,
        backgroundColor: pal.paper_rim,
        border: `5px solid ${pal.ink_hex}`,
        boxShadow: `12px 14px 0 ${pal.cardboard_edge}`,
        borderRadius: 10,
        padding: safe.isVertical ? '24px 22px' : '28px 36px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
      }}
    >
      {/* Header Row */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16 }}>
        <div>
          <div style={{ fontFamily: brand.font_display, fontSize: safe.isVertical ? 34 : 40, fontWeight: 900, lineHeight: 1.08 }}>
            {chartTitle}
          </div>
          {chartSub && (
            <div style={{ fontSize: safe.isVertical ? 18 : 20, fontWeight: 600, opacity: 0.72, marginTop: 4 }}>
              {chartSub}
            </div>
          )}
        </div>
        <div
          style={{
            backgroundColor: pal.paper_secondary,
            border: `3px solid ${pal.ink_hex}`,
            padding: '6px 14px',
            fontFamily: brand.font_mono,
            fontSize: 18,
            fontWeight: 900,
            color: pal.accent_primary,
          }}
        >
          {unitPre}{pts[pts.length - 1].value}{unitSuf}
        </div>
      </div>

      {/* Cut-Paper D3 SVG Plot */}
      <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: 0 }}>
        <svg viewBox={`0 0 ${svgW} ${svgH}`} style={{ width: '100%', height: '100%', maxHeight: '100%' }}>
          {/* Grid ticks */}
          {yScale.ticks(5).map((tk, i) => {
            const yy = yScale(tk);
            return (
              <g key={i}>
                <line x1={padL} y1={yy} x2={padL + plotW} y2={yy} stroke={pal.cardboard_edge} strokeDasharray="6 6" strokeWidth="2" />
                <text x={padL - 12} y={yy + 6} textAnchor="end" fontFamily={brand.font_mono} fontSize="18" fontWeight="700" fill={pal.ink_hex}>
                  {unitPre}{tk}{unitSuf}
                </text>
              </g>
            );
          })}

          {/* Baseline axis */}
          <line x1={padL} y1={padT + plotH} x2={padL + plotW} y2={padT + plotH} stroke={pal.ink_hex} strokeWidth="4" />

          {chartType === 'bar' || chartType === 'waterfall' ? (
            pts.map((p, idx) => {
              const barSpr = spring({ frame: Math.max(0, frame - idx * 4), fps, config: { damping: 14, stiffness: 140 } });
              const bx = xBand(idx) ?? padL;
              const bw = xBand.bandwidth();
              const zeroY = yScale(0);
              const targetY = yScale(p.value);
              const curH = Math.abs(zeroY - targetY) * barSpr;
              const topY = p.value >= 0 ? zeroY - curH : zeroY;
              const isHot = Boolean(p.highlight);
              const fillHex = isHot ? pal.accent_primary : pal.accent_secondary;

              return (
                <g key={idx}>
                  {/* Cardboard thickness shadow lip */}
                  <rect x={bx + 6} y={topY + 6} width={bw} height={curH} rx="4" fill={pal.cardboard_edge} />
                  {/* Die-cut paper rim + fill */}
                  <rect
                    x={bx}
                    y={topY}
                    width={bw}
                    height={curH}
                    rx="4"
                    fill={fillHex}
                    stroke={pal.ink_hex}
                    strokeWidth="3.5"
                  />
                  {isHot && <rect x={bx} y={topY} width={bw} height={curH} fill="url(#kaiga-halftone)" opacity="0.55" />}
                  {barSpr > 0.72 && (
                    <text
                      x={bx + bw / 2}
                      y={topY - 12}
                      textAnchor="middle"
                      fontFamily={brand.font_display}
                      fontSize="22"
                      fontWeight="900"
                      fill={isHot ? pal.accent_primary : pal.ink_hex}
                    >
                      {unitPre}{p.value}{unitSuf}
                    </text>
                  )}
                  <text x={bx + bw / 2} y={padT + plotH + 34} textAnchor="middle" fontFamily={brand.font_mono} fontSize="18" fontWeight="800" fill={pal.ink_hex}>
                    {p.label}
                  </text>
                </g>
              );
            })
          ) : (
            <g>
              <clipPath id="kaiga-chart-reveal">
                <rect x={padL} y={0} width={plotW * drawProg + 20} height={svgH} />
              </clipPath>
              <g clipPath="url(#kaiga-chart-reveal)">
                <path d={areaD} fill={pal.accent_secondary} opacity="0.18" />
                <path d={areaD} fill="url(#kaiga-halftone)" opacity="0.65" />
                {/* Die-cut white ink halo under main curve */}
                <path d={lineD} fill="none" stroke={pal.paper_rim} strokeWidth="14" strokeLinecap="round" />
                <path d={lineD} fill="none" stroke={pal.accent_primary} strokeWidth="7" strokeLinecap="round" />
              </g>
              {pts.map((p, idx) => {
                const cx = xPoints[idx];
                const cy = yScale(p.value);
                const revealed = (idx / Math.max(1, pts.length - 1)) <= drawProg + 0.04;
                if (!revealed) return null;
                const isHot = Boolean(p.highlight);
                return (
                  <g key={idx}>
                    <circle
                      cx={cx}
                      cy={cy}
                      r={isHot ? 11 + prosody.emphasisPulse * 4 : 7}
                      fill={isHot ? pal.accent_primary : pal.paper_rim}
                      stroke={pal.ink_hex}
                      strokeWidth="3.5"
                    />
                    {(idx % Math.max(1, Math.ceil(pts.length / 8)) === 0 || isHot) && (
                      <text x={cx} y={padT + plotH + 34} textAnchor="middle" fontFamily={brand.font_mono} fontSize="17" fontWeight="800" fill={pal.ink_hex}>
                        {p.label}
                      </text>
                    )}
                    {isHot && (
                      <g transform={`translate(${Math.min(cx - 50, svgW - 210)}, ${Math.max(padT + 10, cy - 58)})`}>
                        <rect width="140" height="36" rx="5" fill={pal.ink_hex} />
                        <text x="70" y="24" textAnchor="middle" fontFamily={brand.font_mono} fontSize="18" fontWeight="900" fill={pal.paper_rim}>
                          {unitPre}{p.value}{unitSuf}
                        </text>
                      </g>
                    )}
                  </g>
                );
              })}
            </g>
          )}
        </svg>
      </div>
    </div>
  );
};

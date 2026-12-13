import React from 'react';
import { interpolate, useCurrentFrame } from 'remotion';
import * as d3Scale from 'd3-scale';
import * as d3Shape from 'd3-shape';
import { BrandKitV3, SceneBeatV3, SimulationModelSpecV3 } from '../types_v3';
import { SafeStageRect } from '../shared/LayoutSafeZones';
import { ProsodySample } from '../shared/ProsodyHooks';
import { evaluateSimulation } from '../shared/simEngine';

interface StressTestSceneProps {
  beat: SceneBeatV3;
  sim?: SimulationModelSpecV3;
  brand: BrandKitV3;
  prosody: ProsodySample;
  safe: SafeStageRect;
}

function interpolateSimParams(sim: SimulationModelSpecV3, beatProgress: number): Record<string, number> {
  const out: Record<string, number> = {};
  for (const p of sim.parameters) {
    out[p.key] = p.default_val;
  }
  const byKey: Record<string, { t: number; v: number }[]> = {};
  for (const sw of sim.sweeps || []) {
    byKey[sw.param_key] = byKey[sw.param_key] || [];
    byKey[sw.param_key].push({ t: sw.at_beat_progress, v: sw.target_val });
  }
  for (const p of sim.parameters) {
    const kfs = (byKey[p.key] || []).sort((a, b) => a.t - b.t);
    if (!kfs.length) continue;
    if (beatProgress <= kfs[0].t) {
      const f = kfs[0].t <= 0 ? 1 : beatProgress / kfs[0].t;
      out[p.key] = p.default_val + (kfs[0].v - p.default_val) * f;
      continue;
    }
    let setVal = kfs[kfs.length - 1].v;
    for (let i = 0; i < kfs.length - 1; i++) {
      if (beatProgress >= kfs[i].t && beatProgress <= kfs[i + 1].t) {
        const span = Math.max(0.001, kfs[i + 1].t - kfs[i].t);
        const f = (beatProgress - kfs[i].t) / span;
        setVal = kfs[i].v + (kfs[i + 1].v - kfs[i].v) * f;
        break;
      }
    }
    out[p.key] = setVal;
  }
  return out;
}

/**
 * Scene 5: PapercraftStressTestScene (THE SIGNATURE CLIMAX!)
 * Renders an unfolding tactile cut-paper Stress-Test Bench where real mathematical sliders
 * glide along inked tracks and recompute curves live via shared simEngine.ts.
 */
export const PapercraftStressTestScene: React.FC<StressTestSceneProps> = ({
  beat,
  sim,
  brand,
  prosody,
  safe,
}) => {
  const frame = useCurrentFrame();
  const pal = brand.palette;
  const dur = Math.max(1, beat.end_frame - beat.start_frame);
  const progress = Math.max(0, Math.min(1, frame / dur));

  const fallbackSim: SimulationModelSpecV3 = sim || {
    sim_id: 'fallback_sim',
    title: 'STRESS-TEST BENCH',
    sim_kind: 'unit_economics_runway',
    parameters: [
      { key: 'monthly_churn_pct', label: 'Monthly Churn', unit: '%', min_val: 0.5, max_val: 8.0, step: 0.25, default_val: 1.5 },
      { key: 'monthly_opex_m', label: 'Monthly OpEx', unit: '$M', min_val: 0.5, max_val: 3.5, step: 0.1, default_val: 1.45 },
    ],
    sweeps: [{ param_key: 'monthly_churn_pct', at_beat_progress: 0.7, target_val: 5.5 }],
    provenance_ids: [],
  };

  const curParams = interpolateSimParams(fallbackSim, progress);
  const res = evaluateSimulation(fallbackSim.sim_kind, curParams);

  const svgW = safe.isVertical ? 840 : 760;
  const svgH = safe.isVertical ? 440 : 410;
  const padL = 70;
  const padR = 26;
  const padT = 30;
  const padB = 50;
  const allY = [...res.primarySeries, ...res.baselineSeries, 0];
  const minY = Math.min(...allY);
  const maxY = Math.max(1, ...allY) * 1.1;

  const xScale = d3Scale.scaleLinear().domain([0, Math.max(1, res.xLabels.length - 1)]).range([padL, svgW - padR]);
  const yScale = d3Scale.scaleLinear().domain([minY, maxY]).range([svgH - padB, padT]);

  const primaryPath =
    d3Shape
      .line<number>()
      .x((_, i) => xScale(i))
      .y((v) => yScale(v))
      .curve(d3Shape.curveMonotoneX)(res.primarySeries) || '';
  const baselinePath =
    d3Shape
      .line<number>()
      .x((_, i) => xScale(i))
      .y((v) => yScale(v))
      .curve(d3Shape.curveMonotoneX)(res.baselineSeries) || '';

  const unfoldScale = interpolate(frame, [0, 12], [0.92, 1], { extrapolateRight: 'clamp' });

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
        boxShadow: `12px 14px 0 ${pal.ink_hex}`,
        borderRadius: 10,
        padding: safe.isVertical ? '20px 20px' : '24px 30px',
        display: 'flex',
        flexDirection: 'column',
        gap: 16,
        transform: `scale(${unfoldScale})`,
      }}
    >
      {/* Workbench Header + Live KPI Stamps */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <span
            style={{
              backgroundColor: pal.accent_primary,
              color: pal.paper_rim,
              fontFamily: brand.font_mono,
              fontSize: 13,
              fontWeight: 900,
              padding: '3px 10px',
              border: `2px solid ${pal.ink_hex}`,
              letterSpacing: 1.2,
            }}
          >
            LIVE PAPERCRAFT STRESS-TEST BENCH
          </span>
          <div style={{ fontFamily: brand.font_display, fontSize: safe.isVertical ? 28 : 34, fontWeight: 900, marginTop: 6 }}>
            {fallbackSim.title}
          </div>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          {res.headlineKpis.map((k, idx) => (
            <div
              key={idx}
              style={{
                backgroundColor: k.status === 'critical' ? '#FFE4E6' : pal.paper_secondary,
                border: `3px solid ${pal.ink_hex}`,
                boxShadow: `3px 4px 0 ${pal.cardboard_edge}`,
                padding: '6px 14px',
                borderRadius: 6,
                textAlign: 'center',
              }}
            >
              <div style={{ fontFamily: brand.font_mono, fontSize: 11, fontWeight: 800, opacity: 0.72 }}>{k.label}</div>
              <div
                style={{
                  fontFamily: brand.font_display,
                  fontSize: 22,
                  fontWeight: 900,
                  color: k.status === 'critical' ? pal.accent_primary : k.status === 'healthy' ? pal.accent_success : pal.accent_warn,
                }}
              >
                {k.value}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Main Split: Tactile Cut-Paper Sliders + Live Simulated Curve */}
      <div
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: safe.isVertical ? 'column' : 'row',
          gap: 22,
          minHeight: 0,
        }}
      >
        {/* Slider Panel */}
        <div
          style={{
            flex: safe.isVertical ? 'none' : 0.85,
            backgroundColor: pal.paper_bg,
            border: `3.5px solid ${pal.ink_hex}`,
            borderRadius: 8,
            padding: 18,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-around',
            gap: 12,
          }}
        >
          {fallbackSim.parameters.slice(0, 4).map((p) => {
            const val = curParams[p.key] ?? p.default_val;
            const pct = Math.max(0, Math.min(1, (val - p.min_val) / Math.max(1e-5, p.max_val - p.min_val)));
            const numTxt = val.toFixed(p.step < 1 ? 2 : 0);
            const fmtVal = p.unit.startsWith('$') ? `$${numTxt}${p.unit.slice(1)}` : `${numTxt}${p.unit}`;
            return (
              <div key={p.key}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: brand.font_mono, fontSize: 15, fontWeight: 900, marginBottom: 6 }}>
                  <span>{p.label.toUpperCase()}</span>
                  <span style={{ color: pal.accent_primary }}>{fmtVal}</span>
                </div>
                <div
                  style={{
                    height: 16,
                    backgroundColor: pal.paper_secondary,
                    border: `3px solid ${pal.ink_hex}`,
                    borderRadius: 8,
                    position: 'relative',
                  }}
                >
                  <div style={{ width: `${pct * 100}%`, height: '100%', backgroundColor: pal.accent_secondary, borderRadius: 4 }} />
                  <div
                    style={{
                      position: 'absolute',
                      top: -7,
                      left: `calc(${pct * 100}% - 12px)`,
                      width: 24,
                      height: 24,
                      borderRadius: '50%',
                      backgroundColor: pal.accent_primary,
                      border: `3px solid ${pal.ink_hex}`,
                      boxShadow: `2px 2px 0 ${pal.ink_hex}`,
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        {/* Live Curve Plot */}
        <div style={{ flex: 1.25, backgroundColor: pal.paper_bg, border: `3.5px solid ${pal.ink_hex}`, borderRadius: 8, padding: 12, minHeight: 0 }}>
          <svg viewBox={`0 0 ${svgW} ${svgH}`} style={{ width: '100%', height: '100%' }}>
            {yScale.ticks(4).map((tk, idx) => (
              <g key={`yt-${idx}`}>
                <line x1={padL} y1={yScale(tk)} x2={svgW - padR} y2={yScale(tk)} stroke={pal.cardboard_edge} strokeWidth="1.6" strokeDasharray="5 5" />
                <text x={padL - 10} y={yScale(tk) + 5} textAnchor="end" fontFamily={brand.font_mono} fontSize="14" fontWeight="800" fill={pal.ink_hex}>
                  {tk}
                </text>
              </g>
            ))}
            <line x1={padL} y1={yScale(0)} x2={svgW - padR} y2={yScale(0)} stroke={pal.ink_hex} strokeWidth="2" strokeDasharray="6 4" opacity="0.55" />
            <line x1={padL} y1={svgH - padB} x2={svgW - padR} y2={svgH - padB} stroke={pal.ink_hex} strokeWidth="3.5" />
            {/* Legend */}
            <g transform={`translate(${svgW - 265}, 8)`}>
              <line x1="0" y1="10" x2="22" y2="10" stroke={pal.accent_secondary} strokeWidth="4" strokeDasharray="6 4" />
              <text x="28" y="14" fontFamily={brand.font_mono} fontSize="13" fontWeight="800" fill={pal.ink_hex}>BASELINE</text>
              <line x1="115" y1="10" x2="137" y2="10" stroke={pal.accent_primary} strokeWidth="5" />
              <text x="143" y="14" fontFamily={brand.font_mono} fontSize="13" fontWeight="800" fill={pal.accent_primary}>STRESS</text>
            </g>
            {/* Baseline dashed reference */}
            <path d={baselinePath} fill="none" stroke={pal.accent_secondary} strokeWidth="4" strokeDasharray="10 6" opacity="0.65" />
            {/* Live stress-test line */}
            <path d={primaryPath} fill="none" stroke={pal.paper_rim} strokeWidth="12" strokeLinecap="round" />
            <path d={primaryPath} fill="none" stroke={pal.accent_primary} strokeWidth="6.5" strokeLinecap="round" />

            {res.breakingPointIndex !== null && (
              <g transform={`translate(${xScale(res.breakingPointIndex)}, ${yScale(res.primarySeries[res.breakingPointIndex])})`}>
                <circle r={12 + prosody.emphasisPulse * 5} fill={pal.accent_primary} stroke={pal.ink_hex} strokeWidth="3.5" />
                <rect x="-56" y="-44" width="112" height="28" rx="4" fill={pal.ink_hex} />
                <text x="0" y="-25" textAnchor="middle" fontFamily={brand.font_mono} fontSize="14" fontWeight="900" fill={pal.paper_rim}>
                  BREAK: {res.xLabels[res.breakingPointIndex]}
                </text>
              </g>
            )}

            {res.xLabels.map((lbl, idx) =>
              idx % Math.max(1, Math.floor(res.xLabels.length / 6)) === 0 ? (
                <text key={idx} x={xScale(idx)} y={svgH - padB + 28} textAnchor="middle" fontFamily={brand.font_mono} fontSize="15" fontWeight="800" fill={pal.ink_hex}>
                  {lbl}
                </text>
              ) : null,
            )}
          </svg>
        </div>
      </div>
    </div>
  );
};

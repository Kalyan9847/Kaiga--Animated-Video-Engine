import React, { useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { evaluateSimulation, SimKind } from '../src/v3/shared/simEngine';

interface SandboxPayload {
  episode_title: string;
  brand: {
    display_name: string;
    logo_text: string;
    lead_magnet_label: string;
    cta_url?: string;
    disclaimer_text?: string;
    palette: {
      paper_bg: string;
      paper_secondary: string;
      paper_rim: string;
      cardboard_edge: string;
      ink_hex: string;
      accent_primary: string;
      accent_secondary: string;
      accent_success: string;
      accent_warn: string;
    };
  };
  sim: {
    sim_id: string;
    title: string;
    subtitle?: string;
    sim_kind: SimKind;
    parameters: Array<{
      key: string;
      label: string;
      unit: string;
      min_val: number;
      max_val: number;
      step: number;
      default_val: number;
    }>;
    preset_scenarios?: Record<string, Record<string, number>>;
  };
  citations: string[];
}

declare global {
  interface Window {
    __KAIGA_SANDBOX_DATA__?: SandboxPayload;
  }
}

function SandboxApp() {
  const data = window.__KAIGA_SANDBOX_DATA__!;
  const pal = data.brand.palette;
  const sim = data.sim;

  const initial = useMemo(() => {
    const obj: Record<string, number> = {};
    for (const p of sim.parameters) obj[p.key] = p.default_val;
    return obj;
  }, [sim.parameters]);

  const [values, setValues] = useState<Record<string, number>>(initial);
  const res = useMemo(() => evaluateSimulation(sim.sim_kind, values), [sim.sim_kind, values]);

  const w = 740;
  const h = 340;
  const padL = 62;
  const padR = 24;
  const padT = 24;
  const padB = 42;
  const allY = [...res.primarySeries, ...res.baselineSeries, 0];
  const minY = Math.min(...allY);
  const maxY = Math.max(1, ...allY) * 1.1;
  const xAt = (i: number) => padL + (i / Math.max(1, res.xLabels.length - 1)) * (w - padL - padR);
  const yAt = (v: number) => h - padB - ((v - minY) / Math.max(1e-5, maxY - minY)) * (h - padT - padB);

  const toPath = (arr: number[]) =>
    arr.map((v, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i).toFixed(1)} ${yAt(v).toFixed(1)}`).join(' ');

  return (
    <div style={{ minHeight: '100vh', background: pal.paper_bg, color: pal.ink_hex, fontFamily: '"Segoe UI", sans-serif', padding: '24px 16px' }}>
      <div style={{ maxWidth: 1080, margin: '0 auto', background: pal.paper_rim, border: `4px solid ${pal.ink_hex}`, boxShadow: `10px 12px 0 ${pal.cardboard_edge}`, borderRadius: 10, padding: '24px 28px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12, borderBottom: `3px solid ${pal.ink_hex}`, paddingBottom: 14 }}>
          <div>
            <div style={{ fontSize: 12, fontWeight: 900, letterSpacing: 1.4, color: pal.accent_primary }}>
              {data.brand.logo_text} · PLAYABLE EPISODE SIMULATOR
            </div>
            <h1 style={{ margin: '4px 0 0', fontSize: 26, fontWeight: 900 }}>{sim.title}</h1>
            <div style={{ fontSize: 14, opacity: 0.78 }}>{data.episode_title}</div>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {Object.entries(sim.preset_scenarios || {}).map(([name, preset]) => (
              <button
                key={name}
                onClick={() => setValues((prev) => ({ ...prev, ...preset }))}
                style={{ padding: '7px 14px', fontWeight: 800, background: pal.paper_secondary, border: `2.5px solid ${pal.ink_hex}`, cursor: 'pointer', borderRadius: 6 }}
              >
                {name}
              </button>
            ))}
            <button
              onClick={() => setValues(initial)}
              style={{ padding: '7px 14px', fontWeight: 800, background: pal.ink_hex, color: pal.paper_rim, border: `2.5px solid ${pal.ink_hex}`, cursor: 'pointer', borderRadius: 6 }}
            >
              Reset
            </button>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12, marginTop: 18 }}>
          {res.headlineKpis.map((k, idx) => (
            <div key={idx} style={{ background: k.status === 'critical' ? '#FFE4E6' : pal.paper_secondary, border: `3px solid ${pal.ink_hex}`, borderRadius: 8, padding: '10px 14px' }}>
              <div style={{ fontSize: 12, fontWeight: 800, opacity: 0.7 }}>{k.label.toUpperCase()}</div>
              <div style={{ fontSize: 24, fontWeight: 900, color: k.status === 'critical' ? pal.accent_primary : k.status === 'healthy' ? pal.accent_success : pal.accent_warn }}>
                {k.value}
              </div>
            </div>
          ))}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 20, marginTop: 20 }}>
          <div style={{ background: pal.paper_bg, border: `3px solid ${pal.ink_hex}`, borderRadius: 8, padding: 18, display: 'flex', flexDirection: 'column', gap: 16 }}>
            {sim.parameters.map((p) => {
              const val = values[p.key] ?? p.default_val;
              return (
                <label key={p.key} style={{ display: 'block' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 800, fontSize: 14, marginBottom: 6 }}>
                    <span>{p.label}</span>
                    <span style={{ color: pal.accent_primary }} data-testid={`val-${p.key}`}>
                      {val.toFixed(p.step < 1 ? 2 : 0)}{p.unit}
                    </span>
                  </div>
                  <input
                    type="range"
                    data-testid={`slider-${p.key}`}
                    min={p.min_val}
                    max={p.max_val}
                    step={p.step}
                    value={val}
                    onChange={(e) => setValues((prev) => ({ ...prev, [p.key]: parseFloat(e.target.value) }))}
                    style={{ width: '100%', accentColor: pal.accent_primary, cursor: 'pointer' }}
                  />
                </label>
              );
            })}
          </div>

          <div style={{ background: pal.paper_bg, border: `3px solid ${pal.ink_hex}`, borderRadius: 8, padding: 12 }}>
            <svg viewBox={`0 0 ${w} ${h}`} style={{ width: '100%', height: 'auto' }}>
              <line x1={padL} y1={yAt(0)} x2={w - padR} y2={yAt(0)} stroke={pal.cardboard_edge} strokeDasharray="5 5" strokeWidth="2" />
              <line x1={padL} y1={h - padB} x2={w - padR} y2={h - padB} stroke={pal.ink_hex} strokeWidth="3" />
              <path d={toPath(res.baselineSeries)} fill="none" stroke={pal.accent_secondary} strokeWidth="3" strokeDasharray="8 5" />
              <path d={toPath(res.primarySeries)} fill="none" stroke={pal.accent_primary} strokeWidth="5" strokeLinecap="round" />
              {res.breakingPointIndex !== null && (
                <circle cx={xAt(res.breakingPointIndex)} cy={yAt(res.primarySeries[res.breakingPointIndex])} r="8" fill={pal.accent_primary} stroke={pal.ink_hex} strokeWidth="3" />
              )}
              {res.xLabels.map((lbl, idx) =>
                idx % Math.max(1, Math.floor(res.xLabels.length / 6)) === 0 ? (
                  <text key={idx} x={xAt(idx)} y={h - 14} textAnchor="middle" fontSize="13" fontWeight="800" fill={pal.ink_hex}>
                    {lbl}
                  </text>
                ) : null,
              )}
            </svg>
          </div>
        </div>

        <div style={{ marginTop: 18, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, fontSize: 13 }}>
          <div style={{ opacity: 0.78 }}>
            Sources: {data.citations.join(' · ') || 'First-Principles Model'} {data.brand.disclaimer_text ? `| ${data.brand.disclaimer_text}` : ''}
          </div>
          {data.brand.cta_url && (
            <a href={data.brand.cta_url} target="_blank" rel="noreferrer" style={{ background: pal.accent_primary, color: pal.paper_rim, padding: '8px 16px', fontWeight: 900, textDecoration: 'none', border: `2.5px solid ${pal.ink_hex}`, borderRadius: 6 }}>
              {data.brand.lead_magnet_label}
            </a>
          )}
        </div>
      </div>
    </div>
  );
}

const rootEl = document.getElementById('root');
if (rootEl) createRoot(rootEl).render(<SandboxApp />);

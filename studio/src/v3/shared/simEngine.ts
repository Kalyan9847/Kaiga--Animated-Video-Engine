// Shared deterministic Stress-Test simulation kernel mirrored 1:1 with engine/data/sim_models.py.
// Zero DOM or Remotion side-effects: runs identically inside Remotion video frames & standalone HTML Sandbox!

export type SimKind =
  | 'unit_economics_runway'
  | 'queue_latency_cascade'
  | 'compound_cashflow'
  | 'token_cost_scaling'
  | 'supply_chain_shock';

export interface SimKpiMetric {
  label: string;
  value: string;
  status: 'healthy' | 'warning' | 'critical';
}

export interface SimResultSeries {
  xLabels: string[];
  primarySeries: number[];
  baselineSeries: number[];
  breakingPointIndex: number | null;
  headlineKpis: SimKpiMetric[];
}

export function evaluateSimulation(
  simKind: SimKind,
  params: Record<string, number>,
): SimResultSeries {
  if (simKind === 'unit_economics_runway') {
    const cash = params.starting_cash_m ?? 18.0;
    const arr = params.arr_m ?? 12.0;
    const gm = (params.gross_margin_pct ?? 72.0) / 100.0;
    const churn = (params.monthly_churn_pct ?? 3.5) / 100.0;
    const opex = params.monthly_opex_m ?? 1.45;
    const baseChurn = 0.015;

    const xLabels: string[] = [];
    const primary: number[] = [];
    const baseline: number[] = [];
    let breakIdx: number | null = null;
    let curC = cash;
    let curA = arr;
    let bC = cash;
    let bA = arr;

    for (let m = 1; m <= 24; m++) {
      xLabels.push(`M${m}`);
      curA = Math.max(0, curA * (1.0 - churn + 0.025));
      curC = curC + (curA / 12.0) * gm - opex;
      bA = Math.max(0, bA * (1.0 - baseChurn + 0.025));
      bC = bC + (bA / 12.0) * gm - opex;
      primary.push(Math.round(curC * 100) / 100);
      baseline.push(Math.round(bC * 100) / 100);
      if (breakIdx === null && curC <= 0.0) breakIdx = m - 1;
    }

    const runwayStr = breakIdx !== null ? `${breakIdx + 1} mo` : '24+ mo';
    const endCash = primary[primary.length - 1];
    const status: SimKpiMetric['status'] =
      breakIdx !== null && breakIdx < 14 ? 'critical' : breakIdx !== null ? 'warning' : 'healthy';

    return {
      xLabels,
      primarySeries: primary,
      baselineSeries: baseline,
      breakingPointIndex: breakIdx,
      headlineKpis: [
        { label: 'Cash Runway', value: runwayStr, status },
        { label: 'M24 Cash', value: `$${endCash.toFixed(1)}M`, status: endCash < 0 ? 'critical' : 'healthy' },
        {
          label: 'Annual Churn',
          value: `${Math.round((1 - Math.pow(1 - churn, 12)) * 100)}%`,
          status: churn > 0.03 ? 'warning' : 'healthy',
        },
      ],
    };
  }

  if (simKind === 'queue_latency_cascade') {
    const cap = Math.max(10.0, params.capacity_rps ?? 1000.0);
    const baseLat = params.base_latency_ms ?? 22.0;
    const retry = params.retry_multiplier ?? 2.0;
    const sla = params.sla_ms ?? 350.0;
    const peakLoad = params.traffic_rps ?? 950.0;

    const xLabels: string[] = [];
    const primary: number[] = [];
    const baseline: number[] = [];
    let breakIdx: number | null = null;

    for (let i = 0; i < 16; i++) {
      const load = peakLoad * (0.45 + 0.7 * (i / 15.0));
      xLabels.push(`${Math.round(load)}`);
      const util = load / cap;
      const effUtil = Math.min(0.992, util * (1.0 + Math.max(0.0, util - 0.72) * (retry - 1.0) * 1.6));
      const p99 = Math.min(2400.0, baseLat / Math.max(0.02, 1.0 - effUtil));
      const baseU = Math.min(0.97, util);
      const p99Base = Math.min(2400.0, baseLat / Math.max(0.03, 1.0 - baseU));
      primary.push(Math.round(p99 * 10) / 10);
      baseline.push(Math.round(p99Base * 10) / 10);
      if (breakIdx === null && p99 > sla) breakIdx = i;
    }

    const maxP99 = primary[primary.length - 1];
    const status: SimKpiMetric['status'] =
      maxP99 > sla ? 'critical' : maxP99 > sla * 0.65 ? 'warning' : 'healthy';
    return {
      xLabels,
      primarySeries: primary,
      baselineSeries: baseline,
      breakingPointIndex: breakIdx,
      headlineKpis: [
        { label: 'Peak P99', value: `${Math.round(maxP99)} ms`, status },
        { label: 'SLA Limit', value: `${Math.round(sla)} ms`, status: 'healthy' },
        { label: 'Break RPS', value: breakIdx !== null ? xLabels[breakIdx] : 'Safe', status },
      ],
    };
  }

  if (simKind === 'token_cost_scaling') {
    const ctxK = params.avg_context_k ?? 24.0;
    const turns = params.turns_per_session ?? 6.0;
    const cacheHit = (params.cache_hit_pct ?? 35.0) / 100.0;
    const priceM = params.price_per_m_tokens ?? 3.0;
    const arpu = Math.max(1.0, params.arpu_usd ?? 20.0);

    const xLabels: string[] = [];
    const primary: number[] = [];
    const baseline: number[] = [];
    let breakIdx: number | null = null;

    for (let i = 0; i < 12; i++) {
      const dauK = 10 + i * 25;
      xLabels.push(`${dauK}k`);
      const effTokens = ctxK * 1000.0 * turns * 22.0 * (1.0 - 0.65 * cacheHit);
      const costPerUser = (effTokens / 1_000_000.0) * priceM;
      const marginPct = ((arpu - costPerUser) / arpu) * 100.0;

      const baseCost = ((ctxK * 1000.0 * turns * 22.0 * 0.35) / 1_000_000.0) * priceM;
      const baseMargin = ((arpu - baseCost) / arpu) * 100.0;
      const scaledMargin = Math.round((marginPct - i * (1.8 * (1.0 - cacheHit))) * 10) / 10;
      primary.push(scaledMargin);
      baseline.push(Math.round(baseMargin * 10) / 10);
      if (breakIdx === null && scaledMargin < 20.0) breakIdx = i;
    }

    const endM = primary[primary.length - 1];
    const status: SimKpiMetric['status'] = endM < 0 ? 'critical' : endM < 35 ? 'warning' : 'healthy';
    return {
      xLabels,
      primarySeries: primary,
      baselineSeries: baseline,
      breakingPointIndex: breakIdx,
      headlineKpis: [
        { label: 'Gross Margin', value: `${endM.toFixed(1)}%`, status },
        { label: 'Cache Hit', value: `${Math.round(cacheHit * 100)}%`, status: cacheHit >= 0.6 ? 'healthy' : 'warning' },
        { label: 'ARPU', value: `$${Math.round(arpu)}/mo`, status: 'healthy' },
      ],
    };
  }

  if (simKind === 'supply_chain_shock') {
    const demand = params.weekly_demand ?? 1200.0;
    const throughput = params.base_throughput ?? 1250.0;
    const shock = (params.shock_pct ?? 35.0) / 100.0;
    const bufferDays = params.buffer_days ?? 14.0;

    let inv = (demand / 7.0) * bufferDays;
    let baseInv = inv;
    const xLabels: string[] = [];
    const primary: number[] = [];
    const baseline: number[] = [];
    let breakIdx: number | null = null;

    for (let w = 1; w <= 16; w++) {
      xLabels.push(`W${w}`);
      const effIn = throughput * (w >= 2 && w <= 8 ? 1.0 - shock : 1.0);
      inv = inv + effIn - demand;
      baseInv = baseInv + throughput - demand;
      primary.push(Math.round(inv));
      baseline.push(Math.round(baseInv));
      if (breakIdx === null && inv <= 0) breakIdx = w - 1;
    }

    return {
      xLabels,
      primarySeries: primary,
      baselineSeries: baseline,
      breakingPointIndex: breakIdx,
      headlineKpis: [
        {
          label: 'Stockout Week',
          value: breakIdx !== null ? `Week ${breakIdx + 1}` : 'No Stockout',
          status: breakIdx !== null ? 'critical' : 'healthy',
        },
        { label: 'Supply Shock', value: `-${Math.round(shock * 100)}%`, status: 'warning' },
        { label: 'Buffer', value: `${Math.round(bufferDays)} days`, status: 'healthy' },
      ],
    };
  }

  // compound_cashflow
  const principal = params.principal_k ?? 50.0;
  const monthly = params.monthly_contrib_k ?? 1.2;
  const ret = (params.annual_return_pct ?? 8.5) / 100.0;
  const fee = (params.fee_drag_pct ?? 1.75) / 100.0;

  let balNet = principal;
  let balZeroFee = principal;
  const xLabels: string[] = [];
  const primary: number[] = [];
  const baseline: number[] = [];
  let breakIdx: number | null = null;

  for (let yr = 1; yr <= 25; yr++) {
    xLabels.push(`Y${yr}`);
    balNet = balNet * (1.0 + ret - fee) + monthly * 12.0;
    balZeroFee = balZeroFee * (1.0 + ret - 0.001) + monthly * 12.0;
    primary.push(Math.round(balNet * 10) / 10);
    baseline.push(Math.round(balZeroFee * 10) / 10);
    if (breakIdx === null && balZeroFee - balNet > 150.0) breakIdx = yr - 1;
  }

  const dragLoss = Math.round((baseline[baseline.length - 1] - primary[primary.length - 1]) * 10) / 10;
  return {
    xLabels,
    primarySeries: primary,
    baselineSeries: baseline,
    breakingPointIndex: breakIdx,
    headlineKpis: [
      { label: 'Net Value', value: `$${Math.round(primary[primary.length - 1])}k`, status: 'healthy' },
      { label: 'Fee Drag Lost', value: `-$${Math.round(dragLoss)}k`, status: dragLoss > 150 ? 'critical' : 'warning' },
      { label: 'Fee %', value: `${(fee * 100).toFixed(2)}%`, status: fee > 0.01 ? 'warning' : 'healthy' },
    ],
  };
}

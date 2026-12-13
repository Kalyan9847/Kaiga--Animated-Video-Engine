"""Deterministic Stress-Test Bench simulation models mirrored 1:1 with studio/src/v3/shared/simEngine.ts."""

from __future__ import annotations

from datetime import datetime, timezone
from engine.schema_v3 import (
    DataProvenance,
    SimKindV3,
    SimParameterV3,
    SimSweepKeyframeV3,
    SimulationModelSpec,
)


def evaluate_simulation(sim_kind: SimKindV3, params: dict[str, float]) -> dict:
    """Exact deterministic Python mirror of studio/src/v3/shared/simEngine.ts."""
    if sim_kind == "unit_economics_runway":
        cash = float(params.get("starting_cash_m", 18.0))
        arr = float(params.get("arr_m", 12.0))
        gm = float(params.get("gross_margin_pct", 72.0)) / 100.0
        churn = float(params.get("monthly_churn_pct", 3.5)) / 100.0
        opex = float(params.get("monthly_opex_m", 1.45))

        base_cash = float(params.get("starting_cash_m", 18.0))
        base_arr = float(params.get("arr_m", 12.0))
        base_churn = 0.015

        x_labels: list[str] = []
        primary: list[float] = []
        baseline: list[float] = []
        break_idx: int | None = None
        cur_c, cur_a = cash, arr
        b_c, b_a = base_cash, base_arr
        for m in range(1, 25):
            x_labels.append(f"M{m}")
            cur_a = max(0.0, cur_a * (1.0 - churn + 0.025))
            cur_c = cur_c + (cur_a / 12.0) * gm - opex
            b_a = max(0.0, b_a * (1.0 - base_churn + 0.025))
            b_c = b_c + (b_a / 12.0) * gm - opex
            primary.append(round(cur_c, 2))
            baseline.append(round(b_c, 2))
            if break_idx is None and cur_c <= 0.0:
                break_idx = m - 1

        runway_str = f"{break_idx + 1} mo" if break_idx is not None else "24+ mo"
        end_cash = primary[-1]
        status = "critical" if (break_idx is not None and break_idx < 14) else ("warning" if break_idx is not None else "healthy")
        return {
            "xLabels": x_labels,
            "primarySeries": primary,
            "baselineSeries": baseline,
            "breakingPointIndex": break_idx,
            "headlineKpis": [
                {"label": "Cash Runway", "value": runway_str, "status": status},
                {"label": "M24 Cash", "value": f"${end_cash:.1f}M", "status": "critical" if end_cash < 0 else "healthy"},
                {"label": "Annual Churn", "value": f"{(1 - (1 - churn) ** 12) * 100:.0f}%", "status": "warning" if churn > 0.03 else "healthy"},
            ],
        }

    if sim_kind == "queue_latency_cascade":
        cap = max(10.0, float(params.get("capacity_rps", 1000.0)))
        base_lat = float(params.get("base_latency_ms", 22.0))
        retry = float(params.get("retry_multiplier", 2.0))
        sla = float(params.get("sla_ms", 350.0))
        peak_load = float(params.get("traffic_rps", 950.0))

        x_labels = []
        primary = []
        baseline = []
        break_idx = None
        for i in range(16):
            load = peak_load * (0.45 + 0.70 * (i / 15.0))
            x_labels.append(f"{int(round(load))}")
            util = load / cap
            eff_util = min(0.992, util * (1.0 + max(0.0, util - 0.72) * (retry - 1.0) * 1.6))
            p99 = min(2400.0, base_lat / max(0.02, 1.0 - eff_util))
            base_u = min(0.97, util)
            p99_base = min(2400.0, base_lat / max(0.03, 1.0 - base_u))
            primary.append(round(p99, 1))
            baseline.append(round(p99_base, 1))
            if break_idx is None and p99 > sla:
                break_idx = i

        max_p99 = primary[-1]
        status = "critical" if max_p99 > sla else ("warning" if max_p99 > sla * 0.65 else "healthy")
        return {
            "xLabels": x_labels,
            "primarySeries": primary,
            "baselineSeries": baseline,
            "breakingPointIndex": break_idx,
            "headlineKpis": [
                {"label": "Peak P99", "value": f"{int(round(max_p99))} ms", "status": status},
                {"label": "SLA Limit", "value": f"{int(round(sla))} ms", "status": "healthy"},
                {"label": "Break RPS", "value": x_labels[break_idx] if break_idx is not None else "Safe", "status": status},
            ],
        }

    if sim_kind == "token_cost_scaling":
        ctx_k = float(params.get("avg_context_k", 24.0))
        turns = float(params.get("turns_per_session", 6.0))
        cache_hit = float(params.get("cache_hit_pct", 35.0)) / 100.0
        price_m = float(params.get("price_per_m_tokens", 3.0))
        arpu = max(1.0, float(params.get("arpu_usd", 20.0)))

        x_labels = []
        primary = []
        baseline = []
        break_idx = None
        for i in range(12):
            dau_k = 10 + i * 25
            x_labels.append(f"{dau_k}k")
            # Quadratic context accumulation without aggressive caching
            eff_tokens_per_user_mo = (ctx_k * 1000.0) * turns * 22.0 * (1.0 - 0.65 * cache_hit)
            cost_per_user = (eff_tokens_per_user_mo / 1_000_000.0) * price_m
            margin_pct = ((arpu - cost_per_user) / arpu) * 100.0

            base_cost = ((ctx_k * 1000.0) * turns * 22.0 * 0.35 / 1_000_000.0) * price_m
            base_margin = ((arpu - base_cost) / arpu) * 100.0
            # Scale pressure adds longer multi-step agent retries at higher DAU
            scaled_margin = round(margin_pct - i * (1.8 * (1.0 - cache_hit)), 1)
            primary.append(scaled_margin)
            baseline.append(round(base_margin, 1))
            if break_idx is None and scaled_margin < 20.0:
                break_idx = i

        end_m = primary[-1]
        status = "critical" if end_m < 0 else ("warning" if end_m < 35 else "healthy")
        return {
            "xLabels": x_labels,
            "primarySeries": primary,
            "baselineSeries": baseline,
            "breakingPointIndex": break_idx,
            "headlineKpis": [
                {"label": "Gross Margin", "value": f"{end_m:.1f}%", "status": status},
                {"label": "Cache Hit", "value": f"{int(round(cache_hit * 100))}%", "status": "healthy" if cache_hit >= 0.6 else "warning"},
                {"label": "ARPU", "value": f"${arpu:.0f}/mo", "status": "healthy"},
            ],
        }

    if sim_kind == "supply_chain_shock":
        demand = float(params.get("weekly_demand", 1200.0))
        throughput = float(params.get("base_throughput", 1250.0))
        shock = float(params.get("shock_pct", 35.0)) / 100.0
        buffer_days = float(params.get("buffer_days", 14.0))

        inv = (demand / 7.0) * buffer_days
        base_inv = inv
        x_labels = []
        primary = []
        baseline = []
        break_idx = None
        for w in range(1, 17):
            x_labels.append(f"W{w}")
            eff_in = throughput * (1.0 - shock if 2 <= w <= 8 else 1.0)
            inv = inv + eff_in - demand
            base_inv = base_inv + throughput - demand
            primary.append(round(inv, 0))
            baseline.append(round(base_inv, 0))
            if break_idx is None and inv <= 0:
                break_idx = w - 1
        return {
            "xLabels": x_labels,
            "primarySeries": primary,
            "baselineSeries": baseline,
            "breakingPointIndex": break_idx,
            "headlineKpis": [
                {"label": "Stockout Week", "value": f"Week {break_idx + 1}" if break_idx is not None else "No Stockout", "status": "critical" if break_idx is not None else "healthy"},
                {"label": "Supply Shock", "value": f"-{int(round(shock * 100))}%", "status": "warning"},
                {"label": "Buffer", "value": f"{int(round(buffer_days))} days", "status": "healthy"},
            ],
        }

    # compound_cashflow
    principal = float(params.get("principal_k", 50.0))
    monthly = float(params.get("monthly_contrib_k", 1.2))
    ret = float(params.get("annual_return_pct", 8.5)) / 100.0
    fee = float(params.get("fee_drag_pct", 1.75)) / 100.0

    bal_net = principal
    bal_zero_fee = principal
    x_labels = []
    primary = []
    baseline = []
    break_idx = None
    for yr in range(1, 26):
        x_labels.append(f"Y{yr}")
        bal_net = bal_net * (1.0 + ret - fee) + monthly * 12.0
        bal_zero_fee = bal_zero_fee * (1.0 + ret - 0.001) + monthly * 12.0
        primary.append(round(bal_net, 1))
        baseline.append(round(bal_zero_fee, 1))
        if break_idx is None and (bal_zero_fee - bal_net) > 150.0:
            break_idx = yr - 1
    drag_loss = round(baseline[-1] - primary[-1], 1)
    return {
        "xLabels": x_labels,
        "primarySeries": primary,
        "baselineSeries": baseline,
        "breakingPointIndex": break_idx,
        "headlineKpis": [
            {"label": "Net Value", "value": f"${primary[-1]:.0f}k", "status": "healthy"},
            {"label": "Fee Drag Lost", "value": f"-${drag_loss:.0f}k", "status": "critical" if drag_loss > 150 else "warning"},
            {"label": "Fee %", "value": f"{fee * 100:.2f}%", "status": "warning" if fee > 0.01 else "healthy"},
        ],
    }


def get_simulation_template(sim_kind: SimKindV3, *, title: str = "") -> tuple[SimulationModelSpec, DataProvenance]:
    """Builds a calibrated SimulationModelSpec + deterministic math DataProvenance."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    prov = DataProvenance(
        source_id=f"sim_math_{sim_kind}",
        source_type="deterministic_math",
        citation_label=f"Deterministic Kaiga Stress-Test Model ({sim_kind})",
        license="First-Principles Mathematical Simulation",
        fetched_utc=now,
        verified_copyright_safe=True,
    )

    if sim_kind == "unit_economics_runway":
        spec = SimulationModelSpec(
            sim_id=f"sim_{sim_kind}",
            title=title or "SAAS CASH RUNWAY & CHURN STRESS-TEST",
            subtitle="Slide monthly churn & burn to watch runway collapse non-linearly",
            sim_kind=sim_kind,
            parameters=[
                SimParameterV3(key="starting_cash_m", label="Starting Cash", unit="$M", min_val=4.0, max_val=40.0, step=1.0, default_val=18.0),
                SimParameterV3(key="arr_m", label="Starting ARR", unit="$M", min_val=2.0, max_val=30.0, step=1.0, default_val=12.0),
                SimParameterV3(key="monthly_churn_pct", label="Monthly Churn", unit="%", min_val=0.5, max_val=8.0, step=0.25, default_val=1.5),
                SimParameterV3(key="monthly_opex_m", label="Monthly OpEx", unit="$M", min_val=0.5, max_val=3.5, step=0.1, default_val=1.45),
            ],
            sweeps=[
                SimSweepKeyframeV3(param_key="monthly_churn_pct", at_beat_progress=0.12, target_val=1.5),
                SimSweepKeyframeV3(param_key="monthly_churn_pct", at_beat_progress=0.55, target_val=5.25),
                SimSweepKeyframeV3(param_key="monthly_opex_m", at_beat_progress=0.78, target_val=1.95),
            ],
            preset_scenarios={
                "Healthy Growth": {"starting_cash_m": 18.0, "arr_m": 12.0, "monthly_churn_pct": 1.25, "monthly_opex_m": 1.2},
                "Churn Shock": {"starting_cash_m": 18.0, "arr_m": 12.0, "monthly_churn_pct": 5.5, "monthly_opex_m": 1.8},
            },
            provenance_ids=[prov.source_id],
        )
        return spec, prov

    if sim_kind == "queue_latency_cascade":
        spec = SimulationModelSpec(
            sim_id=f"sim_{sim_kind}",
            title=title or "QUEUE LATENCY & RETRY STORM BENCH",
            subtitle="Push traffic toward capacity to watch retry storms trigger tail collapse",
            sim_kind=sim_kind,
            parameters=[
                SimParameterV3(key="traffic_rps", label="Peak Traffic", unit=" req/s", min_val=300.0, max_val=1400.0, step=25.0, default_val=750.0),
                SimParameterV3(key="capacity_rps", label="Pool Capacity", unit=" req/s", min_val=500.0, max_val=1500.0, step=50.0, default_val=1000.0),
                SimParameterV3(key="retry_multiplier", label="Client Retries", unit="x", min_val=1.0, max_val=4.0, step=0.25, default_val=1.5),
                SimParameterV3(key="sla_ms", label="SLA Ceiling", unit=" ms", min_val=150.0, max_val=800.0, step=50.0, default_val=350.0),
            ],
            sweeps=[
                SimSweepKeyframeV3(param_key="traffic_rps", at_beat_progress=0.15, target_val=750.0),
                SimSweepKeyframeV3(param_key="traffic_rps", at_beat_progress=0.55, target_val=1050.0),
                SimSweepKeyframeV3(param_key="retry_multiplier", at_beat_progress=0.82, target_val=3.25),
            ],
            preset_scenarios={
                "Nominal Load": {"traffic_rps": 700.0, "capacity_rps": 1000.0, "retry_multiplier": 1.25, "sla_ms": 350.0},
                "Retry Cascade": {"traffic_rps": 1075.0, "capacity_rps": 1000.0, "retry_multiplier": 3.5, "sla_ms": 350.0},
            },
            provenance_ids=[prov.source_id],
        )
        return spec, prov

    if sim_kind == "token_cost_scaling":
        spec = SimulationModelSpec(
            sim_id=f"sim_{sim_kind}",
            title=title or "AGENTIC AI MARGIN & CONTEXT COST BENCH",
            subtitle="Sweep context length & prompt-cache hit rate to find the margin cliff",
            sim_kind=sim_kind,
            parameters=[
                SimParameterV3(key="avg_context_k", label="Context Window", unit="k tok", min_val=4.0, max_val=128.0, step=4.0, default_val=16.0),
                SimParameterV3(key="turns_per_session", label="Agent Steps", unit=" calls", min_val=1.0, max_val=20.0, step=1.0, default_val=5.0),
                SimParameterV3(key="cache_hit_pct", label="Prompt Cache Hit", unit="%", min_val=0.0, max_val=90.0, step=5.0, default_val=65.0),
                SimParameterV3(key="arpu_usd", label="Monthly ARPU", unit="$", min_val=10.0, max_val=100.0, step=5.0, default_val=20.0),
            ],
            sweeps=[
                SimSweepKeyframeV3(param_key="avg_context_k", at_beat_progress=0.15, target_val=16.0),
                SimSweepKeyframeV3(param_key="avg_context_k", at_beat_progress=0.52, target_val=64.0),
                SimSweepKeyframeV3(param_key="cache_hit_pct", at_beat_progress=0.78, target_val=15.0),
            ],
            preset_scenarios={
                "Cached RAG": {"avg_context_k": 16.0, "turns_per_session": 4.0, "cache_hit_pct": 80.0, "arpu_usd": 25.0},
                "Uncached Loop": {"avg_context_k": 72.0, "turns_per_session": 12.0, "cache_hit_pct": 10.0, "arpu_usd": 20.0},
            },
            provenance_ids=[prov.source_id],
        )
        return spec, prov

    if sim_kind == "supply_chain_shock":
        spec = SimulationModelSpec(
            sim_id=f"sim_{sim_kind}",
            title=title or "SUPPLY SHOCK & BUFFER CASCADE BENCH",
            subtitle="Simulate throughput drops against buffer inventory days",
            sim_kind=sim_kind,
            parameters=[
                SimParameterV3(key="weekly_demand", label="Weekly Demand", unit=" u", min_val=600.0, max_val=2000.0, step=50.0, default_val=1200.0),
                SimParameterV3(key="shock_pct", label="Supply Drop", unit="%", min_val=5.0, max_val=70.0, step=5.0, default_val=20.0),
                SimParameterV3(key="buffer_days", label="Buffer Stock", unit=" d", min_val=3.0, max_val=45.0, step=1.0, default_val=14.0),
            ],
            sweeps=[
                SimSweepKeyframeV3(param_key="shock_pct", at_beat_progress=0.20, target_val=15.0),
                SimSweepKeyframeV3(param_key="shock_pct", at_beat_progress=0.65, target_val=45.0),
            ],
            preset_scenarios={
                "Buffered": {"weekly_demand": 1200.0, "shock_pct": 15.0, "buffer_days": 30.0},
                "Lean JIT Shock": {"weekly_demand": 1200.0, "shock_pct": 45.0, "buffer_days": 7.0},
            },
            provenance_ids=[prov.source_id],
        )
        return spec, prov

    # compound_cashflow
    spec = SimulationModelSpec(
        sim_id=f"sim_{sim_kind}",
        title=title or "HIDDEN FEE DRAG COMPOUNDING BENCH",
        subtitle="See how seemingly tiny 1.75% annual fees silently compound away wealth",
        sim_kind="compound_cashflow",
        parameters=[
            SimParameterV3(key="principal_k", label="Initial Capital", unit="$k", min_val=5.0, max_val=250.0, step=5.0, default_val=50.0),
            SimParameterV3(key="monthly_contrib_k", label="Monthly Add", unit="$k", min_val=0.2, max_val=5.0, step=0.2, default_val=1.2),
            SimParameterV3(key="annual_return_pct", label="Gross Return", unit="%", min_val=4.0, max_val=14.0, step=0.5, default_val=8.5),
            SimParameterV3(key="fee_drag_pct", label="Fee Drag", unit="%", min_val=0.05, max_val=3.0, step=0.05, default_val=0.25),
        ],
        sweeps=[
            SimSweepKeyframeV3(param_key="fee_drag_pct", at_beat_progress=0.18, target_val=0.25),
            SimSweepKeyframeV3(param_key="fee_drag_pct", at_beat_progress=0.68, target_val=2.0),
        ],
        preset_scenarios={
            "Index Low-Fee": {"principal_k": 50.0, "monthly_contrib_k": 1.2, "annual_return_pct": 8.5, "fee_drag_pct": 0.1},
            "High-Fee Wrap": {"principal_k": 50.0, "monthly_contrib_k": 1.2, "annual_return_pct": 8.5, "fee_drag_pct": 2.1},
        },
        provenance_ids=[prov.source_id],
    )
    return spec, prov

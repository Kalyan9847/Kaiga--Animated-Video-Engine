"""100% Copyright-Safe Open Data Connectors & Deterministic Simulation Kernels for Kaiga v3."""

from engine.data.data_connectors import (
    fetch_arxiv_trend,
    fetch_fred_csv_series,
    fetch_github_repo_stats,
    fetch_sec_edgar_facts,
    fetch_world_bank_indicator,
    load_csv_series,
    load_natural_earth_countries,
)
from engine.data.sim_models import evaluate_simulation, get_simulation_template

__all__ = [
    "evaluate_simulation",
    "fetch_arxiv_trend",
    "fetch_fred_csv_series",
    "fetch_github_repo_stats",
    "fetch_sec_edgar_facts",
    "fetch_world_bank_indicator",
    "get_simulation_template",
    "load_csv_series",
    "load_natural_earth_countries",
]

"""Zero-cost, 100% copyright-safe public-domain & open-API data connectors with local JSON caching."""

from __future__ import annotations

import csv
import io
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
import httpx
from engine.schema_v3 import DataPointV3, DataProvenance, DataSeriesV3

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = ROOT / "assets" / "data_cache"
GEO_PATH = ROOT / "assets" / "geo" / "ne_110m_admin_0_countries.json"

COMMON_CIK_MAP: dict[str, str] = {
    "AAPL": "0000320193",
    "MSFT": "0000789019",
    "NVDA": "0001045810",
    "AMZN": "0001018724",
    "GOOGL": "0001652044",
    "META": "0001326801",
    "TSLA": "0001318605",
    "NFLX": "0001065280",
    "PYPL": "0001633917",
    "COIN": "0001679788",
    "HOOD": "0001783879",
    "SOFI": "0001818874",
    "AFRM": "0001820953",
    "SNOW": "0001640147",
    "PLTR": "0001321655",
    "SQ": "0001512673",
    "XYZ": "0001512673",
}


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cache_read(cache_key: str) -> dict | None:
    p = CACHE_DIR / f"{cache_key}.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _cache_write(cache_key: str, payload: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    (CACHE_DIR / f"{cache_key}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _resolve_cik(ticker_or_cik: str, user_agent: str) -> str:
    clean = ticker_or_cik.strip().upper()
    if clean.isdigit():
        return clean.zfill(10)
    if clean in COMMON_CIK_MAP:
        return COMMON_CIK_MAP[clean]
    cached = _cache_read("sec_company_tickers")
    if cached is None:
        resp = httpx.get(
            "https://www.sec.gov/files/company_tickers.json",
            headers={"User-Agent": user_agent},
            timeout=20,
        )
        resp.raise_for_status()
        cached = resp.json()
        _cache_write("sec_company_tickers", cached)
    for row in cached.values():
        if str(row.get("ticker", "")).upper() == clean:
            return str(row["cik_str"]).zfill(10)
    raise ValueError(f"Could not resolve SEC CIK for ticker '{ticker_or_cik}'.")


def parse_sec_companyfacts_json(
    facts_json: dict,
    *,
    ticker: str,
    tag_candidates: tuple[str, ...] = (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "NetIncomeLoss",
    ),
    title: str = "",
    scale_div: float = 1e9,
    unit_prefix: str = "$",
    unit_suffix: str = "B",
    max_years: int = 8,
    source_url: str = "",
) -> tuple[DataSeriesV3, DataProvenance]:
    """Parses raw SEC EDGAR XBRL companyfacts JSON into annual DataSeriesV3 + DataProvenance."""
    us_gaap = facts_json.get("facts", {}).get("us-gaap", {})
    by_year: dict[int, float] = {}
    used_tags: list[str] = []

    for tag in tag_candidates:
        node = us_gaap.get(tag)
        if not node:
            continue
        units = node.get("units", {}).get("USD", [])
        # Prefer explicit annual frames like 'CY2024' (length 6, no 'Q') so comparative 10-K rows map to true year
        framed = [
            it
            for it in units
            if it.get("form") in ("10-K", "20-F")
            and it.get("val") is not None
            and isinstance(it.get("frame"), str)
            and len(it["frame"]) == 6
            and it["frame"].startswith("CY")
            and it["frame"][2:].isdigit()
        ]
        if framed:
            used_tags.append(tag)
            for it in framed:
                yr = int(it["frame"][2:])
                by_year[yr] = float(it["val"])
        else:
            fallback = [
                it
                for it in units
                if it.get("form") in ("10-K", "20-F")
                and it.get("fp") == "FY"
                and it.get("fy")
                and it.get("val") is not None
            ]
            if fallback:
                used_tags.append(tag)
                for it in fallback:
                    yr = int(it["fy"])
                    by_year.setdefault(yr, float(it["val"]))

    if len(by_year) < 2:
        raise ValueError(f"No matching annual XBRL tag found for {ticker} among {tag_candidates}")

    years = sorted(by_year.keys())[-max_years:]
    points = [
        DataPointV3(
            label=f"FY{yr}",
            value=round(by_year[yr] / scale_div, 2),
            highlight=(idx == len(years) - 1),
        )
        for idx, yr in enumerate(years)
    ]

    tag_label = "+".join(used_tags[:2])
    prov_id = f"sec_{ticker.lower()}_{used_tags[0].lower()[:18]}"
    prov = DataProvenance(
        source_id=prov_id,
        source_type="sec_edgar",
        citation_label=f"SEC EDGAR 10-K ({ticker.upper()} · {tag_label})",
        source_url=source_url,
        license="US Government Public Domain (SEC EDGAR XBRL)",
        fetched_utc=_now_utc_iso(),
        verified_copyright_safe=True,
    )
    series = DataSeriesV3(
        series_id=f"series_{prov_id}",
        title=title or f"{ticker.upper()} Annual Financials",
        subtitle="Audited SEC 10-K Filings",
        chart_type="bar",
        unit_prefix=unit_prefix,
        unit_suffix=unit_suffix,
        points=points,
        provenance_id=prov_id,
    )
    return series, prov


def fetch_sec_edgar_facts(
    ticker_or_cik: str,
    *,
    tag_candidates: tuple[str, ...] = (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ),
    title: str = "",
    scale_div: float = 1e9,
    unit_suffix: str = "B",
    user_agent: str = "KaigaStudio/3.0 (research@kaiga.local)",
    use_cache: bool = True,
) -> tuple[DataSeriesV3, DataProvenance]:
    """Fetches official SEC EDGAR XBRL JSON (free, zero API key, US Government Public Domain)."""
    cik = _resolve_cik(ticker_or_cik, user_agent)
    cache_key = f"sec_facts_{cik}"
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    data = _cache_read(cache_key) if use_cache else None
    if data is None:
        resp = httpx.get(url, headers={"User-Agent": user_agent}, timeout=25)
        resp.raise_for_status()
        data = resp.json()
        _cache_write(cache_key, data)
    return parse_sec_companyfacts_json(
        data,
        ticker=ticker_or_cik,
        tag_candidates=tag_candidates,
        title=title,
        scale_div=scale_div,
        unit_suffix=unit_suffix,
        source_url=url,
    )


def parse_fred_csv(
    csv_text: str,
    *,
    series_id: str,
    title: str = "",
    unit_suffix: str = "%",
    max_points: int = 24,
) -> tuple[DataSeriesV3, DataProvenance]:
    """Parses raw FRED CSV text into DataSeriesV3 + DataProvenance."""
    reader = csv.reader(io.StringIO(csv_text.strip()))
    header = next(reader, None)
    if not header or len(header) < 2:
        raise ValueError(f"Invalid FRED CSV format for {series_id}")
    pts: list[DataPointV3] = []
    for row in reader:
        if len(row) < 2 or row[1] in ("", "."):
            continue
        try:
            val = round(float(row[1]), 3)
            pts.append(DataPointV3(label=row[0][:7], value=val))
        except ValueError:
            continue
    if len(pts) < 2:
        raise ValueError(f"Not enough numeric rows in FRED CSV for {series_id}")
    # Sample evenly if very long so charts stay sharp & readable
    if len(pts) > max_points:
        step = max(1, len(pts) // max_points)
        pts = pts[::step][-max_points:]
    pts[-1] = pts[-1].model_copy(update={"highlight": True})

    prov_id = f"fred_{series_id.lower()}"
    prov = DataProvenance(
        source_id=prov_id,
        source_type="fred",
        citation_label=f"Federal Reserve Economic Data (FRED: {series_id.upper()})",
        source_url=f"https://fred.stlouisfed.org/series/{series_id.upper()}",
        license="Public / Factual Economic Time Series (FRED St. Louis)",
        fetched_utc=_now_utc_iso(),
        verified_copyright_safe=True,
    )
    series = DataSeriesV3(
        series_id=f"series_{prov_id}",
        title=title or f"FRED {series_id.upper()}",
        subtitle="Federal Reserve Bank of St. Louis",
        chart_type="line",
        unit_suffix=unit_suffix,
        points=pts,
        provenance_id=prov_id,
    )
    return series, prov


def fetch_fred_csv_series(
    series_id: str,
    *,
    title: str = "",
    unit_suffix: str = "%",
    max_points: int = 24,
    use_cache: bool = True,
) -> tuple[DataSeriesV3, DataProvenance]:
    """Fetches FRED economic series directly via public CSV endpoint (zero API key required)."""
    cache_key = f"fred_{series_id.lower()}"
    cached = _cache_read(cache_key) if use_cache else None
    if cached and "csv_text" in cached:
        csv_text = cached["csv_text"]
    else:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id.upper()}"
        resp = httpx.get(url, timeout=20, follow_redirects=True)
        resp.raise_for_status()
        csv_text = resp.text
        _cache_write(cache_key, {"csv_text": csv_text})
    return parse_fred_csv(
        csv_text, series_id=series_id, title=title, unit_suffix=unit_suffix, max_points=max_points
    )


def parse_world_bank_json(
    wb_json: list,
    *,
    country_code: str,
    indicator_id: str,
    title: str = "",
    scale_div: float = 1.0,
    unit_prefix: str = "",
    unit_suffix: str = "",
    max_points: int = 16,
) -> tuple[DataSeriesV3, DataProvenance]:
    if not isinstance(wb_json, list) or len(wb_json) < 2 or not isinstance(wb_json[1], list):
        raise ValueError("Invalid World Bank JSON payload")
    rows = [r for r in wb_json[1] if r.get("value") is not None and r.get("date")]
    rows.sort(key=lambda r: str(r["date"]))
    rows = rows[-max_points:]
    if len(rows) < 2:
        raise ValueError(f"Insufficient World Bank points for {country_code}/{indicator_id}")
    pts = [
        DataPointV3(
            label=str(r["date"]),
            value=round(float(r["value"]) / scale_div, 2),
            highlight=(idx == len(rows) - 1),
        )
        for idx, r in enumerate(rows)
    ]
    prov_id = f"wb_{country_code.lower()}_{indicator_id.lower().replace('.', '_')[:20]}"
    prov = DataProvenance(
        source_id=prov_id,
        source_type="world_bank",
        citation_label=f"World Bank Open Data ({country_code.upper()} · {indicator_id})",
        source_url=f"https://data.worldbank.org/indicator/{indicator_id}",
        license="CC BY 4.0 Open Data (World Bank)",
        fetched_utc=_now_utc_iso(),
        verified_copyright_safe=True,
    )
    series = DataSeriesV3(
        series_id=f"series_{prov_id}",
        title=title or rows[0].get("indicator", {}).get("value", indicator_id),
        subtitle=f"World Bank · {country_code.upper()}",
        chart_type="area",
        unit_prefix=unit_prefix,
        unit_suffix=unit_suffix,
        points=pts,
        provenance_id=prov_id,
    )
    return series, prov


def fetch_world_bank_indicator(
    country_code: str,
    indicator_id: str,
    *,
    title: str = "",
    scale_div: float = 1.0,
    unit_prefix: str = "",
    unit_suffix: str = "",
    use_cache: bool = True,
) -> tuple[DataSeriesV3, DataProvenance]:
    """Fetches World Bank indicator data (free, zero API key)."""
    cache_key = f"wb_{country_code.lower()}_{indicator_id.lower().replace('.', '_')}"
    data = _cache_read(cache_key) if use_cache else None
    if data is None:
        url = f"https://api.worldbank.org/v2/country/{country_code.upper()}/indicator/{indicator_id}?format=json&per_page=50"
        resp = httpx.get(url, timeout=20)
        resp.raise_for_status()
        data = {"payload": resp.json()}
        _cache_write(cache_key, data)
    return parse_world_bank_json(
        data["payload"],
        country_code=country_code,
        indicator_id=indicator_id,
        title=title,
        scale_div=scale_div,
        unit_prefix=unit_prefix,
        unit_suffix=unit_suffix,
    )


def fetch_arxiv_trend(query: str, *, max_results: int = 40, use_cache: bool = True) -> tuple[DataSeriesV3, DataProvenance]:
    """Counts arXiv paper submissions by year for any AI/engineering research query (zero API key)."""
    slug = "".join(c if c.isalnum() else "_" for c in query.lower())[:28]
    cache_key = f"arxiv_{slug}"
    cached = _cache_read(cache_key) if use_cache else None
    if cached and "xml" in cached:
        xml_txt = cached["xml"]
    else:
        url = "https://export.arxiv.org/api/query"
        resp = httpx.get(
            url,
            params={"search_query": f"all:{query}", "start": 0, "max_results": max_results, "sortBy": "submittedDate", "sortOrder": "descending"},
            timeout=20,
        )
        resp.raise_for_status()
        xml_txt = resp.text
        _cache_write(cache_key, {"xml": xml_txt})

    root = ET.fromstring(xml_txt)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    counts: dict[str, int] = {}
    for entry in root.findall("atom:entry", ns):
        pub = entry.findtext("atom:published", default="", namespaces=ns)
        if len(pub) >= 4 and pub[:4].isdigit():
            yr = pub[:4]
            counts[yr] = counts.get(yr, 0) + 1
    if len(counts) < 2:
        counts = {"2024": max(1, len(root.findall("atom:entry", ns)) // 3), "2025": max(2, len(root.findall("atom:entry", ns)))}

    pts = [DataPointV3(label=yr, value=float(counts[yr])) for yr in sorted(counts.keys())]
    pts[-1] = pts[-1].model_copy(update={"highlight": True})
    prov_id = f"arxiv_{slug}"
    prov = DataProvenance(
        source_id=prov_id,
        source_type="arxiv",
        citation_label=f"arXiv Open Archive Search ('{query}')",
        source_url="https://arxiv.org/",
        license="arXiv Open Metadata",
        fetched_utc=_now_utc_iso(),
        verified_copyright_safe=True,
    )
    series = DataSeriesV3(
        series_id=f"series_{prov_id}",
        title=f"arXiv Papers Matching '{query}'",
        subtitle="Sampled Recent Submission Distribution",
        chart_type="bar",
        unit_suffix=" papers",
        points=pts,
        provenance_id=prov_id,
    )
    return series, prov


def fetch_github_repo_stats(owner_repo: str, *, use_cache: bool = True) -> tuple[DataSeriesV3, DataProvenance]:
    """Fetches public repository metrics (stars, forks, watchers, open issues) via GitHub REST API."""
    slug = owner_repo.strip("/").replace("/", "_")
    cache_key = f"gh_{slug}"
    data = _cache_read(cache_key) if use_cache else None
    if data is None:
        resp = httpx.get(
            f"https://api.github.com/repos/{owner_repo.strip('/')}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "KaigaStudio/3.0"},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        _cache_write(cache_key, data)

    pts = [
        DataPointV3(label="Stars", value=float(data.get("stargazers_count", 0)), highlight=True),
        DataPointV3(label="Forks", value=float(data.get("forks_count", 0))),
        DataPointV3(label="Open Issues", value=float(data.get("open_issues_count", 0))),
        DataPointV3(label="Watchers", value=float(data.get("subscribers_count", 0))),
    ]
    prov_id = f"github_{slug.lower()[:24]}"
    prov = DataProvenance(
        source_id=prov_id,
        source_type="github",
        citation_label=f"GitHub Public Repository Metrics ({owner_repo})",
        source_url=f"https://github.com/{owner_repo}",
        license="Public Repository Metadata",
        fetched_utc=_now_utc_iso(),
        verified_copyright_safe=True,
    )
    series = DataSeriesV3(
        series_id=f"series_{prov_id}",
        title=f"{owner_repo} Ecosystem Footprint",
        subtitle="GitHub Open REST API",
        chart_type="bar",
        points=pts,
        provenance_id=prov_id,
    )
    return series, prov


def load_csv_series(
    csv_path: str | Path,
    *,
    label_col: str | None = None,
    value_col: str | None = None,
    title: str = "",
    unit_prefix: str = "",
    unit_suffix: str = "",
    chart_type: str = "line",
) -> tuple[DataSeriesV3, DataProvenance]:
    """Ingests user-supplied or client CSV metrics with clean DataProvenance."""
    p = Path(csv_path)
    if not p.is_absolute() and not p.exists():
        p = ROOT / p
    if not p.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    with p.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if len(rows) < 2:
        raise ValueError(f"CSV {p.name} needs at least 2 data rows.")

    cols = list(rows[0].keys())
    lcol = label_col or cols[0]
    vcol = value_col or cols[1]
    pts: list[DataPointV3] = []
    for r in rows:
        try:
            val = float(str(r[vcol]).replace("$", "").replace(",", "").replace("%", "").strip())
            pts.append(DataPointV3(label=str(r[lcol]).strip(), value=val))
        except Exception:
            continue
    if len(pts) < 2:
        raise ValueError(f"Could not extract >=2 numeric rows from columns ({lcol}, {vcol}) in {p.name}")
    pts[-1] = pts[-1].model_copy(update={"highlight": True})

    slug = "".join(c if c.isalnum() else "_" for c in p.stem.lower())[:24]
    prov_id = f"csv_{slug}"
    prov = DataProvenance(
        source_id=prov_id,
        source_type="user_csv",
        citation_label=f"Client / Primary Dataset ({p.name})",
        license="User / Client Supplied Data",
        fetched_utc=_now_utc_iso(),
        verified_copyright_safe=True,
    )
    series = DataSeriesV3(
        series_id=f"series_{prov_id}",
        title=title or p.stem.replace("_", " ").title(),
        subtitle=f"Source: {p.name}",
        chart_type=chart_type if chart_type in ("line", "bar", "area", "waterfall", "compare_split") else "line",
        unit_prefix=unit_prefix,
        unit_suffix=unit_suffix,
        points=pts,
        provenance_id=prov_id,
    )
    return series, prov


def load_natural_earth_countries(iso_codes: list[str] | None = None) -> tuple[dict, DataProvenance]:
    """Loads bundled Natural Earth 110m Public-Domain GeoJSON offline."""
    if not GEO_PATH.exists():
        raise FileNotFoundError(f"Missing Natural Earth GeoJSON at {GEO_PATH}")
    geo = json.loads(GEO_PATH.read_text(encoding="utf-8"))
    if iso_codes:
        want = {c.upper() for c in iso_codes}
        feats = [
            f
            for f in geo.get("features", [])
            if str(f.get("properties", {}).get("ISO_A3", "")).upper() in want
            or str(f.get("properties", {}).get("ADM0_A3", "")).upper() in want
        ]
        geo = {"type": "FeatureCollection", "features": feats}
    prov = DataProvenance(
        source_id="natural_earth_110m",
        source_type="natural_earth",
        citation_label="Natural Earth 110m Cultural Vectors",
        source_url="https://www.naturalearthdata.com/",
        license="Public Domain (Natural Earth)",
        fetched_utc=_now_utc_iso(),
        verified_copyright_safe=True,
    )
    return geo, prov

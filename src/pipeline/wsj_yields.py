"""
Fetch U.S. Treasury yield curve from live public sources.
Priority: Yahoo Finance (key points) → FRED CSV → Treasury.gov / WSJ → labeled fallback.
"""

import re
import json
from pathlib import Path
from datetime import datetime
import pandas as pd
import requests
from bs4 import BeautifulSoup

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DATA_DIR.mkdir(exist_ok=True)

WSJ_BONDS_URL = "https://www.wsj.com/market-data/bonds"

# Fallback static snapshot (last-resort only; always labeled)
# Updated 2026-12-16 from multiple public sources
FALLBACK_YIELDS = {
    "1M": 4.30,
    "3M": 4.39,
    "6M": 4.58,
    "1Y": 4.69,
    "2Y": 4.71,
    "3Y": 4.70,
    "5Y": 4.73,
    "7Y": 4.80,
    "10Y": 4.90,
    "20Y": 5.33,
    "30Y": 5.30,
    "as_of": "2026-12-16 (static fallback — live sources failed)",
    "source": "fallback_static"
}


def _fetch_yahoo_key_yields() -> dict:
    """Live key Treasury yields via yfinance. Returns partial dict or empty."""
    try:
        import yfinance as yf
    except ImportError:
        return {}
    mapping = {
        "^IRX": "3M",   # 13-week T-bill ≈ 3M
        "^FVX": "5Y",
        "^TNX": "10Y",
        "^TYX": "30Y",
    }
    out = {}
    as_of = None
    for ticker, mat in mapping.items():
        try:
            hist = yf.Ticker(ticker).history(period="5d")
            if hist is not None and not hist.empty:
                px = float(hist["Close"].dropna().iloc[-1])
                if 0 < px < 20:  # sanity
                    out[mat] = round(px, 3)
                    ts = hist.index[-1]
                    as_of = str(ts.date()) if hasattr(ts, "date") else str(ts)
        except Exception:
            continue
    if out:
        out["as_of"] = f"{as_of or datetime.now().strftime('%Y-%m-%d')} (Yahoo Finance live)"
        out["source"] = "yahoo_live"
    return out


def _fetch_fred_csv() -> dict:
    """FRED public CSV for fuller curve (usually T-1)."""
    series = {
        "DGS1MO": "1M",
        "DGS3MO": "3M",
        "DGS6MO": "6M",
        "DGS1": "1Y",
        "DGS2": "2Y",
        "DGS3": "3Y",
        "DGS5": "5Y",
        "DGS7": "7Y",
        "DGS10": "10Y",
        "DGS20": "20Y",
        "DGS30": "30Y",
    }
    out = {}
    latest_date = None
    for sid, mat in series.items():
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            lines = [ln.strip() for ln in r.text.splitlines() if ln.strip() and not ln.startswith("DATE")]
            for ln in reversed(lines):
                parts = ln.split(",")
                if len(parts) >= 2 and parts[1] not in (".", "", "NA"):
                    out[mat] = float(parts[1])
                    latest_date = parts[0]
                    break
        except Exception:
            continue
    if len(out) >= 4:
        out["as_of"] = f"{latest_date or 'FRED'} (FRED public CSV)"
        out["source"] = "fred_csv"
    return out


def fetch_treasury_cmt(year: int | None = None) -> dict:
    """Official daily Treasury par yield curve (may be JS-rendered / fragile)."""
    year = year or datetime.now().year
    url = (
        "https://home.treasury.gov/resource-center/data-chart-center/"
        f"interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value={year}"
    )
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(url, headers=headers, timeout=25)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    # More robust table detection
    table = soup.find("table")
    if table is None:
        raise ValueError("Treasury CMT table not found")
    rows = table.find_all("tr")
    if len(rows) < 2:
        raise ValueError("Treasury CMT table empty or JS-rendered")
    header = [th.get_text(" ", strip=True) for th in rows[0].find_all(["th", "td"])]
    last = [td.get_text(" ", strip=True) for td in rows[-1].find_all(["th", "td"])]
    raw = dict(zip(header, last))
    mapping = {
        "1 Mo": "1M", "3 Mo": "3M", "6 Mo": "6M", "1 Yr": "1Y",
        "2 Yr": "2Y", "3 Yr": "3Y", "5 Yr": "5Y", "7 Yr": "7Y",
        "10 Yr": "10Y", "20 Yr": "20Y", "30 Yr": "30Y",
    }
    yields = {}
    for src, dst in mapping.items():
        val = raw.get(src)
        if val and val not in ("N/A", "", "NA"):
            try:
                yields[dst] = float(val)
            except ValueError:
                continue
    if len(yields) < 5:
        raise ValueError(f"Insufficient Treasury yields: {raw}")
    yields["as_of"] = f"{raw.get('Date', '')} (Treasury.gov CMT)"
    yields["source"] = "treasury_cmt"
    return yields


def scrape_wsj_yields() -> dict:
    """Scrape current US Treasury yields from WSJ Bonds page."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    resp = requests.get(WSJ_BONDS_URL, headers=headers, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    text = soup.get_text(" ", strip=True)
    yields = {}
    patterns = {
        "30Y": r"30-Year Bond.*?(\d+\.\d{3})",
        "10Y": r"10-Year Note.*?(\d+\.\d{3})",
        "7Y":  r"7-Year Note.*?(\d+\.\d{3})",
        "5Y":  r"5-Year Note.*?(\d+\.\d{3})",
        "3Y":  r"3-Year Note.*?(\d+\.\d{3})",
        "2Y":  r"2-Year Note.*?(\d+\.\d{3})",
        "1Y":  r"1-Year Bill.*?(\d+\.\d{3})",
        "6M":  r"6-Month Bill.*?(\d+\.\d{3})",
        "3M":  r"3-Month Bill.*?(\d+\.\d{3})",
        "1M":  r"1-Month Bill.*?(\d+\.\d{3})",
    }
    for mat, pat in patterns.items():
        m = re.search(pat, text, re.IGNORECASE | re.DOTALL)
        if m:
            yields[mat] = float(m.group(1))
    if len(yields) >= 5:
        yields["as_of"] = datetime.now().strftime("%Y-%m-%d %H:%M") + " (WSJ live)"
        yields["source"] = "wsj_live"
        return yields
    raise ValueError("Insufficient yields parsed from WSJ")


def get_yield_curve() -> dict:
    """
    Return current yield curve + derived spreads.
    Prefers live sources; falls back only if all fail, with clear label.
    """
    y = {}
    # 1. Yahoo (most timely for key points)
    yahoo = _fetch_yahoo_key_yields()
    if yahoo:
        y.update(yahoo)
        print(f"Yahoo yields OK · {yahoo.get('as_of')}")
    # 2. FRED to fill gaps
    fred = _fetch_fred_csv()
    if fred:
        for k, v in fred.items():
            if k in ("as_of", "source"):
                continue
            if k not in y:
                y[k] = v
        if not y.get("as_of"):
            y["as_of"] = fred.get("as_of")
            y["source"] = fred.get("source")
        print(f"FRED yields filled · {fred.get('as_of')}")
    # 3. Official / WSJ if still thin
    if len([k for k in y if k not in ("as_of", "source")]) < 4:
        try:
            cmt = fetch_treasury_cmt()
            y.update(cmt)
            print(f"Treasury CMT OK · {cmt.get('as_of')}")
        except Exception as e:
            print(f"Treasury CMT failed ({e})")
            try:
                wsj = scrape_wsj_yields()
                y.update(wsj)
                print(f"WSJ OK · {wsj.get('as_of')}")
            except Exception as e2:
                print(f"WSJ scrape failed ({e2})")
    # 4. Last resort
    if len([k for k in y if k not in ("as_of", "source")]) < 4:
        print("All live sources failed — using labeled static fallback")
        y = FALLBACK_YIELDS.copy()

    # Derived spreads
    spreads = {}
    if "10Y" in y and "2Y" in y:
        spreads["10y2y"] = round(y["10Y"] - y["2Y"], 3)
    if "10Y" in y and "3M" in y:
        spreads["10y3m"] = round(y["10Y"] - y["3M"], 3)
    if "30Y" in y and "5Y" in y:
        spreads["30y5y"] = round(y["30Y"] - y["5Y"], 3)
    if "2Y" in y and "3M" in y:
        spreads["2y3m"] = round(y["2Y"] - y["3M"], 3)

    result = {
        "yields": {k: v for k, v in y.items() if k not in ("as_of", "source")},
        "spreads": spreads,
        "as_of": y.get("as_of", ""),
        "source": y.get("source", "fallback")
    }

    # Persist
    out = DATA_DIR / "yield_curve.json"
    with open(out, "w") as f:
        json.dump(result, f, indent=2)

    return result


if __name__ == "__main__":
    curve = get_yield_curve()
    print(json.dumps(curve, indent=2))

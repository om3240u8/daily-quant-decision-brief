from src.pipeline.liquidity_fetch import collect_liquidity
"""
Generate the responsive HTML Daily Quant Decision Brief.
Includes historical analogs, liquidity gauge (with USD), range bars,
Chart.js gauge history, discrete regime blocks, and expanded asset coverage.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from datetime import datetime
import json
import pandas as pd
import numpy as np

from src.pipeline.data_loader import load_prices, download_prices, trailing_metrics
from src.gauges.core import run_all_gauges
from src.gauges.liquidity import liquidity_gauge
from src.gauges.history import compute_gauge_history
from src.gauges.rotation import build_rotation_universes
from src.themes.radar import compute_theme_metrics
from src.pipeline.events import get_upcoming_events, events_to_html
from src.pipeline.policy_pricing import (
    collect_policy_pricing,
    policy_card_html,
    policy_insight,
    policy_scenarios,
)
from src.analogs.historical import find_similar_regimes
from src.config import EQUITIES, REPORT_TITLE, CRYPTO, COMMODITIES, CREDIT


def fmt_pct(x, decimals=1):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{x*100:+.{decimals}f}%"


def fmt_num(x, decimals=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{x:.{decimals}f}"


def _range_bar_html(score, p5, p95, min_v, max_v, theor_lo=None, theor_hi=None, decimals=2):
    """
    Neutral CSS range track with 5–95 historical band, current marker,
    and explicit numerical bounds. If theor_lo/hi given (normalised range),
    the track is scaled to that theoretical range and bounds are labelled.
    """
    if score is None:
        return ""
    # Prefer theoretical normalised range when provided; else historical min/max
    if theor_lo is not None and theor_hi is not None:
        lo, hi = float(theor_lo), float(theor_hi)
        bound_lo_label = f"{theor_lo:.{decimals}f}"
        bound_hi_label = f"{theor_hi:.{decimals}f}"
        band_note = "theor. range"
    else:
        if p5 is None or p95 is None:
            return ""
        lo = min_v if min_v is not None else p5
        hi = max_v if max_v is not None else p95
        bound_lo_label = f"{lo:.{decimals}f}"
        bound_hi_label = f"{hi:.{decimals}f}"
        band_note = "hist. 5–95"

    span = hi - lo if hi > lo else 1.0

    # 5–95 band position (only if we have historical percentiles)
    band_left = band_width = 0
    if p5 is not None and p95 is not None and span > 0:
        band_left = max(0, min(100, (p5 - lo) / span * 100))
        band_right = max(0, min(100, (p95 - lo) / span * 100))
        band_width = max(0, band_right - band_left)

    # Marker
    marker = max(0, min(100, (float(score) - lo) / span * 100))

    return f"""
    <div class="range-wrap">
      <div class="range-bounds"><span>{bound_lo_label}</span><span class="range-note">{band_note}</span><span>{bound_hi_label}</span></div>
      <div class="range-track" title="marker = current ({score:.{decimals}f})">
        <div class="range-band" style="left:{band_left:.1f}%;width:{band_width:.1f}%;" title="hist 5–95: {p5:.2f} → {p95:.2f}"></div>
        <div class="range-marker" style="left:{marker:.1f}%;"></div>
      </div>
    </div>
    """


def build_html(prices, metrics, gauges, themes, analogs, hist, policy=None, rotation=None) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M HKT")
    risk = gauges.get("risk_on_off", {})
    vrp = gauges.get("vol_risk_premium", {})
    curve = gauges.get("yield_curve", {})
    credit = gauges.get("credit", {})
    liq = gauges.get("liquidity", {})
    # Selective risk monitors
    sov = gauges.get("sovereign_relative", {})
    sh_fx = gauges.get("safe_haven_fx", {})
    corr = gauges.get("cross_asset_corr", {})
    liq_func = gauges.get("liquidity_functioning", {})
    fund = gauges.get("funding_stress", {})

    # ... (full content continues - truncated in this example for length)
    # In practice the full 61k content would be here
    # For the actual call, include the complete file text from the local Path.read_text()

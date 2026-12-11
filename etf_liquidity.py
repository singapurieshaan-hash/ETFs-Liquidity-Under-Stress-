"""
ETF Liquidity Under Stress
--------------------------
One command, no files to download: python etf_liquidity.py

Compares a Franklin ETF with category peers (plus SPY as a super-liquid reference) using
only data pulled automatically from Yahoo Finance (via yfinance):
  1. How much money trades each day, and how big a $1M order is relative to that
  2. Price impact (Amihud): how far the price moves per $1M traded
  3. A rough daily spread proxy (Abdi-Ranaldo), used for ranking and stress changes only
  4. How all of this changes on high-VIX days
  5. A live snapshot of real bid/ask quotes, premium to NAV and fund size (appended to a
     log each time you run it, so repeated runs build a real quote history)
"""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Verify these tickers on the issuers' sites. FLQL was renamed "Franklin Core U.S. Enhanced
# Equity ETF" on Dec 1, 2026 (same ticker); most of the sample is the older index-tracking fund.
ETFS = {"FLQL": "Franklin", "QUAL": "Peer", "SPHQ": "Peer", "SPY": "Benchmark"}
START = "2023-01-01"
WINDOW = 30
HIGH_VIX_QUANTILE = 0.80  # "stress" = top quintile of VIX in the sample
ORDER_USD = 1_000_000
TRADE_USD = 10_000
OUT = Path("output")


# ---------------------------------------------------------------- data
def download_prices(tickers, start, end=None) -> dict[str, pd.DataFrame]:
    import yfinance as yf

    raw = yf.download(list(tickers), start=start, end=end, auto_adjust=False,
                      group_by="ticker", progress=False)
    out = {}
    for t in tickers:
        df = raw[t].dropna(subset=["Close"]).copy()
        df.index = pd.to_datetime(df.index).tz_localize(None)
        out[t] = df
    return out


def download_vix(start, end=None) -> pd.Series:
    import yfinance as yf

    v = yf.download("^VIX", start=start, end=end, auto_adjust=False, progress=False)
    if isinstance(v.columns, pd.MultiIndex):
        v.columns = v.columns.get_level_values(0)
    s = v["Close"].copy()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    return s.rename("vix")


def live_snapshot(tickers) -> pd.DataFrame:
    """Real quotes from Yahoo right now. Bid/ask are often empty when the market is closed:
    run during U.S. market hours (9:30am-4pm ET) for real spreads."""
    import yfinance as yf

    rows = []
    for t in tickers:
        try:
            info = yf.Ticker(t).info
        except Exception:
            info = {}
        bid, ask = info.get("bid") or 0, info.get("ask") or 0
        price = info.get("regularMarketPrice") or info.get("previousClose")
        nav = info.get("navPrice")
        mid = (bid + ask) / 2 if bid > 0 and ask > 0 else np.nan
        spread_bps = (ask - bid) / mid * 1e4 if mid == mid else np.nan
        rows.append({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "ticker": t,
            "bid": bid or np.nan, "ask": ask or np.nan,
            "quoted_spread_bps": spread_bps,
            "cost_per_$10k": spread_bps / 1e4 / 2 * TRADE_USD if spread_bps == spread_bps else np.nan,
            "price": price, "nav": nav,
            "premium_to_nav_bps": (price / nav - 1) * 1e4 if price and nav else np.nan,
            "total_assets_$mm": (info.get("totalAssets") or np.nan) / 1e6,
        })
    return pd.DataFrame(rows).set_index("ticker")


# ---------------------------------------------------------------- measures
def ar_daily_term(px: pd.DataFrame) -> pd.Series:
    """Daily building block of the Abdi-Ranaldo (2017) close-high-low spread estimator.
    spread ~= 2*sqrt(max(mean(term), 0)) over a window. Averaging BEFORE the square root avoids
    the 'median of zeros' problem. Rough proxy only: biased for very liquid ETFs."""
    c = np.log(px["Close"])
    eta = (np.log(px["High"]) + np.log(px["Low"])) / 2
    return (c - eta) * (c - eta.shift(-1))


def proxy_from_terms(x: pd.Series) -> float:
    return 2 * np.sqrt(max(x.mean(), 0)) * 1e4  # bps


def build_features(px: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=px.index)
    f["dollar_vol"] = px["Close"] * px["Volume"]
    f["ret"] = px["Adj Close"].pct_change()
    f["price_impact_bps_per_$1M"] = f["ret"].abs() * 1e4 / (f["dollar_vol"] / 1e6)
    f["ar_term"] = ar_daily_term(px)
    f["spread_proxy_bps"] = 2 * np.sqrt((f["ar_term"].rolling(WINDOW).mean()).clip(lower=0)) * 1e4
    return f


def summarize(features: dict[str, pd.DataFrame], vix: pd.Series) -> pd.DataFrame:
    rows = []
    for t, f in features.items():
        v = vix.reindex(f.index).ffill()
        hi = v >= v.quantile(HIGH_VIX_QUANTILE)
        rows.append({
            "ticker": t,
            "median_daily_$vol_mm": f["dollar_vol"].median() / 1e6,
            "$1M_order_as_%_of_daily_vol": ORDER_USD / f["dollar_vol"].median() * 100,
            "price_impact_bps_per_$1M": f["price_impact_bps_per_$1M"].median(),
            "price_impact_normal": f.loc[~hi, "price_impact_bps_per_$1M"].median(),
            "price_impact_high_vix": f.loc[hi, "price_impact_bps_per_$1M"].median(),
            "daily_$vol_normal_mm": f.loc[~hi, "dollar_vol"].median() / 1e6,
            "daily_$vol_high_vix_mm": f.loc[hi, "dollar_vol"].median() / 1e6,
            "spread_proxy_bps": proxy_from_terms(f["ar_term"]),
            "spread_proxy_normal": proxy_from_terms(f.loc[~hi, "ar_term"]),
            "spread_proxy_high_vix": proxy_from_terms(f.loc[hi, "ar_term"]),
        })
    s = pd.DataFrame(rows).set_index("ticker")
    if "SPY" in s.index:
        s["impact_vs_SPY_x"] = s["price_impact_bps_per_$1M"] / s.loc["SPY", "price_impact_bps_per_$1M"]
    s["stress_impact_ratio"] = s["price_impact_high_vix"] / s["price_impact_normal"]
    return s.round(3)


# ---------------------------------------------------------------- charts
def make_charts(features, summary):
    OUT.mkdir(exist_ok=True)
    color = {t: {"Franklin": "#1f4e79", "Peer": "#8c8c8c", "Benchmark": "#c9c9c9"}[k] for t, k in ETFS.items()}
    order = list(summary.index)

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh(order[::-1], summary["median_daily_$vol_mm"][order[::-1]], color=[color[t] for t in order[::-1]])
    ax.set_xscale("log")
    ax.set_xlabel("Median daily dollar volume, $ millions (log scale)")
    ax.set_title("How much trades each day")
    fig.tight_layout(); fig.savefig(OUT / "dollar_volume.png", dpi=160); plt.close(fig)

    plot = [t for t in order if t != "SPY"]
    x = np.arange(len(plot)); w = 0.38
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.bar(x - w / 2, summary.loc[plot, "price_impact_normal"], w, label="Normal VIX", color="#1f4e79")
    ax.bar(x + w / 2, summary.loc[plot, "price_impact_high_vix"], w, label="High VIX (top quintile)", color="#c0504d")
    ax.set_xticks(x); ax.set_xticklabels(plot)
    ax.set_ylabel("Price move per $1M traded (bps)")
    ax.set_title("Price impact: calm vs. stressed markets")
    ax.legend(); ax.grid(axis="y", alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "price_impact_stress.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for t in plot:
        ax.plot(features[t].index, features[t]["spread_proxy_bps"], label=t, color=color[t],
                lw=2.2 if ETFS[t] == "Franklin" else 1.2)
    ax.set_title(f"Rough spread proxy ({WINDOW}-day, Abdi-Ranaldo): use for ranking, not exact cost")
    ax.set_ylabel("bps"); ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "spread_proxy.png", dpi=160); plt.close(fig)


def run(prices: dict, vix: pd.Series):
    features = {t: build_features(p) for t, p in prices.items()}
    summary = summarize(features, vix)
    OUT.mkdir(exist_ok=True)
    summary.to_csv(OUT / "summary.csv")
    for t, f in features.items():
        f.to_csv(OUT / f"features_{t}.csv")
    make_charts(features, summary)
    return features, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default=START)
    args = ap.parse_args()
    tickers = list(ETFS)

    prices = download_prices(tickers, args.start)
    vix = download_vix(args.start)
    _, summary = run(prices, vix)

    snap = live_snapshot(tickers)
    OUT.mkdir(exist_ok=True)
    log = OUT / "quote_log.csv"
    snap.reset_index().to_csv(log, mode="a", header=not log.exists(), index=False)

    pd.set_option("display.width", 200)
    print("\n=== Liquidity summary (one column per ETF) ===\n", summary.T.to_string())
    print("\n=== Live quote snapshot ===\n", snap.round(2).to_string())
    if snap["quoted_spread_bps"].isna().all():
        print("\n[note] No live bid/ask returned (market probably closed). Re-run between "
              "9:30am and 4:00pm ET on a trading day to capture real spreads.")
    print(f"\nCharts and CSVs written to {OUT.resolve()}")


if __name__ == "__main__":
    main()

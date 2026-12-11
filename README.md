# ETF Liquidity and Trading Cost Diagnostics

Compares a Franklin Templeton ETF with category peers on secondary-market trading cost, premium/discount to NAV, and creation/redemption activity, and asks how each changes when markets are stressed.

**Default funds (verify before running):** FLQL (Franklin U.S. Large Cap Multifactor Index ETF) vs. QUAL (iShares MSCI USA Quality Factor) and SPHQ (Invesco S&P 500 Quality). Confirm current tickers, names and index on each issuer's site. U.S.-listed U.S. equity funds are used on purpose: international ETFs have stale-NAV timing issues that make premium/discount misleading unless handled separately. To study a Japan ETF (e.g., FLJP vs. EWJ), edit `ETFS` at the top of the script and read the stale-NAV caveat below.

## Questions

1. How expensive is it to trade each fund, and how does that vary over time?
2. How far does market price drift from NAV, and is it worse on high-VIX days?
3. Do changes in shares outstanding (creations/redemptions) follow premiums and discounts?
4. How should a client trade this fund?

## Setup

```bash
pip install -r requirements.txt
```

## Data you need to download (free)

| Folder | Source | Columns (rename to exactly these) |
|---|---|---|
| (automatic) | yfinance: prices, volume, ^VIX | n/a |
| `data/nav/<TICKER>.csv` | Issuer fund page, NAV history | `Date, NAV` |
| `data/shares/<TICKER>.csv` | Issuer fund page, shares outstanding history | `Date, SharesOutstanding` |
| `data/issuer_spread/<TICKER>.csv` | Issuer fund page, 30-day median bid-ask spread history (convert % to bps) | `Date, MedianSpreadBps` |

NAV and shares files are optional; the script skips any analysis it lacks data for. The issuer spread file is optional but strongly recommended (see Limitations).

## Run

```bash
python etf_liquidity.py
```

Outputs go to `output/`: `summary.csv`, `premium_vs_flow_correlation.csv`, `spread_validation.csv`, per-ETF feature files, and three charts.

## Methodology

- **Spread estimate:** Corwin-Schultz (2012) high-low estimator on unadjusted daily highs and lows. Negative estimates set to zero. Cost of a $10,000 buy at the ask = half-spread x $10,000.
- **Price impact:** Amihud illiquidity = |daily return| / dollar volume (scaled per $1M).
- **Premium/discount:** close / NAV - 1.
- **Creation/redemption proxy:** daily % change in shares outstanding; Spearman correlation of premium/discount on day t with the change in shares at t to t+3.
- **Stress regime:** days when VIX is in the top quintile of the sample.

## Limitations (write these into the brief; they make the work credible)

- **The spread estimator is noisy and biased for very liquid ETFs.** Daily high-low data overstate spreads when true spreads are only a few bps; in a quick simulation I ran with a true 10 bp spread, the estimator read several times too high. Use it for relative comparison and changes over time, and use the issuer-published median spread for headline dollar costs. The validation table shows how far apart the two are; report that gap honestly.
- Closing NAV and closing price are not struck at the same instant, so small premiums/discounts can be timing noise.
- Shares outstanding is a proxy: it nets creations against redemptions, and issuers often report it with a lag, which is why the script tests several lags.
- Only a few funds and one sample period; correlations are descriptive, not causal.
- For international ETFs, NAV reflects foreign closing prices, so premium/discount partly reflects time-zone staleness rather than true mispricing.

## Deliverable: one-page brief ("How to trade FLQL")

One chart (`cost_per_10k.png` or `spread_over_time.png`), a three-row table, and three takeaways, for example:
1. Typical cost to buy $10,000 vs. peers (issuer spread) and what drives the difference.
2. What happens to spread and premium/discount when VIX is high, and what that means for order type and timing.
3. What the shares-outstanding data say about how creations/redemptions respond to dislocations.

Write the takeaways from your own results, not from this template.

## Resume entry (fill in real numbers after running)

> **ETF Liquidity and Trading Cost Analysis** | Python, pandas, NumPy, yfinance | GitHub
> - Compared FLQL with QUAL and SPHQ using [N] days of price, NAV and shares-outstanding data; estimated spreads with the Corwin-Schultz estimator and benchmarked against issuer-published spreads ([ratio/finding]).
> - Measured premium/discount to NAV and tested whether changes in shares outstanding follow price dislocations; found [result], with spreads [X]x wider on high-VIX days.
> - Wrote a one-page client brief on how to trade FLQL cost-effectively, quantifying the cost of a $10,000 purchase vs. peers.

# ETF Liquidity Under Stress

Compares Franklin's FLQL with competing ETFs (QUAL, SPHQ) and SPY as a super-liquid reference, using only data the script downloads from Yahoo Finance. Nothing to find or paste.

```bash
pip install -r requirements.txt
python etf_liquidity.py
```

Outputs go to `output/`: `summary.csv`, per-ETF feature files, three charts, and `quote_log.csv`. Run the script a few times during U.S. market hours (9:30am to 4:00pm ET) so it captures real bid/ask quotes; each run appends to the log.

## Questions
1. How much trades each day, and how large is a $1M order relative to that?
2. How far does the price move per $1M traded (Amihud price impact)?
3. How do these change on high-VIX days (top quintile of VIX in the sample)?
4. What do real quoted bid/ask spreads look like right now?

## Results (daily data from 2023-01-01, run December 2026)

| Fund | Median daily $ volume ($M) | $1M order as % of daily volume | Price impact (bps per $1M) | Price impact, high-VIX / normal |
|---|---|---|---|---|
| FLQL | 2.45 | 40.8% | 18.3 | 1.74x |
| QUAL | 187.5 | 0.53% | 0.24 | 1.29x |
| SPHQ | 65.9 | 1.52% | 0.81 | 1.36x |
| SPY | 35,647 | 0.003% | 0.001 | 1.45x |

- FLQL trades roughly 75x less dollar volume than QUAL, so a $1M order is a large share of its day.
- A $1M trade moves FLQL's price far more than its peers', and the gap widens in high-VIX periods.

                **Price impact, calm vs. stressed markets**
![Price impact: calm vs. high-VIX days](output/price_impact_stress.png)

## Measures
- **Dollar volume and order size:** median daily dollars traded (close x volume); $1M as a % of that.
- **Price impact (Amihud):** median absolute daily return in bps per $1M traded.
- **Spread proxy (Abdi-Ranaldo):** rough estimate from daily close, high and low. Included for ranking only; not used for any cost claim.
- **Live quotes:** bid, ask, quoted spread, cost to buy $10,000 (half the spread), premium to NAV and fund size from Yahoo at run time.

## Limitations
- Daily high/low data cannot give reliable spread levels for very liquid ETFs (in testing, both common daily estimators read well above the true spread). This is why the headline numbers are volume and price impact, and real spreads come from live quotes.
- Price impact also rises on volatile days because prices move more, not only because trading is harder, so "rose in stress" is the careful reading, not "liquidity dried up".
- Yahoo volume is consolidated daily volume; figures are approximate.
- Live bid/ask is a snapshot, often empty outside market hours; premium to NAV is a single current reading, not a history.
- This covers secondary-market (exchange) trading only. It does not analyze creations and redemptions, which need issuer NAV and shares-outstanding history.
- FLQL was renamed Franklin Core U.S. Enhanced Equity ETF on December 1, 2026 (same ticker); most of the sample is the earlier index-tracking fund.
- Few funds, one sample period; descriptive, not causal.

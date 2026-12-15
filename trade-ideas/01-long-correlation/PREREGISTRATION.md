# Pre-registration — additional signals for Trade Idea #01

*Written and committed before any of the three signals below was computed. Results are appended at the bottom afterwards, whatever they are.*

## Why this file exists
Searching for signals until one works guarantees a false discovery. This test is therefore limited to three candidates, each with a mechanism, a threshold and an expected sign fixed in advance, one primary outcome, and one decision rule corrected for the three tests.

## Primary outcome
P&L of buying 3M correlation at COR3M on the point-in-time basket (top 50 US companies of each day, frozen at entry, index-based realized correlation): `corr_pnl_pit`. Sample: COR3M history ∩ CRSP file (2006–2025).

Secondary outcomes, reported but not used for the decision: P&L of buying 1M variance at the VIX; frequency of a ≥10% S&P 500 fall within 63 days.

## Candidates
Percentiles are expanding (past only, minimum 504 days), as everywhere in the notebook.

| # | Signal ON when | Mechanism | Expected sign |
|---|---|---|---|
| C1 | COR3M minus trailing 3M realized correlation (point-in-time) is at or below its 20th percentile | The correlation risk premium is the price of the insurance; when implied is low relative to realized, the insurance is cheap | Higher correlation P&L than base |
| C2 | 21-day change in the Moody's Baa minus 10-year Treasury spread (FRED `BAA10Y`) at or above its 80th percentile **and** VIX at or below its median | Credit stress that equity volatility has not priced yet | Higher correlation P&L than base |
| C3 | VIX3M / VIX at or above its 80th percentile | Steep volatility term structure: spot volatility is low relative to what is expected later, so short-dated insurance is cheap | Higher correlation P&L than base |

## Decision rule
A candidate is retained only if all three hold:
1. one-sided time-shift test p-value on the primary outcome ≤ 0.05 / 3 = 0.0167 (Bonferroni);
2. signal-day mean above the mean on days with the same COR3M level (quintile of the past-only percentile);
3. leaving out any one episode, the signal-day mean stays above the all-day mean.

No threshold, window or definition will be changed after seeing the results. If none passes, the conclusion is that none of the three adds anything, and no further candidate is tried on this sample.

## Results
Run on 2026-11-10, data as of 2026-11-09, after the pre-registration commit. Correlation P&L in correlation points per trade, variance P&L in vol points.

| # | Days ON | Episodes | Correlation P&L: signal / all days / same COR3M level | Shift-test p (bar: 0.0167) | Signal minus all days, 95% interval | Worst leave-one-episode-out mean | Variance P&L: signal / all days (p) | ≥10% fall: signal / all days |
|---|---|---|---|---|---|---|---|---|
| C1 implied minus realized low | 747 | 19 | -6.2 / -4.8 / -5.4 | 0.69 | -5.3 to +2.5 | -8.1 | -3.54 / -1.71 (0.87) | 19% / 16% |
| C2 credit widening, VIX low | 195 | 27 | -3.4 / -4.2 / -4.7 | 0.41 | -4.0 to +5.2 | -4.7 | -1.91 / -2.56 (0.22) | 12% / 14% |
| C3 steep VIX term structure | 1475 | 33 | -6.0 / -4.8 / -4.3 | 0.82 | -3.8 to +1.4 | -6.9 | -2.61 / -1.80 (0.81) | 9% / 14% |

**None of the three candidates is retained.** None meets the first criterion; C1 and C3 are worse than a random day, against the expected sign. As stated above, no further candidate is tried on this sample.

For reference, the original sector-dispersion signal on the same outcome: +2.4 / -4.2 / -2.2, shift-test p 0.03 (0.15 after a correction for five outcomes), worst leave-one-episode-out mean -0.7.


## Amendment — a second, separate protocol: search with a holdout
*Written and committed before this search was run on real data.*

The statement above ("no further candidate is tried on this sample") applied to hand-picked candidates judged on the whole sample. A wider search is legitimate only if the sample used to choose a signal is not the one used to judge it. Protocol:

* **Family.** Eleven indicators, as past-only expanding percentiles: sector dispersion, sector correlation, point-in-time stock dispersion and correlation, VIX, COR3M, VIX3M/VIX, COR3M minus trailing realized correlation, 21-day change in the Baa–Treasury spread, 21-day S&P 500 return, 21-day S&P 500 realized volatility. Each is taken "high" (≥ 80th percentile) or "low" (≤ 20th), alone or in pairs.
* **Discovery sample.** Start of COR3M to 2016-12-31, minus the last 63 trading days. Score: signal-day mean of the primary outcome minus the mean on days with the same COR3M level, divided by its standard error computed with the number of episodes. Minimum 100 signal days and 8 episodes.
* **Validation sample.** 2017-01-01 onwards. Only the top-ranked candidate is tested, once. It is retained if the one-sided time-shift test p-value is ≤ 0.05, the edge over days with the same COR3M level is positive, and the signal-day mean stays above the all-day mean when any one episode is left out.
* **Known weakness.** The validation years were already looked at for the sector signal, the stock signal and C1–C3 above, so the holdout is clean for the selection but not untouched. Its power is low (nine years).
* This is the last search on this sample. Its result is reported in the README, whatever it is.

## Result of the search with a holdout
242 candidates were scored on 2006–2016. The top-ranked one, "COR3M high AND VIX3M/VIX low", fired in only 2 episodes after 2016 (shift-test p = 0.51) and is **not retained**. All ten best candidates keep a positive edge after the split and "VIX3M/VIX low" appears in eight of them. That pattern was not the designated test, so it is a lead, not a result. The two protocols below are the only legitimate ways left to test it; both were written before any of their data was looked at.

## Protocol 3 — forward test on the US market
* **Rule.** ON when VIX3M / VIX is at or below the 20th percentile of its own past (expanding, minimum 504 days, Yahoo history from 2006, i.e. exactly the series used in the search).
* **Start.** 2026-11-11. Nothing before that date counts.
* **Log.** `forward_log.py` appends one row per trading day to `forward_log.csv` (VIX, VIX3M, ratio, percentile, ON/OFF, COR3M) and never rewrites a row. The scheduled workflow commits it, so each row carries a public timestamp.
* **Primary outcome.** P&L of buying 3M correlation at COR3M on the point-in-time basket, as in the notebook; compared with days at the same COR3M level over the same forward period.
* **Evaluation.** Once, when ten completed episodes have accumulated after the start date, or on 2029-12-31 at the latest. Retained if the one-sided time-shift test p-value is ≤ 0.05, the edge over the same COR3M level is positive, and it survives leaving any one episode out.

## Protocol 4 — out-of-sample test on the euro area
* **Rule.** ON when VSTOXX 90 days / VSTOXX 30 days is at or below the 20th percentile of its own past (expanding, minimum 504 days).
* **Primary outcome.** P&L of buying 3M implied correlation on the EURO STOXX 50: implied correlation computed with the COR formula from 3M at-the-money implied volatilities of the index and of its constituents (weights and membership of each date), against the realized correlation of the basket frozen at entry over the next 63 trading days. Benchmark: days in the same quintile of implied correlation.
* **Fallback, fixed now.** If constituent implied volatilities cannot be obtained, the primary outcome becomes the P&L of buying 1M variance at the VSTOXX 30 days, against days in the same VSTOXX quintile. The fallback is weaker (it is not a correlation trade) and will be labelled as such.
* **Sample.** All available history, taken whole; no split, no threshold change.
* **Decision.** Same three criteria as protocol 3. One test, reported whatever it gives.

### Protocol 4 — amendment before running (public data only)
*Written after checking which public files exist and what dates they cover, and before computing any outcome.*

No Bloomberg access, and no public history of single-stock implied volatilities in Europe: the **fallback outcome applies** (P&L of buying 1M variance at the VSTOXX, against days in the same VSTOXX quintile). Three deviations from the text above, imposed by the data:

1. **Sources.** STOXX public files: `h_vstoxx.txt` (VSTOXX and its sub-indices, 1999-01-04 to 2016-02-12) and `hbrbcpe.txt` (EURO STOXX 50 price index, to 2016-10-04).
2. **Term structure.** The 90-day main index is not in the public file. The ratio is the **3-month sub-index (V6I3) over the VSTOXX (V2TX)**.
3. **Sample.** It ends in February 2016 because the public file stops there. It overlaps the discovery years of the US search, and European and US volatility move together, so this is a different market but not an independent period.

Everything else is unchanged: ON at or below the 20th past-only percentile (minimum 504 days), realized variance over the next 21 trading days, one-sided time-shift test at 5%, positive edge over the same VSTOXX quintile, and survival when any one episode is left out. One run.

### Protocol 4 — result
Run once on 2026-11-11, after the amendment commit. Sample 2000-12-20 to 2016-01-13: 3,771 days, rule ON on 233 days in 41 episodes. P&L of buying 1M variance at the VSTOXX, in vol points per trade.

| Criterion | Result | Met? |
|---|---|---|
| Time-shift test, one-sided | signal +1.37 vs all days -2.24, p = 0.007 (0.009 in a first run with a different random seed) | yes |
| Edge over the same VSTOXX quintile | +1.37 vs -2.81 | yes |
| Survives leaving any one episode out | worst case -3.0, below the all-day mean | **no** |

**Not retained.** The day-weighted average is carried by a single episode; averaged per episode the P&L is -3.8 and only 7 of 41 episodes are positive. Buying variance when the term structure is flat or inverted lost money most of the time and paid very large in one crisis. That is the profile of crash insurance bought late, not of a timing signal.

Status of the lead after protocols 2 and 4: suggestive on day-weighted averages in two markets, not robust to removing one episode in Europe, not testable on correlation itself outside the US. Protocol 3 (forward test) remains open.

## Protocol 5 — the other side: selling the premium with a term-structure switch
*Written on 2026-11-11, before computing any figure of this protocol.*

**Why.** Every test above looked for the right moment to *buy* correlation or variance. The most stable figures of the whole study are the benchmarks: buying 1M variance at the VIX every day, or 3M correlation at COR3M every day, loses on average. The seller collects that premium and carries the crash risk. This protocol tests the seller's side, with one rule to stand aside.

* **Trade.** Sell 1M S&P 500 variance at the VIX, one tranche of 1/21 unit of vega notional per trading day. P&L of a tranche in vol points: (VIX² − realized variance over the next 21 trading days) / (2 × VIX), zero-mean realized variance, 252-day annualization. This is backtest A of the notebook with the sign reversed.
* **Switch.** No new tranche on a day when, at the previous close, VIX3M / VIX was at or below the 20th percentile of its own past (expanding, minimum 504 days, Yahoo history from 2006). It is the rule of protocol 3, unchanged, used as an OFF signal for the seller.
* **Primary version.** Entry filter only: tranches already sold are held to expiry.
* **Benchmark.** The same ladder sold every day, over the same dates.
* **Sample.** From the first day the percentile exists to the last day with a completed 21-day outcome. Taken whole.
* **Decision.** The switch is retained only if all four hold:
  1. the maximum drawdown of the daily marked ladder is at least one third smaller than for the every-day seller;
  2. annual P&L divided by maximum drawdown is higher than for the every-day seller;
  3. the seller's P&L per tranche on OFF days is lower than on all days, one-sided time-shift test p ≤ 0.05 (2,000 circular shifts of at least 252 days, seed 7);
  4. leaving out any one OFF episode (episodes separated by 21 trading days), the seller's average on the remaining OFF days stays below the all-day average.
* **Reported, not used to decide.** Annual P&L, worst tranche, time in the market, P&L in the stress windows of the notebook, the number of OFF episodes in which selling would have lost money, and three variants: thresholds of 10% and 30%, the switch read the same day instead of the day before, and closing open tranches at their approximate mark on the first OFF day (realized variance so far plus VIX² for the remaining days, no bid-offer). None of these variants can rescue a failed primary test.
* **Known weaknesses, stated now.** (a) The switch was found on these same years (protocol 2), on the buyer's correlation P&L: this is not an out-of-sample test, and the forward log of protocol 3 remains the only clean evidence. (b) VIX² is not an executable variance strike and the seller gets the bid; no costs are modelled. (c) The curve usually inverts after volatility has already jumped, when variance is expensive: the naive high-VIX rule of the README shows that buying then is a bad trade, so the switch may well take the seller out at the wrong time. (d) Only the index-variance leg is tested; selling correlation itself (long dispersion) needs single-stock implied volatilities that are not public.
* One run, reported whatever it gives.

### Protocol 5 — result
Run on 2026-11-11, after the protocol commit, on Yahoo data cut at 2026-11-09 (the date of the published levels). The run executed section 6C of the notebook unchanged; a second execution with the same data and seed, made only to reword the generated paragraph, returned identical figures. Sample 2008-07-17 to 2026-11-09: 4,587 days, switch OFF on 544 days in 53 episodes (12% of the time). Check against the published tables: the every-day ladder since 2001-01-22 gives 649.2 vol pts in total and 25.22 a year, the figures of backtest A with the sign reversed.

| | P&L per year (vol pts) | Max drawdown | P&L per year / max drawdown | Worst tranche |
|---|---|---|---|---|
| Sell every day | +21.2 | -173.8 | 0.12 | -252.2 |
| Sell with the switch | +22.9 | -111.6 | 0.21 | -252.2 |

| Criterion | Result | Met? |
|---|---|---|
| 1. Max drawdown at least one third smaller | -173.8 → -111.6 (-36%) | yes |
| 2. P&L per year / max drawdown higher | 0.12 → 0.21 | yes |
| 3. Seller's P&L per tranche lower on OFF days, time-shift p ≤ 0.05 | -1.19 vs +1.80 on all days, p = 0.051 | **no** |
| 4. Still lower leaving any one OFF episode out | worst case +1.44 vs +1.80 | yes |

**Not retained.** Three criteria are met and the third is missed by one thousandth, inside the Monte-Carlo error of a p-value drawn from 2,000 shifts (about ±0.005). The rule was "all four", so the switch fails as written and no other seed or number of draws was tried. Three things temper the three criteria that pass: the switch was found on these same years; selling on OFF days lost money in only 4 of 53 episodes (the average per episode is +4.8), so the benefit comes from a handful of crises; and the worst tranche is identical with and without the switch, because the crash hits tranches sold before the curve inverts. The variant that closes open tranches on the first OFF day shows a maximum drawdown of -37.5, but it assumes closing at VIX² with no bid-offer in the middle of a crash and was declared in advance as unable to rescue the test.

What stands: the every-day seller's premium (+21.2 vol pts a year on this sample, with a -173.8 drawdown) and, before costs, a smaller drawdown with the switch. What does not: a validated rule to stop.

**Forward evaluation, fixed now.** The log of protocol 3 records this same rule from 2026-11-11. At the evaluation date of protocol 3, the four criteria above will be computed for the seller on the forward days only, once.

### Protocol 5 — note on later runs of the notebook
The notebook was run again the same day on data to 2026-11-10, one trading day more than the registered run. The four figures of the table are unchanged to the digits shown, except the time-shift p-value: 0.050 instead of 0.051, which on its own would meet criterion 3. That does not change the verdict. The protocol allowed one run, and a result that crosses the bar with one more day of data, by one thousandth and inside the Monte-Carlo error, is a result on the bar. The registered verdict (**not retained**) is now written in the notebook's configuration (`SELL_REGISTERED`), so later runs report their own p-value next to it without overwriting it.

## Protocol 6 — long dispersion measured with the Cboe Dispersion Index
*Written on 2026-11-12, before downloading the DSPX history or computing any figure of this protocol.*

**Why.** Protocol 5 could only test the index-variance leg, for lack of a public history of single-stock implied volatilities. The Cboe S&P 500 Dispersion Index (DSPX) fills that gap in aggregate: by its methodology, DSPX² is the weighted average 30-day expected variance of the basket's stocks minus VIX². That is the strike of a variance dispersion trade (long single-stock variance, short index variance), which is the seller's side of correlation.

* **Trade.** Long dispersion, one tranche per trading day, held 21 trading days. P&L of a tranche, in dispersion points: (realized dispersion² − DSPX²) / (2 × DSPX), with realized dispersion² = weighted average of the stocks' realized variances minus the realized variance of the S&P 500 over the next 21 trading days (zero-mean, 252-day annualization). Days with DSPX at zero are skipped.
* **Realized basket.** The 200 largest US companies by previous-day CRSP capitalization, weights frozen on the entry day; a name without a full 21-day window is dropped and the weights renormalized. This is a proxy: the DSPX basket is the subset of S&P 500 stocks with liquid options, weighted by float.
* **Sample.** From the first DSPX value (2014-06-19) to the last day with a completed outcome in the CRSP file. Taken whole.
* **Decision.** "Long dispersion earned a premium" is retained only if all three hold:
  1. the average P&L per tranche is positive, with a 95% stationary-bootstrap interval that excludes zero (1,000 draws, mean block 63 days, seed 7);
  2. the average is also positive with the 50 largest companies instead of 200;
  3. leaving out any one calendar year, the average stays positive.
* **Reported, not used to decide.** P&L per year and maximum drawdown of the daily ladder (tranches marked only at expiry), worst tranche, share of positive tranches, the same figures for the seller of 1M index variance at the VIX over the same dates, the correlation between the two, and the P&L in the stress windows of the notebook.
* **Known weaknesses, stated now.** (a) DSPX was launched in September 2023: earlier values are back-tested by Cboe. (b) The realized basket is not the DSPX basket; leaving out the smaller, more volatile S&P 500 names should understate realized dispersion, which works against the trade. (c) DSPX is built from option mid-quotes with the VIX method: it is not an executable strike, single-stock variance is costly to trade, and no cost is modelled. (d) The horizon is 21 trading days against 30 calendar days for the index. (e) About eleven years, with few crises.
* One run, reported whatever it gives. The verdict will be recorded in the notebook's configuration, as for protocol 5.

### Protocol 6 — result
Run on 2026-11-12, after the protocol commit, on the DSPX history published by Cboe and the CRSP file to 2025-12-31. Sample 2014-06-19 to 2025-12-01, 2,880 days. One tranche checked by hand against the code (2019-03-15). A second execution with the same data and seed, made only to reword the generated paragraph, returned identical figures.

| Criterion | Result | Met? |
|---|---|---|
| 1. Average P&L per tranche positive, 95% interval excluding zero | -1.15 dispersion pts (-1.93 to -0.24) | **no** |
| 2. Also positive with the 50 largest companies | -2.08 | **no** |
| 3. Still positive leaving out any one calendar year | worst case -1.64 (without 2020) | **no** |

**Not retained.** Long dispersion struck at DSPX lost on average: -13.4 dispersion pts a year on the daily ladder, 27% of tranches positive, a loss in 11 calendar years out of 12. The only winning year is 2020 (+3.90 per tranche; +15.4 over the COVID window, when the seller of index variance lost 99.0). Its tranche P&L has a correlation of -0.65 with short index variance: on this measure long dispersion behaves like insurance, not like a premium.

Two reservations. The average rises with the breadth of the realized basket (-2.08 with 50 names, -1.15 with 200), so the proxy basket explains part of the shortfall and the true figure for the DSPX basket is probably less negative; the sign is not established beyond doubt. And DSPX is a variance strike over 30 days, which includes the price of each stock's tails, whereas the COR3M figure of the README uses at-the-money volatilities over 3 months: the two do not measure the same trade. The verdict is recorded in the notebook's configuration (`DISP_REGISTERED`).

## Protocol 7 — the seller's large losses: seeing them coming, or surviving them
*Written on 2026-12-15, before computing any figure of this protocol.*

**Why.** The seller of 1M index variance is paid on average and loses several years of premium in a crash. Protocol 5 tested one rule to stand aside and found that it only acts once the crash has started. This protocol asks the question three ways: can a signal warn of a large loss (A), does a sizing rule that predicts nothing limit it (B), and does long dispersion, which paid in the 2020 crash, work as a hedge (C).

* **Trade.** Sell 1M S&P 500 variance at the VIX, one tranche a day, as in protocol 5. P&L of a tranche in vol points: (VIX² − realized variance over the next 21 trading days) / (2 × VIX).
* **Large loss.** A tranche whose realized volatility over the next 21 trading days is at least 1.5 times the VIX at which it was sold.
* **Ladders.** Tranches of 1/21 unit a day, each booked at its expiry. Drawdowns measured this way ignore the mark-to-market inside the life of a tranche and are therefore understated, equally for every variant.

**A. Three warning signals**, fixed now, each read at the previous close, with percentiles on the signal's own past (expanding, minimum 504 days):
  1. *Low VIX*: VIX at or below its 20th percentile.
  2. *Credit*: the 21-day change in the Baa-minus-10-year spread (FRED BAA10Y) at or above its 80th percentile.
  3. *Realized above implied*: the ratio of 5-day realized volatility to the VIX at or above its 80th percentile.

  Sample: every day on which the three signals exist, to the last completed outcome. A signal is retained only if all three hold: (i) large losses are at least 1.5 times as frequent on its ON days as on all days; (ii) counted by episode (a new episode after 21 trading days OFF), the share of episodes whose first day is followed by a large loss exceeds the daily base rate, one-sided binomial p ≤ 0.0167; (iii) the seller's average P&L is lower on ON days than on all days, time-shift test p ≤ 0.0167 (2,000 circular shifts of at least 252 days, seed 7). The 0.0167 bar is 5% divided by the three signals. Reported, not decisive: the ladder that sells nothing on ON days.

**B. Sizing without prediction.** Each tranche is sized in proportion to the VIX at which it is sold, divided by the average VIX of the past (expanding, same minimum): smaller when volatility is low, which is when the worst tranches are sold. Retained only if annual P&L divided by maximum drawdown is higher than for constant size on the whole sample and on each of its two halves.

**C. Long dispersion as a hedge.** One unit of the seller's tranche plus one unit of the long-dispersion tranche of protocol 6 (same definitions, 200-company basket, same days). Retained only if annual P&L divided by maximum drawdown is higher than for the seller alone on the whole sample and on each of its two halves.

* **Known weaknesses, stated now.** (a) Every year of this sample has already been examined in the earlier protocols; nothing here is out of sample. For part C the average P&L of both legs is already known from protocol 6 (+1.46 and −1.15 per tranche), so only the drawdown comparison is new. (b) Large losses cluster in a handful of crises: episode counts will be small. (c) No costs; VIX² and DSPX are not executable strikes. (d) Three signals, two rules: five chances to find something.
* One run, reported whatever it gives. Verdicts will be recorded in the notebook's configuration.

### Protocol 7 — result
Run on 2026-12-15, after the protocol commit, on Yahoo, FRED and Cboe data cut at 2026-11-10 (the date of the published levels) and the CRSP file to 2025-12-31. Sample 1992-01-30 to 2026-10-12, 8,736 days. A first attempt stopped before computing anything, because the VIX download had come back empty; a second execution with the same data and seed, made only to add one sentence to the generated paragraph, returned identical figures. Large losses: 235 days (2.7%), in 18 episodes.

| A. Signal | Large losses, ON days vs all days | Episodes followed by a large loss | Seller's P&L per tranche, ON vs all | Retained? |
|---|---|---|---|---|
| Low VIX | 3.2% vs 2.7% (1.20×) | 0 of 31 (p = 1.000) | +2.00 vs +2.55 (p = 0.229) | **no** |
| Credit spread widening | 5.4% vs 2.7% (2.02×) | 2 of 90 (p = 0.700) | +0.82 vs +2.55 (p = 0.022) | **no** |
| Realized above implied | 4.0% vs 2.7% (1.49×) | 3 of 110 (p = 0.571) | +1.51 vs +2.55 (p = 0.012) | **no** |

| | P&L per year | Max drawdown | P&L per year / max drawdown | First half | Second half | Retained? |
|---|---|---|---|---|---|---|
| B. Constant size | +30.6 | -162.6 | 0.19 | 0.30 | 0.16 | |
| B. Sized by the VIX | +33.6 | -200.0 | 0.17 | 0.19 | 0.15 | **no** |
| C. Seller alone (2014–2025) | +17.1 | -162.6 | 0.10 | 0.85 | 1.02 | |
| C. Seller plus long dispersion | +3.7 | -124.9 | 0.03 | 0.02 | 0.81 | **no** |

**Nothing is retained.** A: credit-spread widening and realized-above-implied do coincide with more large losses and with a lower P&L for the seller, but almost none of their episodes begins before a large loss (2 of 90, 3 of 110): they are ON during a crisis, not ahead of it. Selling nothing on their ON days would have raised P&L per year over maximum drawdown from 0.19 to 0.30, a figure reported but not part of the criteria, and found on years already examined. Low VIX warns of nothing. B: sizing by the VIX makes the seller larger exactly when a crisis is under way and deepens the drawdown. C: long dispersion cuts the drawdown from -162.6 to -124.9 but costs four fifths of the premium. The verdicts are recorded in the notebook's configuration (`LOSS_REGISTERED`).

## Protocol 8 — the credit rule on another market, and in the forward log
*Written on 2026-12-15, before downloading the euro-area files for this purpose or computing any figure of this protocol.*

**Why.** Protocol 7 retained nothing, but one reported figure stood out: selling no variance on days when credit spreads were widening took the US seller's P&L per year over maximum drawdown from 0.19 to 0.30. That figure was not a criterion and came from years already examined. This protocol tests the same rule, unchanged, where it was not found.

* **Trade.** Sell 1M EURO STOXX 50 variance at the VSTOXX, one tranche of 1/21 unit a day, booked at expiry. P&L of a tranche in vol points: (VSTOXX² − realized variance over the next 21 trading days) / (2 × VSTOXX). Public STOXX files, 1999 to early 2016.
* **Rule.** No sale on a day when, at the previous US close, the 21-day change in the Baa-minus-10-year spread (FRED BAA10Y) was at or above the 80th percentile of its own past (expanding, history from 1986, minimum 504 days). The signal series, threshold and lag are those of protocol 7; only the market traded changes.
* **Sample.** Every day with a VSTOXX value, a EURO STOXX 50 price and a completed 21-day outcome. Taken whole, split in two halves by number of days.
* **Decision.** The rule is retained only if both hold: (1) P&L per year over maximum drawdown is higher with the rule than without, on the whole sample and on each half; (2) the seller's average P&L per tranche is lower on the days the rule stands aside than on all days, time-shift test p ≤ 0.05 (2,000 circular shifts of at least 252 days, seed 7).
* **Reported, not used to decide.** How often large losses (realized volatility at 1.5 times the VSTOXX) follow those days, and the number of episodes.
* **Known weaknesses, stated now.** (a) The signal is a US credit spread applied to a European index: it is the same series as in protocol 7, not a European one. (b) European and US crises fall on the same dates (2000–2002, 2008, 2011), so this is a different market but not an independent sample. (c) The years 2000–2016 were already used in protocol 4 for another rule. (d) VSTOXX² is not an executable strike; no costs; drawdowns on tranches booked at expiry are understated.
* One run, reported whatever it gives; the verdict will be recorded in the notebook's configuration.

**Forward log.** Whatever the result, the rule is logged from 2026-12-16 in `forward_log_credit.csv` (date, spread, 21-day change, percentile, rule state), next to the term-structure rule of protocol 3 and never rewritten. At the evaluation date of protocol 3, P&L per year over maximum drawdown of the US seller of 1M variance will be computed with and without the rule on the forward days only, once.

### Protocol 8 — result
Run on 2026-12-15, after the protocol commit, on the public STOXX files and FRED's BAA10Y. Sample 1999-01-05 to 2016-01-14, 4,334 days; rule ON 959 days in 43 episodes. A second execution with the same data and seed, made only to add one sentence to the generated paragraph, returned identical figures.

| Seller of 1M variance at the VSTOXX | P&L per year | Max drawdown | P&L per year / max drawdown | First half | Second half |
|---|---|---|---|---|---|
| Every day | +31.7 | -87.6 | 0.36 | 1.22 | 0.25 |
| Standing aside when credit spreads widen | +28.6 | -33.9 | 0.85 | 2.70 | 0.51 |

| Criterion | Result | Met? |
|---|---|---|
| 1. Ratio higher on the whole sample and on both halves | 0.36 → 0.85; 1.22 → 2.70; 0.25 → 0.51 | yes |
| 2. Seller's P&L per tranche lower on those days, time-shift p ≤ 0.05 | +1.16 vs +2.62, p = 0.057 | **no** |

**Not retained.** The rule cuts the drawdown by more than half and improves the ratio on the whole sample and on both halves, and large losses follow 7.1% of its days against 3.6% of all days. But the second criterion is missed (p = 0.057), and the rule was "both". As in protocol 5, no other seed or number of draws was tried. It is the strongest lead of this study, with the limits written in the protocol: a US credit series on a European index, and crises that fall on the same dates as in the US sample. The verdict is recorded in the notebook's configuration (`EUCR_REGISTERED`). The forward log of the rule starts on 2026-12-16.

## Forward log of two rules from the exploration
*Written on 2026-12-15.*

[`EXPLORATION.md`](EXPLORATION.md) screens a declared family of 30 signals on the US seller of 1M variance. It is an exploration: nothing in it is retained. Two of its rows are logged day by day from 2026-12-16 in `forward_log_screen.csv`, so that they can be judged on days that did not exist when they were found:

* **Realized volatility rising**: the 21-day change of 21-day realized volatility of the S&P 500 at or above the 80th percentile of its past.
* **Oil falling**: the 21-day return of front-month WTI at or below the 20th percentile of its past.

Both are read at the previous close (expanding percentiles, minimum 504 days, Yahoo history). With the term-structure rule of protocol 3 and the credit rule of protocol 8, that makes four rules in the forward test. At the evaluation date of protocol 3, P&L per year over maximum drawdown of the US seller of 1M variance will be computed with and without each rule on the forward days only, once, and the four results will be reported together: one rule out of four looking good is what chance alone produces fairly often.

### Addition of 2026-12-15: a fast trigger in the forward log
The exploration's last section measures how fast a rule reacts once a loss episode has started. One trigger, declared with a single set of parameters before its first run, is added to `forward_log_screen.csv` from 2026-12-16: **the VIX at its highest close of the last 21 days and at least 30% above its 21-day average; the rule then stays ON for 10 trading days.** That makes five rules in the forward test. For this one the evaluation will also use the ladder marked every day, with open tranches closed on the first ON day and the remaining variance bought back 10% above the VIX, since closing is where its effect lies. The five results will be reported together.

## Protocol 9 — the fast VIX trigger outside the United States
*Written on 2026-12-15, before downloading any series for this purpose or computing any figure of this protocol.*

**Why.** The exploration's last section found that one fast trigger, with open tranches closed when it fires, took the US seller's marked drawdown from −174 to −32 vol points for a P&L per year of +28 against +32. That figure is in-sample: more than 40 rules were tried on the same 18 loss episodes, and the parameters were kept after seeing the results. This protocol applies the rule, unchanged, to markets where it was not found.

* **Markets attempted.** Each with its own index and its own 1M implied-volatility index: euro area (EURO STOXX 50, VSTOXX), Japan (Nikkei 225, Nikkei Stock Average Volatility Index), Hong Kong (Hang Seng, VHSI), India (Nifty 50, India VIX), Korea (KOSPI 200, VKOSPI). A market enters if free public sources return at least 2,520 trading days with both series. That depends on availability alone and is settled before any P&L is computed; markets that do not enter are listed with the reason.
* **Trade.** Sell 1M variance on the local index at the local volatility index, one tranche of 1/21 unit a day, ladder marked every day (realized variance so far plus the volatility index squared for the remaining days). P&L of a tranche in vol points: (index² − realized variance over the next 21 trading days) / (2 × index).
* **Rule.** ON when, at the previous local close, the volatility index was at its highest close of the last 21 days and at least 30% above its 21-day average; it then stays ON for 10 trading days. No sale on an ON day, and open tranches are closed on the first ON day, the remaining variance bought back at (volatility index × 1.10)². Parameters, lag and closing cost are those of the US forward log; only the market changes.
* **Data rules.** Days with either series missing, or a volatility index at or below zero, are dropped; returns are taken between consecutive remaining days; variance is annualized with 252 days. Each market's sample is taken whole and split in two halves by number of days.
* **Decision, market by market.** The rule is retained in a market only if both hold: (1) P&L per year over maximum drawdown of the marked ladder is higher with the rule than without, on the whole sample and on each half; (2) the seller's average P&L per tranche, booked at expiry, is lower on ON days than on all days, time-shift test p ≤ 0.05 divided by the number of markets that enter (2,000 circular shifts of at least 252 days, seed 7).
* **Overall.** The rule is said to hold outside the United States only if it is retained in the euro area and in at least one Asian market.
* **Reported, not used to decide.** P&L per year, maximum drawdown, share of days ON, the number of large-loss episodes (realized volatility at 1.5 times the index sold) and how many the rule is ON for; the same ladder with a closing cost of 0% and 25%.
* **Known weaknesses, stated now.** (a) Crises fall on the same dates everywhere (2008, 2011, 2020): other markets, not independent samples. (b) The volatility indices differ in method and history, and none squared is an executable strike. (c) Closing 10% above the index is an allowance, not a measured cost; in Asia liquidity in variance is thinner than in the US. (d) The euro-area years 1999–2016 were already used in protocols 4 and 8 for other rules. (e) Asian markets close before the US: a shock that starts in New York reaches the local volatility index only the next day.
* One run, reported whatever it gives.

### Protocol 9 — result
Run on 2026-12-15, after the protocol commit and after the script was committed and checked on synthetic data; one run on the real series. Two markets entered: the euro area (VSTOXX from the STOXX public file, 1999–2026; EURO STOXX 50 from the STOXX public file to October 2016 and Yahoo after) and India (Nifty 50 and India VIX from Yahoo, 2008–2026). Japan, Hong Kong and Korea did not enter: the free sources returned no history of the VKOSPI or the VHSI, and three years only of the Nikkei volatility index. The significance bar is therefore 0.05 / 2 = 0.025. Last session used: 2026-12-14 (the session of the day of the run was incomplete in Asia and was dropped).

| Seller of 1M variance at the local volatility index | Sample | P&L per year, every day → with the rule | Max drawdown, every day → with the rule | P&L per year / max drawdown |
|---|---|---|---|---|
| Euro area | 1999–2026 | +28.8 → +25.5 | −142.4 → −43.5 | 0.20 → 0.59 |
| India | 2008–2026 | +18.7 → +20.8 | −156.8 → −59.8 | 0.12 → 0.35 |

| Criterion | Euro area | India |
|---|---|---|
| 1. Ratio higher on the whole sample and on both halves | 0.20 → 0.59; 0.32 → 1.30; 0.16 → 0.32: yes | 0.12 → 0.35; 0.27 → 0.33; 0.07 → 1.31: yes |
| 2. P&L per tranche lower on ON days, time-shift p ≤ 0.025 | +0.71 vs +2.40, p = 0.086: **no** | −0.37 vs +1.56, p = 0.134: **no** |

**Not retained, in either market, and not established outside the United States.** The drawdown is cut by about two thirds in both markets and the ratio rises on every sample and half, for little or no P&L given up; the rule is ON during 21 of 23 large-loss episodes in the euro area and 9 of 12 in India. But the second criterion is missed in both, and the rule was "both". No other seed, number of draws or criterion was tried.

Two remarks written after the result, which change nothing to the verdict. (a) Criterion 2 measures whether the days without a sale are bad days to sell; the exploration had already suggested that the effect comes from closing open tranches rather than from skipping sales (stop selling only: drawdown −81 in the euro area and −94 in India; with closing: −44 and −60). A criterion built on the closing would have been a different test, and choosing it now would be choosing it after the result. (b) On the same code the United States, where the rule was found, fails criterion 1 on its first half (1.43 → 1.21). Full tables, including closing costs of 0% and 25%, are in [`OOS_MARKETS.md`](OOS_MARKETS.md).

## Protocol 10 — the fast VIX trigger with a second condition, outside the United States
*Written on 2026-12-15. The euro-area and Indian series were downloaded for protocol 9; no figure of the rule below has been computed on them.*

**Why.** The fast VIX trigger fired 72 times on the US sample and 54 of those alerts were followed by no large loss. Comparing the two groups on about 80 variables, the one that separated them best was the gap between the VIX and the 21-day realized volatility on the day of the alert: small when a large loss followed, wide when the alert was a scare. With the alert kept only when that gap is at most 10 vol points, the US seller's P&L per year went from +28.0 to +34.9 and the marked drawdown from −32.0 to −28.6, with 30 of the 54 false alerts removed and 3 of the 18 real ones lost. The variable and the threshold were chosen after looking; this protocol applies them, unchanged, where they were not chosen.

* **Markets.** The two that entered protocol 9: euro area (EURO STOXX 50, VSTOXX) and India (Nifty 50, India VIX), same files, same data rules, same last session.
* **Rule.** ON when, at the previous local close, the volatility index was at its highest close of the last 21 days and at least 30% above its 21-day average, **and** the volatility index minus the 21-day realized volatility of the index (annualized, same close) was at most 10 vol points. It then stays ON for 10 trading days. No sale on an ON day; open tranches are closed on the first ON day, the remaining variance bought back at (volatility index × 1.10)². Marked ladder as in protocol 9.
* **Decision, market by market.** The second condition is retained in a market only if both hold against the trigger alone: (1) P&L per year is higher with the second condition, on the whole sample and on each half; (2) the maximum drawdown of the whole sample is not more than 10% deeper than with the trigger alone.
* **Overall.** The second condition is said to hold outside the United States only if it is retained in both markets.
* **Reported, not used to decide.** The number of alerts with and without the second condition, the number of large-loss episodes each rule is ON for, P&L per year over maximum drawdown, and the same with a threshold of 8 and of 12 vol points.
* **Known weaknesses, stated now.** (a) No significance test: two markets, a handful of episodes each, a comparison of two backtests. (b) The 10-point threshold comes from the US and is applied as is to volatility indices of different level and method. (c) A rule that drops alerts can drop the one that mattered: one missed episode can undo the result, in either direction. (d) Same dependence between markets as in protocol 9.
* One run, reported whatever it gives.

### Protocol 10 — result
Run on 2026-12-15, after the protocol commit and after the script was committed and checked on synthetic data; one run on the real series, the files of protocol 9.

| Seller of 1M variance at the local volatility index | Alerts: trigger alone → with the condition | P&L per year: every day / trigger alone / with the condition | Max drawdown: every day / trigger alone / with the condition | Large-loss episodes the rule is ON for |
|---|---|---|---|---|
| Euro area, 1999–2026 | 84 → 55 | +28.8 / +25.5 / +28.7 | −142.4 / −43.5 / −39.7 | 21 → 16 of 23 |
| India, 2008–2026 | 37 → 28 | +18.7 / +20.8 / +24.0 | −156.8 / −59.8 / −59.8 | 9 → 9 of 12 |

| Criterion | Euro area | India |
|---|---|---|
| 1. P&L per year higher with the condition: whole sample, first half, second half | +25.5 → +28.7; +36.8 → +39.6; +14.0 → +17.6: yes | +20.8 → +24.0; +19.8 → +26.0; +21.8 → +21.9: yes |
| 2. Drawdown not more than 10% deeper than with the trigger alone | −43.5 → −39.7: yes | −59.8 → −59.8: yes |

**Retained in both markets: the second condition holds outside the United States, within the limits written above.** Dropping the alerts where the volatility index is more than 10 points above realized volatility removes about a third of the alerts, gives back the premium the trigger alone gave up (the euro-area seller keeps +28.7 of +28.8 a year) and leaves the drawdown unchanged or slightly better. The cost shows in the last column: in the euro area the rule is no longer ON during 5 of the 21 episodes it reacted to, without a deeper drawdown on this sample. The second half in India is a tie (+21.8 against +21.9).

What this is and is not. It is a rule chosen on one market that did what it was expected to do on two others, on its first and only run. It is not a significance test, the two markets share their crises with the US, and protocol 9 did not retain the trigger itself on its second criterion: the second condition improves a rule whose own evidence remains the drawdown figures of protocol 9. Thresholds of 8 and 12 points, reported only, give the same picture ([`OOS_DOUBLE.md`](OOS_DOUBLE.md)).

**Forward log.** From 2026-12-16 the rule with the second condition is logged in `forward_log_screen.csv` next to the trigger alone (columns `vix_minus_rv21`, `vix_spike_gap_trigger`, `vix_spike_gap_on`). That makes six rules in the forward test; the six results will be reported together.

"""Forward test of the 'flat or inverted VIX term structure' lead (see PREREGISTRATION.md, protocol 3),
and of the credit rule of protocol 8 (second log, forward_log_credit.csv).

Each run appends the trading days not yet logged to forward_log.csv: VIX, VIX3M, their ratio, the past-only
expanding percentile of the ratio (minimum 504 days, history from Yahoo since 2006) and whether the rule is ON
(percentile <= 0.20). COR3M is recorded as the strike a correlation buyer would face that day.
Nothing is ever rewritten: rows already in the log are kept as they were first recorded.
"""
import io
import os
import sys

import pandas as pd

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "forward_log.csv")
START = "2026-11-11"          # first day of the forward test (date of the pre-registration)
MIN_HISTORY, THRESHOLD = 504, 0.20
COR3M_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/COR3M_History.csv"


def fetch():
    """VIX and VIX3M closes from Yahoo (same source and history as the search), COR3M from Cboe."""
    import requests
    import yfinance as yf
    px = yf.download(["^VIX", "^VIX3M"], start="2006-01-01", auto_adjust=True, progress=False)["Close"]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    r = requests.get(COR3M_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    c = pd.read_csv(io.StringIO(r.text))
    cor = pd.Series(pd.to_numeric(c["CLOSE"], errors="coerce").values, index=pd.to_datetime(c["DATE"])).dropna()
    return px["^VIX"].dropna(), px["^VIX3M"].dropna(), cor


def build(vix, vix3m, cor3m):
    ratio = (vix3m / vix).dropna().sort_index()
    pct = ratio.expanding(min_periods=MIN_HISTORY).rank(pct=True)
    out = pd.DataFrame({"vix": vix.reindex(ratio.index), "vix3m": vix3m.reindex(ratio.index), "ratio": ratio.round(4),
                        "percentile": pct.round(4), "signal_on": (pct <= THRESHOLD).astype(int),
                        "cor3m": cor3m.reindex(ratio.index)})
    out.index.name = "date"
    return out.loc[START:].dropna(subset=["percentile"])


def append(new, path=LOG):
    old = pd.read_csv(path, index_col="date", parse_dates=True) if os.path.exists(path) else new.iloc[:0]
    add = new.loc[~new.index.isin(old.index)]
    if len(old):
        add = add.loc[add.index > old.index.max()]          # never back-fill or rewrite
    if len(add):
        pd.concat([old, add]).to_csv(path, date_format="%Y-%m-%d")
    return len(add)


# --- credit rule (PREREGISTRATION.md, protocol 8) -----------------------------------------------------------
LOG_CREDIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "forward_log_credit.csv")
START_CREDIT = "2026-12-16"
CREDIT_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAA10Y"


def fetch_credit(retries=4):
    """Baa-minus-10-year spread from FRED (history from 1986). FRED publishes with a lag of a day or two."""
    import time
    import urllib.request
    err = None
    for _ in range(retries):
        try:
            with urllib.request.urlopen(CREDIT_URL, timeout=60) as r:
                c = pd.read_csv(io.StringIO(r.read().decode()), index_col=0, parse_dates=True)
            s = pd.to_numeric(c.iloc[:, 0], errors="coerce").dropna()
            return s[~s.index.duplicated()].sort_index()
        except Exception as e:                                    # FRED times out now and then
            err = e
            time.sleep(10)
    raise RuntimeError(f"FRED unavailable: {err!r}")


def build_credit(spread):
    chg = spread.diff(21).dropna()
    pct = chg.expanding(min_periods=MIN_HISTORY).rank(pct=True)
    out = pd.DataFrame({"baa10y": spread.reindex(chg.index), "change_21d": chg.round(4), "percentile": pct.round(4),
                        "signal_on": (pct >= 0.80).astype(int)})
    out.index.name = "date"
    return out.loc[START_CREDIT:].dropna(subset=["percentile"])


# --- two rules from the exploration (EXPLORATION.md; PREREGISTRATION.md, forward log of 2026-12-15) ----------
LOG_SCREEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "forward_log_screen.csv")
START_SCREEN = "2026-12-16"


def fetch_screen():
    """S&P 500 and VIX (from 1990) and front-month WTI (from 2000) closes from Yahoo, as in explore_signals.py."""
    import yfinance as yf
    out = {}
    for t in ("^GSPC", "CL=F", "^VIX"):
        c = yf.download(t, start="1990-01-01", auto_adjust=True, progress=False)["Close"]
        c = c.iloc[:, 0] if hasattr(c, "columns") else c
        c.index = pd.to_datetime(c.index).tz_localize(None)
        out[t] = c.dropna()
    return out["^GSPC"], out["CL=F"], out["^VIX"]


def build_screen(spx, oil, vix):
    import numpy as np
    r = np.log(spx).diff().iloc[1:]
    rv21 = np.sqrt((r ** 2).rolling(21).mean() * 252) * 100
    rv_chg = rv21.diff(21)
    oil_ret = np.log(oil.reindex(r.index).ffill(limit=5)).diff(21)
    pct = lambda x: x.dropna().expanding(min_periods=MIN_HISTORY).rank(pct=True).reindex(x.index)
    p_rv, p_oil = pct(rv_chg), pct(oil_ret)
    v = vix.reindex(r.index).ffill(limit=5)
    trig = ((v >= v.rolling(21).max()) & (v >= 1.3 * v.rolling(21).mean())).where(v.rolling(21).mean().notna())
    spike = (trig.astype(float).rolling(10, min_periods=1).max() > 0).where(trig.notna())      # stays ON 10 trading days
    gap = v - rv21.reindex(v.index)                                                             # protocol 10: the alert counts only if the VIX is at most 10 points above realized vol
    trig2 = (trig.fillna(False).astype(bool) & (gap <= 10.0)).where(trig.notna() & gap.notna())
    spike2 = (trig2.astype(float).rolling(10, min_periods=1).max() > 0).where(trig2.notna())
    out = pd.DataFrame({"rv21": rv21.round(4), "rv21_change_21d": rv_chg.round(4), "rv_percentile": p_rv.round(4), "rv_rising_on": (p_rv >= 0.80).astype(int),
                        "oil_return_21d": oil_ret.round(4), "oil_percentile": p_oil.round(4), "oil_down_on": (p_oil <= 0.20).astype(int),
                        "vix": v, "vix_21d_average": v.rolling(21).mean().round(4), "vix_spike_trigger": trig.astype(float), "vix_spike_on": spike.astype(float),
                        "vix_minus_rv21": gap.round(4), "vix_spike_gap_trigger": trig2.astype(float), "vix_spike_gap_on": spike2.astype(float)})
    out.index.name = "date"
    return out.loc[START_SCREEN:].dropna(subset=["rv_percentile", "oil_percentile"])


if __name__ == "__main__":
    today = pd.Timestamp.now(tz="America/New_York")
    table = build(*fetch())
    if today.hour < 17:                                       # drop today's unfinished bar
        table = table.loc[table.index < today.normalize().tz_localize(None)]
    n = append(table)
    print(f"{n} day(s) added; last logged: {table.index[-1].date() if len(table) else 'none'}")
    try:
        credit = build_credit(fetch_credit())
        m = append(credit, LOG_CREDIT)
        print(f"credit rule: {m} day(s) added; last logged: {credit.index[-1].date() if len(credit) else 'none'}")
    except Exception as e:                                        # never block the term-structure log
        print("credit rule not logged today:", e)
    try:
        screen = build_screen(*fetch_screen())
        if today.hour < 17:
            screen = screen.loc[screen.index < today.normalize().tz_localize(None)]
        k = append(screen, LOG_SCREEN)
        print(f"screen rules: {k} day(s) added; last logged: {screen.index[-1].date() if len(screen) else 'none'}")
    except Exception as e:
        print("screen rules not logged today:", e)
    sys.exit(0)

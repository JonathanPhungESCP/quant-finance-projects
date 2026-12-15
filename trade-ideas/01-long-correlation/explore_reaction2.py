"""Exploration, fourth part: reacting once a loss episode has started, with triggers that are not built on the VIX.

Not a warning: each trigger fires on something that has already happened (a fall, a jump in realized volatility, a move in
another market, a loss on the position itself). It then keeps the rule ON for 10 trading days: no sale, and open tranches are
closed, the remaining variance bought back 10% above the VIX. The question is how fast each one reacts once an episode has
started, what it saves and how many of its alerts are followed by nothing.

An exploration, not a test: same years and same 18 episodes as EXPLORATION.md. The list and its round thresholds were written
before the first run and are reported whole; no threshold was tuned.

Usage: python explore_reaction2.py --base DIR --extra DIR   (same folders as explore_family3.py)
Writes exploration_reaction2.csv and EXPLORATION_REACTION2.md next to this file.
"""
import os
import sys

import numpy as np
import pandas as pd

from explore_signals import CLOSE_COST, FAST_HOLD, HV, episodes, load, marked_ladder

HERE = os.path.dirname(os.path.abspath(__file__))
REFERENCE = "VIX at a 21-day high, 30% above its 21-day average (reference)"


def every_day_ladder(r, vix, n=HV):
    """Daily marked P&L (cumulative, vol points) of the ladder that sells every day: the position a stop-loss would watch."""
    K, V2 = (vix ** 2).values, (vix ** 2).ffill().values
    c2 = np.r_[0.0, np.cumsum((r.values ** 2) * 252 * 1e4)]
    T = len(r); live, lock = np.zeros(T), np.zeros(T)
    for i in np.flatnonzero(vix.notna().values):
        m = min(n, T - 1 - i)
        if m < 1:
            continue
        e = np.arange(1, m + 1); part = (c2[i + 1 + e] - c2[i + 1]) / n
        val = (K[i] - (part + (1 - e / n) * V2[i + e])) / (2 * np.sqrt(K[i])) / n
        if m == n:
            live[i + 1: i + n] += val[:-1]; lock[i + n] += val[-1]
        else:
            live[i + 1: i + 1 + m] += val
    return pd.Series(live + np.cumsum(lock), index=r.index)


def triggers(r, vix, spx, extra):
    al = lambda s: s[~s.index.duplicated()].reindex(r.index).ffill(limit=5)
    yf = lambda k, col="Close": al(pd.read_csv(os.path.join(extra, f"yf_{k}.csv"), index_col=0, parse_dates=True)[col].astype(float).dropna())
    fred = lambda k: al(pd.to_numeric(pd.read_csv(os.path.join(extra, f"fred_{k}.csv"), index_col=0, parse_dates=True).iloc[:, 0], errors="coerce").dropna())
    ls = np.log(spx); rv = lambda n: np.sqrt((r ** 2).rolling(n).mean() * 252) * 100
    g = pd.read_csv(os.path.join(extra, "yf_GSPC.csv"), index_col=0, parse_dates=True); rg = al((g["High"] - g["Low"]) / g["Close"])
    vol = yf("SPY", "Volume"); cum = every_day_ladder(r, vix); lr = lambda s, n: np.log(s).diff(n)
    T = {
        "S&P 500 down 2% in a day": r <= -0.02,
        "S&P 500 down 3% in 2 days": ls.diff(2) <= -0.03,
        "S&P 500 down 5% in 5 days": ls.diff(5) <= -0.05,
        "S&P 500 5% below its 21-day high": spx / spx.rolling(21).max() - 1 <= -0.05,
        "Daily move twice what the VIX implied": r.abs() >= 2 * vix.shift(1) / 100 / np.sqrt(252),
        "5-day realized volatility above the VIX": rv(5) >= vix,
        "5-day realized volatility twice the 21-day figure of a week before": rv(5) >= 2 * rv(21).shift(5),
        "Daily range twice its 63-day average": rg >= 2 * rg.rolling(63).mean().shift(1),
        "S&P 500 ETF volume twice its 63-day average": vol >= 2 * vol.rolling(63).mean().shift(1),
        "Stop-loss: the position loses 3 vol points in 5 days": cum.diff(5) <= -3,
        "Stop-loss: the position loses 5 vol points in 5 days": cum.diff(5) <= -5,
        "Stop-loss: the position is 5 vol points below its 63-day high": cum - cum.rolling(63).max() <= -5,
        "2-year yield down 15 bp in 3 days": fred("DGS2").diff(3) <= -0.15,
        "High-yield bond ETF down 2% in 3 days": lr(yf("HYG"), 3) <= -0.02,
        "Banks down 6% in 3 days": lr(yf("BKX"), 3) <= -0.06,
        "Copper down 5% in 3 days": lr(yf("HG_F"), 3) <= -0.05,
        "Australian dollar down 3% against the yen in 3 days": lr(yf("AUDJPY_X"), 3) <= -0.03,
        "Rates volatility (MOVE) up 15% in 3 days": yf("MOVE") / yf("MOVE").shift(3) - 1 >= 0.15,
        "Long Treasuries up 3% in 3 days": lr(yf("TLT"), 3) >= 0.03,
        REFERENCE: (vix >= vix.rolling(21).max()) & (vix >= 1.3 * vix.rolling(21).mean()),
    }
    valid = {"S&P 500 ETF volume twice its 63-day average": vol.rolling(63).mean().shift(1), "2-year yield down 15 bp in 3 days": fred("DGS2").diff(3),
             "High-yield bond ETF down 2% in 3 days": lr(yf("HYG"), 3), "Banks down 6% in 3 days": lr(yf("BKX"), 3), "Copper down 5% in 3 days": lr(yf("HG_F"), 3),
             "Australian dollar down 3% against the yen in 3 days": lr(yf("AUDJPY_X"), 3), "Rates volatility (MOVE) up 15% in 3 days": yf("MOVE").shift(3),
             "Long Treasuries up 3% in 3 days": lr(yf("TLT"), 3)}
    base_ok = vix.rolling(63).mean().notna() & rg.rolling(63).mean().shift(1).notna()
    out = {}
    for k, f in T.items():
        ok = base_ok & (valid[k].notna() if k in valid else True)
        f = f.where(ok)
        out[k] = (f.astype(float).rolling(FAST_HOLD, min_periods=1).max() > 0).where(f.notna()).shift(1)      # read at the previous close, ON 10 days
    return out


def run(base, extra):
    raw = {f[:-4]: open(os.path.join(base, f)).read() for f in os.listdir(base) if f.endswith(".csv")}
    r, vix, X = load(raw); vix = vix.reindex(r.index); spx = X["_spx"]
    rv2 = (r ** 2).rolling(HV).mean().shift(-HV) * 252 * 1e4
    y = ((vix ** 2 - rv2) / (2 * vix)).dropna(); big = np.sqrt(rv2.reindex(y.index)) >= 1.5 * vix.reindex(y.index)
    abnormal = r.abs() >= 2 * vix.shift(1) / 100 / np.sqrt(252)
    rows = []
    for lab, sg in triggers(r, vix, spx, extra).items():
        s_ = sg.reindex(y.index); ok = s_.notna(); ys, bs, o = y[ok], big[ok], s_[ok].astype(bool)
        eps = episodes(bs); lags, caught = [], 0; win = []
        for s0, e0 in eps:
            w0 = ys.index[s0]; end = r.index[min(len(r) - 1, r.index.get_loc(ys.index[e0]) + HV)]; win.append((w0, end))
            ab = abnormal.loc[w0:end]; ab = ab[ab].index
            if not len(ab):
                continue
            t0 = ab[0]; lo_ = r.index[max(0, r.index.get_loc(t0) - 5)]                   # first abnormal day of the episode
            on_ = o.loc[lo_:end]; on_ = on_[on_].index
            if len(on_):
                caught += 1; lags.append(int(r.index.get_loc(on_[0]) - r.index.get_loc(t0)))
        idx = np.flatnonzero(o.values); alerts = []
        if len(idx):
            s = p = idx[0]
            for i in idx[1:]:
                if i - p > FAST_HOLD:
                    alerts.append((s, p)); s = i
                p = i
            alerts.append((s, p))
        real = sum(any(ys.index[a] <= e and ys.index[b] >= w for w, e in win) for a, b in alerts)
        off = s_.where(ok).reindex(r.index); never = off.where(off.isna(), False)
        a0, d0 = marked_ladder(r, vix, never); a1, d1 = marked_ladder(r, vix, off, close_out=True, cost=CLOSE_COST); a2, d2 = marked_ladder(r, vix, off)
        rows.append({"trigger": lab, "from": ys.index[0].year, "on": float(o.mean()), "alerts": len(alerts), "real_alerts": int(real), "episodes": len(eps), "caught": caught,
                     "lag_median": float(np.median(lags)) if lags else np.nan, "lag_max": int(max(lags)) if lags else np.nan,
                     "pnl_every": a0, "dd_every": d0, "pnl_rule": a1, "dd_rule": d1, "dd_stop_only": d2, "kept": a1 / a0, "dd_cut": 1 - d1 / d0})
    return pd.DataFrame(rows), {"start": str(y.index[0].date()), "end": str(y.index[-1].date())}


if __name__ == "__main__":
    a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    S, info = run(a["--base"], a["--extra"]); S.to_csv(os.path.join(HERE, "exploration_reaction2.csv"), index=False)
    f1 = lambda v: f"{v:+.1f}"
    L = ["# Exploration, fourth part: reacting once the loss has started", "",
         "*Generated by [`explore_reaction2.py`](explore_reaction2.py). An exploration, not a test: same years and same loss episodes as [`EXPLORATION.md`](EXPLORATION.md). "
         f"The {len(S) - 1} triggers and their round thresholds were written before the first run and are reported whole; the last row is the fast VIX trigger, for comparison. "
         "Nothing below is retained as a result.*", "",
         f"Seller of 1M S&P 500 variance at the VIX, {info['start']} to {info['end']}. None of these triggers is a warning: each fires on something that has already happened. "
         f"It is read at the previous close and keeps the rule ON for {FAST_HOLD} trading days: no sale, and open tranches are closed, the remaining variance bought back "
         f"{CLOSE_COST:.0%} above the VIX. Reaction time is counted from the first day of an episode whose move was twice what the VIX implied; a negative figure means the rule "
         "was already ON. An alert is real when it overlaps a large-loss episode. Each row is compared with selling every day over the same dates.", "",
         "| Trigger | From | Days ON | Alerts (real) | Episodes reacted to | Reaction, median days | Worst | P&L per year: every day → rule | Max drawdown: every day → rule | P&L kept | Drawdown cut |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, m in S.sort_values("dd_rule", ascending=False).iterrows():
        L.append(f"| {m['trigger']} | {m['from']} | {m['on']:.0%} | {m['alerts']} ({m['real_alerts']}) | {m['caught']} of {m['episodes']} | {m['lag_median']:+.0f} | {m['lag_max']:+.0f} | "
                 f"{f1(m['pnl_every'])} → {f1(m['pnl_rule'])} | {f1(m['dd_every'])} → {f1(m['dd_rule'])} | {m['kept']:.0%} | {m['dd_cut']:.0%} |")
    L += ["", "Limits. The thresholds are round numbers chosen once, not tuned, so a better threshold may exist and a worse one too. Twenty rules on 18 episodes: the best row "
          "is flattered by chance. The stop-loss rows watch the marked P&L of the position that sells every day, which assumes the position can be marked at the VIX each day. "
          "Series that start after 2000 cover fewer episodes.", ""]
    open(os.path.join(HERE, "EXPLORATION_REACTION2.md"), "w").write("\n".join(L)); print("\n".join(L))

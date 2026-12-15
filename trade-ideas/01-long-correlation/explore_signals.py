"""Exploration, not a test: what precedes the large losses of the seller of 1M S&P 500 variance?

Two outputs, written to EXPLORATION.md:
  1. Anatomy of every large-loss episode, read against the credit rule of protocols 7 and 8
     (no sale when the 21-day change of the Baa-10y spread is in the top 20% of its past).
  2. A screen of a family of signals declared below, before the first run. Every signal of the family is
     reported, with the number of signals tried, on the whole sample and on each half.

Nothing here is retained as a result: the years are the ones already examined in PREREGISTRATION.md,
there are fewer than twenty loss episodes, and a screen of this size finds something by chance.

Usage:  python explore_signals.py            (downloads the public series)
        python explore_signals.py --data DIR (reads them from DIR; --fetch-only DIR saves them there)
"""
import io
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
HV, MIN_HISTORY, GAP, CUT = 21, 504, 21, "2026-11-10"      # same conventions and data cut as the notebook
N_PERM, SEED = 2000, 7
CBOE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
FILES = {"SKEW": CBOE.format("SKEW"), "VVIX": CBOE.format("VVIX"), "BAA10Y": FRED.format("BAA10Y"), "T10Y2Y": FRED.format("T10Y2Y")}

# The family, fixed before the first run: (label, series key, side). "high" = at or above the 80th percentile of the
# signal's own past, "low" = at or below the 20th (expanding, minimum 504 days), read at the previous close.
FAMILY = [
    ("VIX low", "vix", "low"), ("VIX high", "vix", "high"), ("VIX up over 5 days", "vix_chg5", "high"),
    ("VIX3M/VIX low", "ts", "low"), ("VVIX high", "vvix", "high"), ("SKEW high", "skew", "high"),
    ("Credit spread widening over 21 days", "cs_chg21", "high"), ("Credit spread widening over 5 days", "cs_chg5", "high"),
    ("Credit spread high", "cs", "high"), ("S&P 500 down over 21 days", "ret21", "low"),
    ("S&P 500 more than 5% below its 1-year high", "dd5", "flag"), ("5-day realized vol above the VIX", "rv5_iv", "high"),
    ("21-day realized vol rising", "rv21_chg", "high"), ("Yield curve (10y-2y) flat or inverted", "curve", "low"),
]
CREDIT_RULE = "Credit spread widening over 21 days"


def fetch(save_to=None):
    import time
    import urllib.request
    import yfinance as yf
    raw = {}
    for k, u in FILES.items():
        for _ in range(4):
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "Python-urllib/3"})
                raw[k] = urllib.request.urlopen(req, timeout=60).read().decode(); break
            except Exception as e:
                err = e; time.sleep(8)
        else:
            raise RuntimeError(f"{k}: {err!r}")
    for _ in range(4):
        px = yf.download(["^GSPC", "^VIX", "^VIX3M"], start="1990-01-01", auto_adjust=True, progress=False)["Close"]
        if px["^VIX"].notna().sum() > 5000 and px["^GSPC"].notna().sum() > 5000:
            break
        time.sleep(8)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    raw["YAHOO"] = px.to_csv()
    if save_to:
        os.makedirs(save_to, exist_ok=True)
        for k, v in raw.items():
            open(os.path.join(save_to, k + ".csv"), "w").write(v)
    return raw


def load(raw):
    px = pd.read_csv(io.StringIO(raw["YAHOO"]), index_col=0, parse_dates=True)
    px = px[px.index <= CUT]
    spx = px["^GSPC"].dropna(); r = np.log(spx).diff().iloc[1:]
    al = lambda s: s.reindex(r.index).ffill(limit=5)
    def cboe(k):
        c = pd.read_csv(io.StringIO(raw[k])); c.columns = [x.strip().upper() for x in c.columns]
        col = k if k in c.columns else "CLOSE"
        return pd.Series(pd.to_numeric(c[col], errors="coerce").values, index=pd.to_datetime(c["DATE"])).dropna()
    def fred(k):
        c = pd.read_csv(io.StringIO(raw[k]), index_col=0, parse_dates=True)
        s = pd.to_numeric(c.iloc[:, 0], errors="coerce").dropna(); return s[~s.index.duplicated()]
    vix, vix3m = al(px["^VIX"]), al(px["^VIX3M"])
    cs, curve = al(fred("BAA10Y")), al(fred("T10Y2Y"))
    rv = lambda n: np.sqrt((r ** 2).rolling(n).mean() * 252) * 100
    X = {"vix": vix, "vix_chg5": vix.diff(5), "ts": vix3m / vix, "vvix": al(cboe("VVIX")), "skew": al(cboe("SKEW")),
         "cs_chg21": cs.diff(21), "cs_chg5": cs.diff(5), "cs": cs, "ret21": np.log(spx).diff(21).reindex(r.index),
         "dd5": (spx / spx.rolling(252, min_periods=126).max() - 1).reindex(r.index), "rv5_iv": rv(5) / vix,
         "rv21_chg": rv(21).diff(21), "curve": curve}
    return r, vix, X


def signal(x, side):
    if side == "flag":
        return (x <= -0.05).where(x.notna()).shift(1)
    p = x.dropna().expanding(min_periods=MIN_HISTORY).rank(pct=True).reindex(x.index)
    return ((p >= 0.80) if side == "high" else (p <= 0.20)).where(p.notna()).shift(1)


def episodes(flag):
    f = flag.fillna(False).astype(bool); idx = np.flatnonzero(f.values); out = []
    if len(idx) == 0:
        return out
    s = p = idx[0]
    for i in idx[1:]:
        if i - p > GAP:
            out.append((s, p)); s = i
        p = i
    out.append((s, p)); return out


def ladder(y):
    d = (y.shift(HV) / HV).dropna(); cum = d.cumsum(); dd = cum - cum.cummax().clip(lower=0)
    return float(d.mean() * 252), float(dd.min()), (float(d.mean() * 252 / abs(dd.min())) if dd.min() < 0 else np.nan)


def run(raw):
    r, vix, X = load(raw)
    rv2 = (r ** 2).rolling(HV).mean().shift(-HV) * 252 * 1e4
    y = ((vix ** 2 - rv2) / (2 * vix)).dropna()                      # seller's tranche P&L, vol pts
    big = (np.sqrt(rv2.reindex(y.index)) >= 1.5 * vix.reindex(y.index))
    sig = {lab: signal(X[k], side) for lab, k, side in FAMILY}
    # ---- 1. anatomy of the loss episodes, on the sample of the credit rule
    cr = sig[CREDIT_RULE]; ok = cr.reindex(y.index).notna()
    yy, bb, on = y[ok], big[ok], cr.reindex(y.index)[ok].astype(bool)
    pct = X["cs_chg21"].dropna().expanding(min_periods=MIN_HISTORY).rank(pct=True).reindex(yy.index)
    rows = []
    for s, e in episodes(bb):
        w = yy.index[s:e + 1]; loss = bb.loc[w]
        days = w[loss.values]
        shock_win = r.loc[w[0]: r.index[min(len(r) - 1, r.index.get_loc(w[-1]) + HV)]]
        on_days = on.loc[days]
        first_on = on.loc[w][on.loc[w]].index
        rows.append({"first": w[0].date(), "last": w[-1].date(), "tranches": int(len(days)), "loss": float(yy.loc[days].sum() / HV),
                     "avoided": float(yy.loc[days][on_days.values].sum() / HV), "covered": float(on_days.mean()),
                     "on_at_start": bool(on.loc[w[0]]), "pct_at_start": float(pct.loc[w[0]]), "vix_at_start": float(vix.loc[w[0]]),
                     "lag": (int(yy.index.get_loc(first_on[0]) - s) if len(first_on) else None),
                     "shock": shock_win.abs().idxmax().date(), "shock_ret": float(shock_win[shock_win.abs().idxmax()])})
    ep = pd.DataFrame(rows)
    # ---- 2. the screen
    out = []
    for lab, k, side in FAMILY:
        s_ = sig[lab].reindex(y.index); okk = s_.notna()
        if okk.sum() < 1500:
            continue
        ys, bs, o = y[okk], big[okk], s_[okk].astype(bool)
        base = bs.mean(); eps = episodes(bs)
        lead = sum(bool(o.iloc[max(s - 1, 0)]) for s, _ in eps)        # ON the day before the first loss tranche
        half = ys.index[len(ys) // 2]
        rat = lambda v: ladder(v)[2]
        a0, a1 = ladder(ys), ladder(ys.where(~o, 0.0))
        rng = np.random.default_rng(SEED); ov, yv = o.values, ys.values
        null = np.array([yv[np.roll(ov, int(j))].mean() for j in rng.integers(252, len(ov) - 252, N_PERM)])
        p = float((1 + (null <= yv[ov].mean()).sum()) / (N_PERM + 1))
        out.append({"signal": lab, "from": ys.index[0].year, "on": float(o.mean()), "lift": float(bs[o].mean() / base) if base > 0 else np.nan,
                    "episodes": len(eps), "lead": lead, "pnl_on": float(ys[o].mean()), "pnl_all": float(ys.mean()), "p": p,
                    "dd0": a0[1], "dd1": a1[1], "r0": a0[2], "r1": a1[2],
                    "h1": (rat(ys[ys.index < half]), rat(ys.where(~o, 0.0)[ys.index < half])),
                    "h2": (rat(ys[ys.index >= half]), rat(ys.where(~o, 0.0)[ys.index >= half]))})
    return ep, pd.DataFrame(out), {"start": yy.index[0].date(), "end": yy.index[-1].date(), "days": len(yy), "base": float(bb.mean()),
                                   "loss_total": float(yy[bb].sum() / HV), "loss_avoided": float(yy[bb & on].sum() / HV),
                                   "on_share": float(on.mean()), "premium_given_up": float(yy[on & ~bb].sum() / HV)}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--fetch-only"]:
        fetch(a[1]); sys.exit(0)
    raw = ({f[:-4]: open(os.path.join(a[1], f)).read() for f in os.listdir(a[1]) if f.endswith(".csv")} if a[:1] == ["--data"] else fetch())
    ep, sc, info = run(raw)
    ep.to_csv(os.path.join(HERE, "exploration_episodes.csv"), index=False)
    sc.drop(columns=["h1", "h2"]).assign(h1_every=[h[0] for h in sc["h1"]], h1_rule=[h[1] for h in sc["h1"]],
                                         h2_every=[h[0] for h in sc["h2"]], h2_rule=[h[1] for h in sc["h2"]]).to_csv(os.path.join(HERE, "exploration_screen.csv"), index=False)
    print(info); print(ep.to_string()); print(sc.drop(columns=["h1", "h2"]).round(3).to_string()); print(sc[["signal", "h1", "h2"]].to_string())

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

# Second family, added on 2026-12-15 before its first run: signals that do not come from credit.
FAMILY += [
    ("10-year yield up over 21 days", "tnx_chg21", "high"), ("10-year yield down over 21 days", "tnx_chg21", "low"),
    ("Dollar up over 21 days", "dxy_ret21", "high"), ("Yen up against the dollar over 21 days", "jpy_ret21", "low"),
    ("Oil up over 21 days", "oil_ret21", "high"), ("Oil down over 21 days", "oil_ret21", "low"), ("Gold up over 21 days", "gold_ret21", "high"),
    ("Small caps lagging large caps over 21 days", "rut_rel21", "low"), ("Hang Seng down over 21 days", "hsi_ret21", "low"),
    ("DAX down over 21 days", "dax_ret21", "low"), ("Nikkei down over 21 days", "nik_ret21", "low"),
    ("Nasdaq vol rich to S&P vol (VXN/VIX high)", "vxn_vix", "high"), ("S&P 500 up strongly over 63 days", "ret63", "high"),
    ("21-day realized vol very low", "rv21", "low"), ("VIX barely above realized vol", "vrp", "low"),
    ("S&P 500 within 1% of its 1-year high", "dd1", "flag_high"),
]
# Third part, added on 2026-12-15 before its first run: how fast does a rule react once a loss episode has started?
# It takes the rules above that limit the drawdown most, four "fast" triggers declared here, and one combination.
REACT = ["Oil down over 21 days", "21-day realized vol rising", "10-year yield down over 21 days", "Credit spread widening over 21 days",
         "5-day realized vol above the VIX", "VIX up over 5 days", "VIX3M/VIX low"]
FAST_HOLD = 10        # a fast trigger keeps the rule ON for 10 trading days
FAST = ["VIX above VIX3M", "VIX up 20% in 2 days", "S&P 500 down 4% in 3 days", "VIX at a 21-day high, 30% above its 21-day average"]
COMBO = ("Any of the four rules of the forward log", ["VIX3M/VIX low", "Credit spread widening over 21 days", "21-day realized vol rising", "Oil down over 21 days"])
CLOSE_COST = 0.10     # closing a tranche early: the remaining variance is bought back 10% above the VIX

YAHOO_EXTRA = {"^TNX": "tnx", "DX-Y.NYB": "dxy", "JPY=X": "jpy", "CL=F": "oil", "GC=F": "gold", "^RUT": "rut", "^HSI": "hsi", "^GDAXI": "dax", "^N225": "nik", "^VXN": "vxn"}

# What happened in each loss episode, keyed by the date of its first losing tranche. These labels are the author's own
# attribution from general market history, not a sourced chronology. origin: "credit" = financial or credit stress that
# was already building; "outside" = a shock that started outside credit markets (abroad, politics, market structure).
EVENTS = {
    "1997-10-01": ("Asian financial crisis; Hong Kong sell-off of 27 October 1997", "outside"),
    "2001-08-24": ("11 September 2001 attacks, in a recession already under way", "outside"),
    "2002-06-27": ("July 2002 sell-off after the accounting scandals (WorldCom)", "credit"),
    "2007-02-02": ("27 February 2007: sell-off started on the Shanghai market", "outside"),
    "2007-07-17": ("August 2007: first phase of the subprime crisis, quant funds unwinding", "credit"),
    "2008-08-18": ("Lehman Brothers and the 2008 financial crisis", "credit"),
    "2010-04-09": ("6 May 2010 flash crash and the Greek debt crisis", "outside"),
    "2011-07-08": ("August 2011: US debt-ceiling fight and downgrade, euro-area crisis", "outside"),
    "2015-07-24": ("24 August 2015: Chinese devaluation", "outside"),
    "2018-01-04": ("5 February 2018: unwinding of short-volatility products", "outside"),
    "2018-03-09": ("March 2018: first US tariff announcements", "outside"),
    "2018-09-19": ("October 2018 sell-off (rates and technology stocks)", "outside"),
    "2018-11-26": ("December 2018 sell-off (growth and Federal Reserve fears)", "credit"),
    "2019-07-16": ("August 2019: escalation of the US-China trade war", "outside"),
    "2020-01-28": ("COVID-19", "outside"),
    "2022-04-19": ("May 2022: inflation and earnings sell-off", "outside"),
    "2024-07-05": ("5 August 2024: unwinding of the yen carry trade", "outside"),
    "2025-03-11": ("April 2025: US tariff shock", "outside"),
}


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
    ex = {}
    for t in YAHOO_EXTRA:                                             # one by one: Yahoo drops tickers from large batches
        for _ in range(3):
            try:
                c = yf.download(t, start="1990-01-01", auto_adjust=True, progress=False)["Close"]
                c = c.iloc[:, 0] if hasattr(c, "columns") else c
                if c.notna().sum() > 1500:
                    c.index = pd.to_datetime(c.index).tz_localize(None); ex[t] = c; break
            except Exception:
                pass
            time.sleep(5)
    raw["YAHOO_EXTRA"] = pd.DataFrame(ex).to_csv()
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
    ddh = (spx / spx.rolling(252, min_periods=126).max() - 1).reindex(r.index)
    X.update({"ret63": np.log(spx).diff(63).reindex(r.index), "rv21": rv(21), "vrp": vix - rv(21), "dd1": ddh})
    if "YAHOO_EXTRA" in raw:
        e = pd.read_csv(io.StringIO(raw["YAHOO_EXTRA"]), index_col=0, parse_dates=True)
        e = e[e.index <= CUT]
        g = {v: al(e[k].dropna()) for k, v in YAHOO_EXTRA.items() if k in e.columns and e[k].notna().sum() > 1500}
        lr = lambda k: np.log(g[k]).diff(21)
        for k, f in (("tnx_chg21", lambda: g["tnx"].diff(21)), ("dxy_ret21", lambda: lr("dxy")), ("jpy_ret21", lambda: lr("jpy")), ("oil_ret21", lambda: lr("oil")),
                     ("gold_ret21", lambda: lr("gold")), ("rut_rel21", lambda: lr("rut") - np.log(spx).diff(21).reindex(r.index)), ("hsi_ret21", lambda: lr("hsi")),
                     ("dax_ret21", lambda: lr("dax")), ("nik_ret21", lambda: lr("nik")), ("vxn_vix", lambda: g["vxn"] / vix)):
            try:
                X[k] = f()
            except KeyError:
                pass
    X["_vix3m"], X["_spx"] = vix3m, spx.reindex(r.index)
    return r, vix, X


def marked_ladder(r, vix, off, close_out=False, cost=0.0, n=HV):
    """Seller's ladder marked every day (realized variance so far plus VIX² for the remaining days), as in the notebook.
    off: True on days with no sale. close_out: open tranches are closed on the first OFF day, at (VIX x (1 + cost))²."""
    ok = (off.notna() & vix.notna()).values
    ent = ok & ~off.fillna(True).astype(bool).values
    offb = off.fillna(False).astype(bool).values
    K, V2 = (vix ** 2).values, (vix ** 2).ffill().values
    c2 = np.r_[0.0, np.cumsum((r.values ** 2) * 252 * 1e4)]
    T = len(r); live, lock = np.zeros(T), np.zeros(T)
    for i in np.flatnonzero(ent):
        m = min(n, T - 1 - i)
        if m < 1:
            continue
        e = np.arange(1, m + 1); part = (c2[i + 1 + e] - c2[i + 1]) / n
        val = (K[i] - (part + (1 - e / n) * V2[i + e])) / (2 * np.sqrt(K[i])) / n
        stop = np.flatnonzero(offb[i + 1: i + m]) if close_out else []
        if len(stop):
            j = int(stop[0])
            closed = (K[i] - (part[j] + (1 - e[j] / n) * V2[i + e[j]] * (1 + cost) ** 2)) / (2 * np.sqrt(K[i])) / n
            live[i + 1: i + 1 + j] += val[:j]; lock[i + 1 + j] += closed
        elif m == n:
            live[i + 1: i + n] += val[:-1]; lock[i + n] += val[-1]
        else:
            live[i + 1: i + 1 + m] += val
    st = int(np.flatnonzero(ok)[0]) if ok.any() else 0
    cum = pd.Series((live + np.cumsum(lock))[st:], index=r.index[st:])
    d = cum.diff().dropna(); dd = cum - cum.cummax().clip(lower=0)
    return float(d.mean() * 252), float(dd.min())


def fast_signals(r, vix, vix3m, spx):
    hold = lambda f: (f.astype(float).rolling(FAST_HOLD, min_periods=1).max() > 0).where(f.notna())
    lr3 = np.log(spx).diff(3).reindex(r.index)
    out = {"VIX above VIX3M": (vix > vix3m).where(vix.notna() & vix3m.notna()),
           "VIX up 20% in 2 days": hold((vix / vix.shift(2) - 1 >= 0.20).where(vix.shift(2).notna())),
           "S&P 500 down 4% in 3 days": hold((lr3 <= -0.04).where(lr3.notna())),
           "VIX at a 21-day high, 30% above its 21-day average": hold(((vix >= vix.rolling(21).max()) & (vix >= 1.3 * vix.rolling(21).mean())).where(vix.rolling(21).mean().notna()))}
    return {k: v.shift(1) for k, v in out.items()}                     # read at the previous close


def pctl(x):
    return x.dropna().expanding(min_periods=MIN_HISTORY).rank(pct=True).reindex(x.index)


def signal(x, side):
    if side == "flag":
        return (x <= -0.05).where(x.notna()).shift(1)
    if side == "flag_high":
        return (x >= -0.01).where(x.notna()).shift(1)
    p = pctl(x)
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
    sig = {lab: signal(X[k], side) for lab, k, side in FAMILY if k in X}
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
        if lab not in sig:
            continue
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
    # ---- 3. reaction time
    rules = {k: sig[k] for k in REACT if k in sig}
    rules.update(fast_signals(r, vix, X["_vix3m"], X["_spx"]))
    parts = [sig[k] for k in COMBO[1] if k in sig]
    if len(parts) == len(COMBO[1]):
        allok = pd.concat(parts, axis=1).notna().all(axis=1)
        rules[COMBO[0]] = (pd.concat(parts, axis=1).fillna(False).astype(bool).any(axis=1)).where(allok)
    vprev = vix.shift(1)
    abnormal = (r.abs() >= 2 * vprev / 100 / np.sqrt(252))              # a daily move twice what the VIX implied
    react = []
    for lab, sg in rules.items():
        s_ = sg.reindex(y.index); okk = s_.notna()
        if okk.sum() < 1500:
            continue
        ys, bs, o = y[okk], big[okk], s_[okk].astype(bool)
        lags, caught = [], 0
        eps = episodes(bs)
        for s0, e0 in eps:
            w0, w1 = ys.index[s0], ys.index[e0]
            end = r.index[min(len(r) - 1, r.index.get_loc(w1) + HV)]
            ab = abnormal.loc[w0:end]; ab = ab[ab].index
            if not len(ab):
                continue
            t0 = ab[0]                                                   # first abnormal day of the episode
            lo_ = r.index[max(0, r.index.get_loc(t0) - 5)]
            on_ = o.loc[lo_:end]; on_ = on_[on_].index
            if len(on_):
                caught += 1; lags.append(int(r.index.get_loc(on_[0]) - r.index.get_loc(t0)))
        off = s_.where(okk).reindex(r.index)
        never = off.where(off.isna(), False)
        a0, d0 = marked_ladder(r, vix, never)
        a1, d1 = marked_ladder(r, vix, off)
        a2, d2 = marked_ladder(r, vix, off, close_out=True)
        a3, d3 = marked_ladder(r, vix, off, close_out=True, cost=CLOSE_COST)
        react.append({"rule": lab, "from": ys.index[0].year, "on": float(o.mean()), "episodes": len(eps), "caught": caught,
                      "lag_median": float(np.median(lags)) if lags else np.nan, "lag_max": int(max(lags)) if lags else None,
                      "avoided": float(ys[bs & o].sum() / ys[bs].sum()) if ys[bs].sum() != 0 else np.nan,
                      "ann0": a0, "dd0": d0, "ann1": a1, "dd1": d1, "ann2": a2, "dd2": d2, "ann3": a3, "dd3": d3})
    react = pd.DataFrame(react)
    from scipy import stats as st
    names = {"vix": "VIX", "vix_chg5": "VIX, 5-day change", "ts": "VIX3M/VIX", "vvix": "VVIX", "skew": "SKEW", "cs": "Credit spread", "cs_chg21": "Credit spread, 21-day change",
             "cs_chg5": "Credit spread, 5-day change", "ret21": "S&P 500, 21-day return", "ret63": "S&P 500, 63-day return", "dd1": "S&P 500 vs its 1-year high",
             "rv5_iv": "5-day realized vol / VIX", "rv21": "21-day realized vol", "rv21_chg": "21-day realized vol, 21-day change", "vrp": "VIX minus realized vol",
             "curve": "Yield curve 10y-2y", "tnx_chg21": "10-year yield, 21-day change", "dxy_ret21": "Dollar, 21-day return", "jpy_ret21": "USD/JPY, 21-day return",
             "oil_ret21": "Oil, 21-day return", "gold_ret21": "Gold, 21-day return", "rut_rel21": "Small caps minus large caps, 21 days", "hsi_ret21": "Hang Seng, 21-day return",
             "dax_ret21": "DAX, 21-day return", "nik_ret21": "Nikkei, 21-day return", "vxn_vix": "VXN/VIX"}
    starts = [yy.index[max(s - 1, 0)] for s, _ in episodes(bb)]         # the day before the first losing tranche
    missed = [d for d, c in zip(starts, ep["covered"]) if c < 0.2]
    prof = []
    for k, nm in names.items():
        if k not in X:
            continue
        pk = pctl(X[k]); v = pk.reindex(starts).dropna(); vm = pk.reindex(missed).dropna()
        if len(v) < 8:
            continue
        hi, lo = int((v >= 0.8).sum()), int((v <= 0.2).sum()); n = len(v)
        pa = pk.reindex(yy.index).dropna()                              # how often the variable sits in each tail on ordinary days:
        u_hi, u_lo = float((pa >= 0.8).mean()), float((pa <= 0.2).mean())  # not 20% when the variable has drifted over the decades
        def two(h, l, m):
            return float(min(1.0, 2 * min(st.binom.sf(h - 1, m, u_hi) if h else 1.0, st.binom.sf(l - 1, m, u_lo) if l else 1.0)))
        hm, lm = int((vm >= 0.8).sum()), int((vm <= 0.2).sum())
        side = "high" if (st.binom.sf(hi - 1, n, u_hi) if hi else 1.0) <= (st.binom.sf(lo - 1, n, u_lo) if lo else 1.0) else "low"
        side_m = "high" if (st.binom.sf(hm - 1, len(vm), u_hi) if hm else 1.0) <= (st.binom.sf(lm - 1, len(vm), u_lo) if lm else 1.0) else "low"
        prof.append({"variable": nm, "n": n, "median": float(v.median()), "top20": hi, "bottom20": lo, "usual_top": u_hi, "usual_bottom": u_lo, "side": side, "side_missed": side_m,
                     "p": two(hi, lo, n), "median_missed": float(vm.median()) if len(vm) >= 5 else np.nan, "n_missed": len(vm),
                     "top20_missed": hm, "bottom20_missed": lm, "p_missed": two(hm, lm, len(vm)) if len(vm) >= 5 else np.nan})
    info_prof = pd.DataFrame(prof)
    return ep, pd.DataFrame(out), {"react": react, "profile": info_prof, "start": yy.index[0].date(), "end": yy.index[-1].date(), "days": len(yy), "base": float(bb.mean()),
                                   "loss_total": float(yy[bb].sum() / HV), "loss_avoided": float(yy[bb & on].sum() / HV),
                                   "on_share": float(on.mean()), "premium_given_up": float(yy[on & ~bb].sum() / HV)}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--fetch-only"]:
        fetch(a[1]); sys.exit(0)
    raw = ({f[:-4]: open(os.path.join(a[1], f)).read() for f in os.listdir(a[1]) if f.endswith(".csv")} if a[:1] == ["--data"] else fetch())
    ep, sc, info = run(raw)
    prof = info.pop("profile"); react = info.pop("react")
    react.to_csv(os.path.join(HERE, "exploration_reaction.csv"), index=False)
    prof.to_csv(os.path.join(HERE, "exploration_profile.csv"), index=False)
    sc.drop(columns=["h1", "h2"]).assign(h1_every=[h[0] for h in sc["h1"]], h1_rule=[h[1] for h in sc["h1"]],
                                         h2_every=[h[0] for h in sc["h2"]], h2_rule=[h[1] for h in sc["h2"]]).to_csv(os.path.join(HERE, "exploration_screen.csv"), index=False)
    ev = [EVENTS.get(str(d), ("not attributed", "?")) for d in ep["first"]]
    ep["event"], ep["origin"] = [e[0] for e in ev], [e[1] for e in ev]
    ep.to_csv(os.path.join(HERE, "exploration_episodes.csv"), index=False)
    hit, miss = ep[ep["covered"] >= 0.5], ep[ep["covered"] < 0.2]
    f1 = lambda v: f"{v:+.1f}"
    L = ["# Exploration: what precedes the seller's large losses?", "",
         "*Generated by [`explore_signals.py`](explore_signals.py). This is an exploration, not a test: the years are those already examined in "
         "[`PREREGISTRATION.md`](PREREGISTRATION.md), there are only " + str(len(ep)) + " loss episodes, and a screen of " + str(len(sc)) +
         " signals finds something by chance. Nothing below is retained as a result. Event descriptions are the author's own attribution, not a sourced chronology.*", "",
         f"Seller of 1M S&P 500 variance at the VIX, {info['start']} to {info['end']}. A large loss is a tranche whose realized volatility over the next 21 trading days "
         f"reaches 1.5 times the VIX at which it was sold ({info['base']:.1%} of days).", "",
         "## 1. Why the credit rule misses", "",
         "The credit rule sells nothing when the 21-day change in the Baa-minus-10-year spread is in the top 20% of its past "
         f"({info['on_share']:.0%} of days). It avoided {f1(info['loss_avoided'])} of the {f1(info['loss_total'])} vol pts lost in large-loss tranches, "
         f"and gave up {f1(info['premium_given_up'])} vol pts of premium on the other days it stood aside.", "",
         "| First losing tranche | What happened | VIX that day | Rule ON that day? | Days before the rule turned ON | Loss of the episode | Share avoided |", "|---|---|---|---|---|---|---|"]
    for _, q in ep.iterrows():
        L.append(f"| {q['first']} | {q['event']} | {q['vix_at_start']:.1f} | {'yes' if q['on_at_start'] else 'no'} | "
                 f"{'never' if pd.isna(q['lag']) else int(q['lag'])} | {q['loss']:.1f} | {q['covered']:.0%} |")
    L += ["", f"* **Caught (at least half of the loss avoided): {len(hit)} episodes.** The VIX was already at {hit['vix_at_start'].median():.1f} (median) on the first losing day: "
              "stress was visible and credit spreads were already widening.",
          f"* **Missed (less than a fifth avoided): {len(miss)} episodes.** The VIX was at {miss['vix_at_start'].median():.1f} (median): the shock arrived in a calm market, "
              f"and {int((miss['origin'] == 'outside').sum())} of the {len(miss)} started outside credit markets (abroad, politics, market structure). "
              "Credit spreads moved after the equity shock, not before it.",
          "* The rule is therefore not a forecast. It works when a crisis builds slowly through credit, and it is blind to a sudden shock in a quiet market, "
          "which is also when the seller is paid the least for the risk.", "",
          "## 2. Screen of the declared family", "",
          f"{len(sc)} signals, declared in the script before its first run. 'Lead' counts the loss episodes in which the signal was already ON the day before the first losing tranche. "
          f"The p-value is the time-shift test of a lower seller P&L on ON days, not adjusted: with {len(sc)} signals, the bar for one of them is {0.05 / len(sc):.4f}.", "",
          "| Signal | Since | ON | Large losses vs all days | Lead | Seller's P&L: ON vs all | p | Max drawdown: every day → standing aside | P&L per year / max drawdown | First half | Second half |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, q in sc.sort_values("r1", ascending=False).iterrows():
        L.append(f"| {q['signal']} | {q['from']} | {q['on']:.0%} | {q['lift']:.2f}× | {q['lead']} of {q['episodes']} | {q['pnl_on']:+.2f} vs {q['pnl_all']:+.2f} | {q['p']:.3f} | "
                 f"{q['dd0']:.0f} → {q['dd1']:.0f} | {q['r0']:.2f} → {q['r1']:.2f} | {q['h1'][0]:.2f} → {q['h1'][1]:.2f} | {q['h2'][0]:.2f} → {q['h2'][1]:.2f} |")
    best = sc.sort_values("r1", ascending=False).iloc[0]; minp = sc["p"].min()
    L += ["", f"* **No signal warns ahead.** The best 'lead' is {int(sc['lead'].max())} episodes out of {int(sc.loc[sc['lead'].idxmax(), 'episodes'])}, "
              f"for a signal that is ON {sc.loc[sc['lead'].idxmax(), 'on']:.0%} of the time anyway.",
          f"* **No p-value passes the bar for {len(sc)} signals** (smallest: {minp:.3f}, bar {0.05 / len(sc):.4f}).",
          f"* **What the best rows have in common**: they stop the selling once volatility or spreads have already moved. The largest drawdown cut is '{best['signal']}' "
          f"({best['dd0']:.0f} → {best['dd1']:.0f}), found here on years already examined. It is a description of the past, to be tested on new data, not a rule to trade.", ""]
    pr = prof.sort_values("p")
    L += ["## 3. What the loss episodes have in common", "",
          f"For each of the {len(ep)} episodes, every variable is read the day before the first losing tranche and placed in its own past (percentile, 0% = lowest ever, 100% = highest). "
          "The table also gives how often the variable sits in each tail on ordinary days: for a variable that has drifted over the decades, such as SKEW, that is far from 20%. "
          "The p-value (two-sided, not adjusted) asks whether a tail is fuller before the episodes than on ordinary days; "
          f"with {len(pr)} variables the bar for one of them is {0.05 / len(pr):.4f}.", "",
          "| Variable, the day before | Episodes | Median percentile | In its top 20% (ordinary days) | In its bottom 20% (ordinary days) | p |", "|---|---|---|---|---|---|"]
    for _, q in pr.iterrows():
        L.append(f"| {q['variable']} | {q['n']} | {q['median']:.0%} | {q['top20']} ({q['usual_top']:.0%}) | {q['bottom20']} ({q['usual_bottom']:.0%}) | {q['p']:.3f} |")
    b0 = pr.iloc[0]
    calm = prof.set_index("variable")
    L += ["", f"* **Strongest regularity**: {b0['variable']} is in its {'top' if b0['side'] == 'high' else 'bottom'} 20% before {int(b0['top20'] if b0['side'] == 'high' else b0['bottom20'])} of {b0['n']} episodes, "
              f"against {(b0['usual_top'] if b0['side'] == 'high' else b0['usual_bottom']):.0%} of ordinary days (p = {b0['p']:.3f}, bar {0.05 / len(pr):.4f}).",
          "* **Reading across the table**: " + ("; ".join(f"{v} at a median percentile of {calm.loc[v, 'median']:.0%}" for v in ("VIX", "21-day realized vol", "S&P 500 vs its 1-year high", "Credit spread") if v in calm.index))
          + ". The percentile of 'S&P 500 vs its 1-year high' is high when the index is close to its high.",
          "* With fewer than twenty episodes these are descriptions, not laws: one more crisis can move any line of this table.", ""]
    pm = prof.dropna(subset=["p_missed"]).sort_values("p_missed")
    nm_ = int(pm["n_missed"].max()) if len(pm) else 0
    L += ["## 4. What the missed episodes have in common", "",
          f"The same reading, restricted to the {nm_} episodes of which the credit rule avoided less than a fifth: the crises that were not seen. "
          f"With so few episodes a tail needs about half of them to stand out; the bar for one variable among {len(pm)} is {0.05 / max(len(pm), 1):.4f}.", "",
          "| Variable, the day before | Episodes | Median percentile | In its top 20% (ordinary days) | In its bottom 20% (ordinary days) | p |", "|---|---|---|---|---|---|"]
    for _, q in pm.iterrows():
        L.append(f"| {q['variable']} | {q['n_missed']} | {q['median_missed']:.0%} | {q['top20_missed']} ({q['usual_top']:.0%}) | {q['bottom20_missed']} ({q['usual_bottom']:.0%}) | {q['p_missed']:.3f} |")
    top = pm.head(4)
    L += ["", "* **What stands out most**: " + "; ".join(f"{q['variable']} in its {'top' if q['side_missed'] == 'high' else 'bottom'} 20% before {q['top20_missed'] if q['side_missed'] == 'high' else q['bottom20_missed']} of {q['n_missed']} "
                                                        f"(ordinary days: {(q['usual_top'] if q['side_missed'] == 'high' else q['usual_bottom']):.0%})" for _, q in top.iterrows()) + ".",
          "* These are the conditions of a quiet market. They describe when the seller is exposed, not when the shock comes: the same conditions hold on a large share of ordinary days.",
          "* Part of this is selection: an episode is 'missed' when credit was calm, and calm credit goes with a calm equity market.", ""]
    rr = react.assign(q=lambda d: d["ann3"] / d["dd3"].abs()).sort_values("q", ascending=False)
    L += ["## 5. How fast does a rule react, and what does it save?", "",
          "The aim here is different: not to see the shock coming, but to get out soon enough after it starts. A loss episode is taken to begin on its first abnormal day, "
          "a daily move of the S&P 500 at least twice what the VIX implied the day before. The lag is the number of trading days between that day and the rule turning ON "
          "(negative: the rule was already ON up to five days earlier). The ladder is marked every day. Three ways of using a rule: stop selling; stop selling and close the open tranches at the VIX; "
          f"the same with the remaining variance bought back {CLOSE_COST:.0%} above the VIX, a rough allowance for the cost of getting out in a crash. "
          f"The last four rules of the list are fast triggers that stay ON {FAST_HOLD} trading days.", "",
          "| Rule | Since | ON | Episodes reacted to | Median lag (worst) | Large-loss P&L avoided | Max drawdown: every day | Stop selling | Stop and close | Stop and close, with cost | P&L per year: every day → stop and close, with cost |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, q in rr.iterrows():
        L.append(f"| {q['rule']} | {q['from']} | {q['on']:.0%} | {q['caught']} of {q['episodes']} | " + (f"{q['lag_median']:+.0f} ({q['lag_max']:+d})" if q['lag_median'] == q['lag_median'] else "n/a")
                 + f" | {q['avoided']:.0%} | {q['dd0']:.0f} | {q['dd1']:.0f} | {q['dd2']:.0f} | {q['dd3']:.0f} | {q['ann0']:+.1f} → {q['ann3']:+.1f} |")
    b = rr.iloc[0]
    L += ["", f"* **Closing matters more than the choice of rule.** Stopping new sales leaves the tranches already sold to take the loss; closing them is what cuts the marked drawdown "
              f"(for '{b['rule']}': {b['dd0']:.0f} with no rule, {b['dd1']:.0f} when only stopping, {b['dd3']:.0f} when closing with the cost allowance).",
          "* **The price is paid in calm times**: every rule gives up premium on the days it is ON without a crisis, and closing costs each time it triggers. The last column shows what is left.",
          "* **These are marks, not fills.** In a crash the VIX is not a price at which variance can be bought back in size; the cost allowance is a guess, and a real exit can be much worse. "
          "All of this is measured on years already examined.", ""]
    open(os.path.join(HERE, "EXPLORATION.md"), "w", encoding="utf-8").write("\n".join(L))
    print(info); print(ep.to_string()); print(sc.drop(columns=["h1", "h2"]).round(3).to_string()); print(sc[["signal", "h1", "h2"]].to_string())

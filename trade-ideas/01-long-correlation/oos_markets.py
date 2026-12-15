"""Protocol 9 of PREREGISTRATION.md: the fast VIX trigger applied, unchanged, to other markets.

Seller of 1M variance on a local index at its local volatility index; the rule stands aside, and closes open tranches,
when the volatility index is at a 21-day high and at least 30% above its 21-day average (ON for 10 trading days).
The protocol was written before any of these series was downloaded. The US row is the in-sample reference, not a test.

Usage:  python oos_markets.py            (downloads the public series)
        python oos_markets.py --data DIR (reads them from DIR; --fetch-only DIR saves them there)
Writes oos_markets.csv and OOS_MARKETS.md next to this file.
"""
import io
import os
import sys

import numpy as np
import pandas as pd

from explore_signals import CLOSE_COST, FAST_HOLD, GAP, HV, N_PERM, SEED, episodes, marked_ladder

HERE = os.path.dirname(os.path.abspath(__file__))
MIN_DAYS = 2520          # a market enters with at least this many days of both series
JUMP, WINDOW = 1.30, 21  # the trigger of the US forward log
BIG = 1.5                # large loss: realized volatility at 1.5 times the index sold
LAST_DAY = "2026-12-14"  # last complete session everywhere on the day of the run

URLS = {"stoxx_v2tx.txt": "https://www.stoxx.com/document/Indices/Current/HistoricalData/h_v2tx.txt",
        "stoxx_sx5e_old.txt": "https://www.stoxx.com/document/Indices/Current/HistoricalData/hbrbcpe.txt"}
YAHOO = {"STOXX50E": "^STOXX50E", "NSEI": "^NSEI", "INDIAVIX": "^INDIAVIX", "GSPC": "^GSPC", "VIX": "^VIX",
         "N225": "^N225", "JNIV": "^JNIV", "HSI": "^HSI", "VHSI": "^VHSI", "KS200": "^KS200", "VKOSPI": "^VKOSPI"}
# market -> (label, index sold, volatility index, region); a missing file means the free sources did not return the series
MARKETS = {"euro": ("Euro area", "EURO STOXX 50", "VSTOXX", "Europe"),
           "japan": ("Japan", "Nikkei 225", "Nikkei Stock Average Volatility Index", "Asia"),
           "hongkong": ("Hong Kong", "Hang Seng", "VHSI", "Asia"),
           "india": ("India", "Nifty 50", "India VIX", "Asia"),
           "korea": ("Korea", "KOSPI 200", "VKOSPI", "Asia")}


def fetch(save_to):
    import time
    import urllib.request
    import yfinance as yf
    os.makedirs(save_to, exist_ok=True)
    for name, u in URLS.items():
        req = urllib.request.Request(u, headers={"User-Agent": "Python-urllib/3"})
        open(os.path.join(save_to, name), "wb").write(urllib.request.urlopen(req, timeout=60).read())
    for name, t in YAHOO.items():
        for _ in range(3):
            try:
                c = yf.download(t, start="1985-01-01", auto_adjust=False, progress=False)["Close"]
                c = (c.iloc[:, 0] if isinstance(c, pd.DataFrame) else c).dropna()
                if len(c) > 200:
                    c.index = pd.to_datetime(c.index).tz_localize(None)
                    c.rename("close").to_csv(os.path.join(save_to, f"yf_{name}.csv")); break
            except Exception:
                pass
            time.sleep(5)
    return save_to


def _yf(d, name):
    p = os.path.join(d, f"yf_{name}.csv")
    if not os.path.exists(p):
        return None
    return pd.read_csv(p, index_col=0, parse_dates=True)["close"].astype(float)


def series(d):
    """market -> (price, volatility index) or a string saying why the market does not enter."""
    out = {}
    v = pd.read_csv(os.path.join(d, "stoxx_v2tx.txt"), sep=";")
    v = pd.Series(v["Indexvalue"].astype(float).values, index=pd.to_datetime(v["Date"], format="%d.%m.%Y"))
    old = pd.read_csv(os.path.join(d, "stoxx_sx5e_old.txt"), sep=";", skiprows=4, header=None, usecols=[0, 2])
    old = pd.Series(pd.to_numeric(old[2], errors="coerce").values, index=pd.to_datetime(old[0].str.strip(), format="%d.%m.%Y")).dropna()
    new = _yf(d, "STOXX50E")
    both = pd.concat([old, new], axis=1).dropna()
    gap = float((both[0] / both["close"] - 1).abs().median())             # the two price sources on their common days
    out["euro"] = (pd.concat([old, new[new.index > old.index[-1]]]), v, f"prices: STOXX file to {old.index[-1].date()}, Yahoo after (median gap between the two on common days {gap:.2%})")
    for k, (px, vol) in {"india": ("NSEI", "INDIAVIX"), "japan": ("N225", "JNIV"), "hongkong": ("HSI", "VHSI"), "korea": ("KS200", "VKOSPI")}.items():
        a, b = _yf(d, px), _yf(d, vol)
        out[k] = (a, b, "Yahoo") if a is not None and b is not None else f"no free public history of the {MARKETS[k][2]}" + ("" if a is not None else " or of the index")
    out["us"] = (_yf(d, "GSPC"), _yf(d, "VIX"), "Yahoo")
    return out


def rule_state(v):
    avg = v.rolling(WINDOW).mean()
    trig = ((v >= v.rolling(WINDOW).max()) & (v >= JUMP * avg)).where(avg.notna())
    return (trig.astype(float).rolling(FAST_HOLD, min_periods=1).max() > 0).where(trig.notna()).shift(1)


def one_market(px, v):
    df = pd.concat([px.rename("px"), v.rename("v")], axis=1).dropna()
    df = df[(df["v"] > 0) & (df.index <= LAST_DAY)]
    if len(df) < MIN_DAYS:
        return f"only {len(df)} days with both series"
    r = np.log(df["px"]).diff().iloc[1:]; v = df["v"].iloc[1:]
    off = rule_state(v); never = pd.Series(False, index=v.index).where(off.notna())
    ratio = lambda a, d: a / abs(d) if d < 0 else np.nan
    def pair(sl):
        a0, d0 = marked_ladder(r[sl], v[sl], never[sl]); a1, d1 = marked_ladder(r[sl], v[sl], off[sl], close_out=True, cost=CLOSE_COST)
        return a0, d0, a1, d1
    a0, d0, a1, d1 = pair(slice(None)); h = len(r) // 2
    h1, h2 = pair(slice(0, h)), pair(slice(h, None))
    rv2 = (r ** 2).rolling(HV).mean().shift(-HV) * 252 * 1e4
    y = ((v ** 2 - rv2) / (2 * v)).dropna()
    o = off.reindex(y.index); ok = o.notna(); y, o = y[ok], o[ok].astype(bool)
    rng = np.random.default_rng(SEED); ov, yv = o.values, y.values
    null = np.array([yv[np.roll(ov, int(j))].mean() for j in rng.integers(252, len(ov) - 252, N_PERM)])
    p = float((1 + (null <= yv[ov].mean()).sum()) / (N_PERM + 1))
    big = np.sqrt(rv2.reindex(y.index)) >= BIG * v.reindex(y.index)
    eps = episodes(big)
    seen = sum(bool(o.values[a: min(len(o), b + HV + 1)].any()) for a, b in eps)
    alt = {c: marked_ladder(r, v, off, close_out=True, cost=c) for c in (0.0, 0.25)}
    stop_only = marked_ladder(r, v, off)
    return {"start": str(r.index[0].date()), "end": str(r.index[-1].date()), "days": len(r), "on": float(o.mean()),
            "pnl0": a0, "dd0": d0, "pnl1": a1, "dd1": d1, "r0": ratio(a0, d0), "r1": ratio(a1, d1),
            "h1_r0": ratio(h1[0], h1[1]), "h1_r1": ratio(h1[2], h1[3]), "h2_r0": ratio(h2[0], h2[1]), "h2_r1": ratio(h2[2], h2[3]),
            "y_on": float(y[o].mean()), "y_all": float(y.mean()), "p": p, "episodes": len(eps), "episodes_on": int(seen),
            "big_days": float(big.mean()), "pnl_c0": alt[0.0][0], "dd_c0": alt[0.0][1], "pnl_c25": alt[0.25][0], "dd_c25": alt[0.25][1],
            "pnl_stop": stop_only[0], "dd_stop": stop_only[1]}


def run(d):
    S = series(d); res, out_reason, notes = {}, {}, {}
    for k, val in S.items():
        if isinstance(val, str):
            out_reason[k] = val; continue
        m = one_market(val[0], val[1])
        if isinstance(m, str):
            out_reason[k] = m
        else:
            res[k] = m; notes[k] = val[2]
    tested = [k for k in res if k != "us"]; bar = 0.05 / max(1, len(tested))
    for k, m in res.items():
        m["c1"] = bool(m["r1"] > m["r0"] and m["h1_r1"] > m["h1_r0"] and m["h2_r1"] > m["h2_r0"])
        m["c2"] = bool(m["y_on"] < m["y_all"] and m["p"] <= bar)
        m["retained"] = bool(m["c1"] and m["c2"])
    overall = bool(res.get("euro", {}).get("retained") and any(res[k]["retained"] for k in tested if MARKETS[k][3] == "Asia"))
    return res, out_reason, notes, bar, overall


def report(res, out_reason, notes, bar, overall):
    f1 = lambda x: f"{x:+.1f}"; f2 = lambda x: f"{x:.2f}"; yn = lambda b: "yes" if b else "**no**"
    name = lambda k: "United States (in-sample reference)" if k == "us" else MARKETS[k][0]
    order = [k for k in MARKETS if k in res] + (["us"] if "us" in res else [])
    L = ["# The fast VIX trigger on other markets (protocol 9)", "",
         "*Generated by [`oos_markets.py`](oos_markets.py). Protocol 9 of [`PREREGISTRATION.md`](PREREGISTRATION.md) was written before these series "
         "were downloaded: same rule, same parameters, one run. The United States row is where the rule was found and is not part of the test.*", "",
         f"Seller of 1M variance on the local index at its local volatility index, one tranche a day, ladder marked every day. The rule: no sale, and open "
         f"tranches closed, when the volatility index is at a {WINDOW}-day high and at least {JUMP - 1:.0%} above its {WINDOW}-day average, read at the previous "
         f"close and kept ON {FAST_HOLD} trading days. Closing buys the remaining variance back {CLOSE_COST:.0%} above the index.", "",
         "| Market | Sample | Days ON | P&L per year, every day | with the rule | Max drawdown, every day | with the rule | P&L / drawdown, every day | with the rule |",
         "|---|---|---|---|---|---|---|---|---|"]
    for k in order:
        m = res[k]
        L.append(f"| {name(k)} | {m['start'][:4]}–{m['end'][:4]} | {m['on']:.0%} | {f1(m['pnl0'])} | {f1(m['pnl1'])} | {f1(m['dd0'])} | {f1(m['dd1'])} | {f2(m['r0'])} | {f2(m['r1'])} |")
    L += ["", f"| Market | 1. Ratio higher, whole sample and both halves | 2. P&L per tranche lower on ON days, p ≤ {bar:.3f} | Retained? |", "|---|---|---|---|"]
    for k in order:
        m = res[k]
        L.append(f"| {name(k)} | {f2(m['r0'])} → {f2(m['r1'])}; {f2(m['h1_r0'])} → {f2(m['h1_r1'])}; {f2(m['h2_r0'])} → {f2(m['h2_r1'])}: {yn(m['c1'])} | "
                 f"{m['y_on']:+.2f} vs {m['y_all']:+.2f}, p = {m['p']:.3f}: {yn(m['c2'])} | {'not a test' if k == 'us' else yn(m['retained'])} |")
    L += ["", "**Overall: " + ("the rule holds outside the United States** (retained in the euro area and in at least one Asian market)." if overall else
          "not established outside the United States** (the protocol asked for the euro area and at least one Asian market)."), "",
          "Reported, not used to decide:", "",
          "| Market | Large-loss episodes | Rule ON during the episode | Stop selling only (no closing): P&L per year, max drawdown | Closing at no cost | Closing 25% above the index |", "|---|---|---|---|---|---|"]
    for k in order:
        m = res[k]
        L.append(f"| {name(k)} | {m['episodes']} | {m['episodes_on']} | {f1(m['pnl_stop'])}, {f1(m['dd_stop'])} | {f1(m['pnl_c0'])}, {f1(m['dd_c0'])} | {f1(m['pnl_c25'])}, {f1(m['dd_c25'])} |")
    L += ["", "Markets that did not enter: " + ("; ".join(f"{MARKETS[k][0]} ({v})" for k, v in out_reason.items() if k in MARKETS) or "none") + ".",
          "Data: " + "; ".join(f"{name(k)}: {notes[k]}" for k in order) + f". Last session used: {LAST_DAY}.", "",
          "Limits, as written in the protocol: crises fall on the same dates everywhere, so these are other markets and not independent samples; no volatility "
          "index squared is an executable strike; the closing cost is an allowance; variance is far less liquid in these markets than in the United States.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--fetch-only"]:
        fetch(a[1]); sys.exit(0)
    d = a[1] if a[:1] == ["--data"] else fetch(os.path.join(HERE, "_oos_data"))
    res, out_reason, notes, bar, overall = run(d)
    pd.DataFrame(res).T.rename_axis("market").to_csv(os.path.join(HERE, "oos_markets.csv"))
    md = report(res, out_reason, notes, bar, overall)
    open(os.path.join(HERE, "OOS_MARKETS.md"), "w").write(md)
    print(md)

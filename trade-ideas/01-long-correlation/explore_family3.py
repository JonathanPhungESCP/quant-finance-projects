"""Exploration, third family: signals that are not built on the VIX (rates, credit, sectors, breadth, volume, commodities, currencies).

An exploration, not a test: same years as everything in EXPLORATION.md, same 18 loss episodes. The family below was written
before its first run and is reported whole. For each signal: the seller of 1M S&P 500 variance stands aside and closes open
tranches on ON days (remaining variance bought back 10% above the VIX), compared with selling every day on the same dates.

Usage: python explore_family3.py --base DIR --extra DIR
  DIR (base): the csv files of explore_signals.py --fetch-only;  DIR (extra): the series listed in SOURCES below
Writes exploration_family3.csv, exploration_family3_alerts.csv and EXPLORATION_FAMILY3.md next to this file.
"""
import os
import sys

import numpy as np
import pandas as pd

from explore_signals import CLOSE_COST, FAST_HOLD, HV, MIN_HISTORY, N_PERM, SEED, episodes, load, marked_ladder

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = "FRED: DGS2, T10Y3M, T10YIE, DFII10, TEDRATE, NFCI, STLFSI4, ICSA. Cboe: COR3M, OVX, GVZ. Yahoo: SPY, XLU, XLP, XLY, XLK, RSP, HYG, LQD, IEF, TLT, EEM, EFA, ^BKX, ^DJT, ^SOX, ^MOVE, ^IRX, HG=F, GC=F, AUDJPY=X, CHF=X."
# (label, key, side): ON when the variable is at or above the 80th percentile of its own past ("high") or at or below the 20th ("low"),
# expanding window, at least 504 days, read at the previous close. Weekly series are used one week after their date.
FAMILY3 = [
    ("2-year yield down over 21 days", "dgs2_chg21", "low"), ("2-year yield down over 5 days", "dgs2_chg5", "low"),
    ("3-month bill yield down over 21 days", "irx_chg21", "low"), ("Curve 10y-3m flat or inverted", "t10y3m", "low"),
    ("Rates volatility (MOVE) high", "move", "high"), ("MOVE up over 21 days", "move_chg21", "high"),
    ("10-year breakeven inflation down over 21 days", "bei_chg21", "low"), ("10-year real yield up over 21 days", "real_chg21", "high"),
    ("Long Treasuries up over 21 days", "tlt_ret21", "high"),
    ("High-yield bonds lagging Treasuries over 21 days", "hyg_rel21", "low"), ("Investment-grade bonds lagging Treasuries over 21 days", "lqd_rel21", "low"),
    ("TED spread up over 21 days", "ted_chg21", "high"), ("Financial conditions (NFCI) tightening over 4 weeks", "nfci_chg4", "high"),
    ("Financial stress (St. Louis Fed) rising over 4 weeks", "stl_chg4", "high"), ("Jobless claims rising (4-week average against 26 weeks before)", "claims", "high"),
    ("Banks lagging the S&P 500 over 21 days", "bkx_rel21", "low"), ("Transports lagging the S&P 500 over 21 days", "djt_rel21", "low"),
    ("Semiconductors lagging the S&P 500 over 21 days", "sox_rel21", "low"), ("Equal-weight lagging cap-weight over 21 days", "rsp_rel21", "low"),
    ("Defensive sectors leading cyclical ones over 21 days", "def_rel21", "high"), ("S&P 500 ETF volume surge (5-day against 63-day average)", "vol_surge", "high"),
    ("Daily range widening (5-day against 63-day average)", "range_surge", "high"),
    ("Implied correlation (COR3M) high", "cor3m", "high"), ("Implied correlation up over 21 days", "cor3m_chg21", "high"),
    ("Copper down over 21 days", "copper_ret21", "low"), ("Copper lagging gold over 21 days", "cu_au_rel21", "low"),
    ("Emerging markets lagging the US over 21 days", "eem_rel21", "low"), ("Developed ex-US lagging the US over 21 days", "efa_rel21", "low"),
    ("Australian dollar down against the yen over 21 days", "audjpy_ret21", "low"), ("Swiss franc up against the dollar over 21 days", "usdchf_ret21", "low"),
    ("Oil volatility (OVX) high", "ovx", "high"), ("Gold volatility (GVZ) high", "gvz", "high"),
]
JUMP, WINDOW = 1.30, 21   # the fast VIX trigger, used only to list its alerts in the second table


def build(r, extra):
    al = lambda s: s[~s.index.duplicated()].reindex(r.index).ffill(limit=5)
    def yf(k, col="Close"):
        return pd.read_csv(os.path.join(extra, f"yf_{k}.csv"), index_col=0, parse_dates=True)[col].astype(float).dropna()
    def fred(k, weekly=False):
        s = pd.to_numeric(pd.read_csv(os.path.join(extra, f"fred_{k}.csv"), index_col=0, parse_dates=True).iloc[:, 0], errors="coerce").dropna()
        if weekly:
            s.index = s.index + pd.Timedelta(days=7)                       # known one week after its date
            return s[~s.index.duplicated()].reindex(r.index.union(s.index)).ffill(limit=10).reindex(r.index)
        return al(s)
    def cboe(k):
        c = pd.read_csv(os.path.join(extra, f"cboe_{k}.csv")); c.columns = [x.strip().upper() for x in c.columns]
        return al(pd.Series(pd.to_numeric(c[k if k in c.columns else "CLOSE"], errors="coerce").values, index=pd.to_datetime(c["DATE"])).dropna())
    lr = lambda s, n=21: np.log(al(s)).diff(n)
    spy = lr(yf("SPY")); spx21 = r.rolling(21).sum()
    X = {"dgs2_chg21": fred("DGS2").diff(21), "dgs2_chg5": fred("DGS2").diff(5), "irx_chg21": al(yf("IRX")).diff(21), "t10y3m": fred("T10Y3M"),
         "move": al(yf("MOVE")), "move_chg21": al(yf("MOVE")).diff(21), "bei_chg21": fred("T10YIE").diff(21), "real_chg21": fred("DFII10").diff(21),
         "tlt_ret21": lr(yf("TLT")), "hyg_rel21": lr(yf("HYG")) - lr(yf("IEF")), "lqd_rel21": lr(yf("LQD")) - lr(yf("IEF")),
         "ted_chg21": fred("TEDRATE").diff(21), "nfci_chg4": fred("NFCI", True).diff(20), "stl_chg4": fred("STLFSI4", True).diff(20),
         "bkx_rel21": lr(yf("BKX")) - spx21, "djt_rel21": lr(yf("DJT")) - spx21, "sox_rel21": lr(yf("SOX")) - spx21, "rsp_rel21": lr(yf("RSP")) - spy,
         "def_rel21": (lr(yf("XLU")) + lr(yf("XLP"))) / 2 - (lr(yf("XLY")) + lr(yf("XLK"))) / 2,
         "cor3m": cboe("COR3M"), "cor3m_chg21": cboe("COR3M").diff(21), "copper_ret21": lr(yf("HG_F")), "cu_au_rel21": lr(yf("HG_F")) - lr(yf("GC_F")),
         "eem_rel21": lr(yf("EEM")) - spy, "efa_rel21": lr(yf("EFA")) - spy, "audjpy_ret21": lr(yf("AUDJPY_X")), "usdchf_ret21": lr(yf("CHF_X")),
         "ovx": cboe("OVX"), "gvz": cboe("GVZ")}
    cl = pd.to_numeric(pd.read_csv(os.path.join(extra, "fred_ICSA.csv"), index_col=0, parse_dates=True).iloc[:, 0], errors="coerce").dropna()
    cl = np.log(cl.rolling(4).mean()).diff(26); cl.index = cl.index + pd.Timedelta(days=7)
    X["claims"] = cl.reindex(r.index.union(cl.index)).ffill(limit=10).reindex(r.index)
    v = al(yf("SPY", "Volume")); X["vol_surge"] = v.rolling(5).mean() / v.rolling(63).mean()
    g = pd.read_csv(os.path.join(extra, "yf_GSPC.csv"), index_col=0, parse_dates=True); rg = al((g["High"] - g["Low"]) / g["Close"])
    X["range_surge"] = rg.rolling(5).mean() / rg.rolling(63).mean()
    return X


def on_state(x, side):
    p = x.dropna().expanding(min_periods=MIN_HISTORY).rank(pct=True).reindex(x.index)
    return ((p >= 0.80) if side == "high" else (p <= 0.20)).where(p.notna()).shift(1)


def run(base, extra):
    raw = {f[:-4]: open(os.path.join(base, f)).read() for f in os.listdir(base) if f.endswith(".csv")}
    r, vix, _ = load(raw); vix = vix.reindex(r.index); X = build(r, extra)
    rv2 = (r ** 2).rolling(HV).mean().shift(-HV) * 252 * 1e4
    y = ((vix ** 2 - rv2) / (2 * vix)).dropna(); big = np.sqrt(rv2.reindex(y.index)) >= 1.5 * vix.reindex(y.index)
    eps = episodes(big); rows = []
    for lab, key, side in FAMILY3:
        off = on_state(X[key], side); never = pd.Series(False, index=r.index).where(off.notna())
        a0, d0 = marked_ladder(r, vix, never); a1, d1 = marked_ladder(r, vix, off, close_out=True, cost=CLOSE_COST); a2, d2 = marked_ladder(r, vix, off)
        o = off.reindex(y.index); ok = o.notna(); ys, ob = y[ok], o[ok].astype(bool)
        rng = np.random.default_rng(SEED); ov, yv = ob.values, ys.values
        null = np.array([yv[np.roll(ov, int(j))].mean() for j in rng.integers(252, len(ov) - 252, N_PERM)])
        first = ys.index[0]; mine = [(a, b) for a, b in eps if y.index[a] >= first]
        full = o.reindex(y.index).fillna(False).astype(bool).values
        seen = sum(bool(full[a: min(len(full), b + HV + 1)].any()) for a, b in mine)
        ahead = sum(bool(full[a]) for a, b in mine)                               # ON on the day of the first losing tranche
        rows.append({"signal": lab, "from": first.year, "on": float(ob.mean()), "pnl_every": a0, "pnl_rule": a1, "dd_every": d0, "dd_rule": d1, "dd_stop_only": d2,
                     "ratio_every": a0 / abs(d0), "ratio_rule": a1 / abs(d1), "y_on": float(ys[ob].mean()), "y_all": float(ys.mean()),
                     "p": float((1 + (null <= yv[ob].mean()).sum()) / (N_PERM + 1)), "episodes": len(mine), "on_at_start": ahead, "on_during": seen})
    S = pd.DataFrame(rows)
    # the alerts of the fast VIX trigger: is the variable different when the alert is followed by a large loss?
    from scipy.stats import mannwhitneyu
    avg = vix.rolling(WINDOW).mean(); trig = ((vix >= vix.rolling(WINDOW).max()) & (vix >= JUMP * avg)).where(avg.notna())
    held = (trig.astype(float).rolling(FAST_HOLD, min_periods=1).max() > 0).where(trig.notna()).shift(1).reindex(y.index).fillna(False).astype(bool)
    idx = np.flatnonzero(held.values); runs = []; s = p = idx[0]
    for i in idx[1:]:
        if i - p > FAST_HOLD:
            runs.append((s, p)); s = i
        p = i
    runs.append((s, p))
    win = [(y.index[a], r.index[min(len(r) - 1, r.index.get_loc(y.index[b]) + HV)]) for a, b in eps]
    al_rows = []
    for a, b in runs:
        t = r.index[r.index.get_loc(y.index[a]) - 1]
        row = {"date": t, "true": any(y.index[a] <= e and y.index[b] >= s_ for s_, e in win)}
        row.update({k: float(X[k].loc[t]) for _, k, _ in FAMILY3})
        al_rows.append(row)
    A = pd.DataFrame(al_rows); cmp_rows = []
    for lab, key, side in FAMILY3:
        x = A[[key, "true"]].dropna(); nt, nf = int(x["true"].sum()), int((~x["true"]).sum())
        if nt < 8 or nf < 16:
            cmp_rows.append({"signal": lab, "alerts": len(x), "true": nt, "p": np.nan}); continue
        cmp_rows.append({"signal": lab, "alerts": len(x), "true": nt, "med_true": float(x[key][x["true"]].median()), "med_false": float(x[key][~x["true"]].median()),
                         "p": float(mannwhitneyu(x[key][x["true"]], x[key][~x["true"]]).pvalue)})
    return S, pd.DataFrame(cmp_rows), A, {"start": str(y.index[0].date()), "end": str(y.index[-1].date()), "episodes": len(eps)}


if __name__ == "__main__":
    a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    S, C, A, info = run(a["--base"], a["--extra"])
    S.to_csv(os.path.join(HERE, "exploration_family3.csv"), index=False); C.to_csv(os.path.join(HERE, "exploration_family3_alerts.csv"), index=False)
    bar = 0.05 / len(S); f1 = lambda v: f"{v:+.1f}"
    L = ["# Exploration, third family: signals that are not built on the VIX", "",
         f"*Generated by [`explore_family3.py`](explore_family3.py). An exploration, not a test: the years and the {info['episodes']} loss episodes are those of "
         f"[`EXPLORATION.md`](EXPLORATION.md), and this is the third family screened on them ({len(S)} signals here, after 30). The list was written before its first run "
         "and is reported whole. Nothing below is retained as a result.*", "",
         f"Seller of 1M S&P 500 variance at the VIX, {info['start']} to {info['end']}. Each signal is ON when its variable is in the top or bottom fifth of its own past "
         f"(read at the previous close). On an ON day the seller does not sell and closes open tranches, buying the remaining variance back {CLOSE_COST:.0%} above the VIX. "
         "Each row is compared with selling every day over the same dates, since the series start in different years. "
         f"p: time-shift test that the seller's P&L per tranche is lower on ON days; with {len(S)} signals the bar is {bar:.4f}.", "",
         "| Signal | From | Days ON | P&L per year: every day → rule | Max drawdown: every day → rule | Ratio: every day → rule | P&L per tranche: ON days vs all | p | ON at the start of episodes | ON during |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for _, m in S.sort_values("p").iterrows():
        L.append(f"| {m['signal']} | {m['from']} | {m['on']:.0%} | {f1(m['pnl_every'])} → {f1(m['pnl_rule'])} | {f1(m['dd_every'])} → {f1(m['dd_rule'])} | "
                 f"{m['ratio_every']:.2f} → {m['ratio_rule']:.2f} | {m['y_on']:+.2f} vs {m['y_all']:+.2f} | {m['p']:.3f} | {m['on_at_start']} of {m['episodes']} | {m['on_during']} of {m['episodes']} |")
    L += ["", "## Do these variables tell a real alert of the fast VIX trigger from a false one?", "",
          f"The fast trigger (VIX at a {WINDOW}-day high, {JUMP - 1:.0%} above its {WINDOW}-day average) fired {len(A)} times; {int(A['true'].sum())} alerts were followed by a large loss. "
          "For each variable, its value on the day of the alert is compared between the two groups (rank test). Same bar.", "",
          "| Variable behind the signal | Alerts with data | Followed by a large loss | Median, real alerts | Median, false alerts | p |", "|---|---|---|---|---|---|"]
    for _, m in C.sort_values("p").iterrows():
        L.append(f"| {m['signal']} | {m['alerts']} | {m['true']} | " + (f"{m['med_true']:+.3f} | {m['med_false']:+.3f} | {m['p']:.3f} |" if m["p"] == m["p"] else "too few | | |"))
    L += ["", "Limits specific to this family. The two financial-conditions indices (NFCI, St. Louis Fed) are re-estimated over their whole history at each release: "
          "the values used here are today's, not those published at the time, so their rows are flattered by hindsight. Most series start between 2002 and 2011 and "
          "cover 10 to 15 of the 18 episodes. Closing open tranches is what cuts the drawdown in almost every row, whatever the signal.",
          "", f"Sources: {SOURCES}", ""]
    open(os.path.join(HERE, "EXPLORATION_FAMILY3.md"), "w").write("\n".join(L)); print("\n".join(L))

#!/usr/bin/env python3
"""Plain summary: computes the extra results used in the preprint "Half of Peer Deposits After Five Years"
(regressions, first-year tests, skill intervals, ownership shares) and draws its ten figures.
Run after code/04_extended.py. It reads only files made by the earlier scripts.
Outputs: report/paper_stats.json and report/figures/paper/ (PDF and PNG)."""
import json, os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, seaborn as sns
H = os.path.dirname(os.path.abspath(__file__)); R = f"{H}/.."; F = f"{R}/report/figures/paper"; os.makedirs(F, exist_ok=True)
s = pd.read_parquet(f"{R}/data/processed/sites.parquet"); p = pd.read_parquet(f"{R}/data/processed/panel_branch_year.parquet")
S = json.load(open(f"{R}/report/stats.json")); X = json.load(open(f"{R}/report/extended.json")); T = f"{R}/report/tables"; Z = {}
TERR = ["PR", "GU", "VI", "MP", "AS", "FM", "PW", "MH"]
new = s[s.genuine_new & ~s.state.isin(TERR)].copy(); h = new.loc[(new.first_year.between(1995, 2021))].copy()
v = p[p.dep_valid]; w = v[v.site_id.isin(new.site_id)].pivot(index="site_id", columns="site_age", values="peer_ratio")
h["c5"] = (h.exit_type.str.startswith("closed") & (h.last_year < h.first_year + 5)).astype(float); h["r5"] = h.site_id.map(w[5]); h["r0"] = h.site_id.map(w[0])
h["reach"] = (h.site_id.map(v[v.peer_ratio >= 1].groupby("site_id").site_age.min()).fillna(99) <= 5).astype(float)
SZ = ["under_1b", "1b_10b", "10b_100b", "over_100b"]; MK = ["large_metro", "small_metro", "micropolitan", "rural"]
SL = dict(zip(SZ, [r"$<$\$1B", r"\$1B–\$10B", r"\$10B–\$100B", r"$\geq$\$100B"])); ML = dict(zip(MK, ["Large metro", "Small metro", "Micropolitan", "Rural"]))

# ---- descriptive statistics
d = p[(p.site_age == 0) & p.site_id.isin(h.site_id)]
Z["desc"] = dict(banks=int(h.open_cert.nunique()), states=int(h.state.nunique()), counties=int(h.county.nunique()), asset_q=[float(x) for x in (h.asset_k / 1e6).quantile([.25, .5, .75])],
    pop_q=[float(x) for x in h.county_pop.quantile([.25, .5, .75])], dep0_q=[float(x) for x in h.site_id.map(v[v.site_age == 0].set_index("site_id").deposits_k).quantile([.25, .5, .75])],
    peer_q=[float(x) for x in d.peer_median_k.quantile([.25, .5, .75])], peern_med=float(d.peer_n.median()), top10=float(h.open_cert.value_counts(normalize=True).head(10).sum()),
    single=float((h.groupby("open_cert").size() == 1).mean()), former=float((h.entry_type != "new_site").mean()), county_level=float((d.peer_level == "county").mean()))
Z["ratio_q"] = {str(k): [float(x) for x in w.loc[w.index.isin(h.site_id), k].quantile([.1, .25, .5, .75, .9])] + [int(w.loc[w.index.isin(h.site_id), k].notna().sum())] for k in range(6)}

# ---- yearly closing risk
K = pd.read_csv(f"{T}/survival_curves.csv"); a = K[K.group == "all"].copy(); a["haz"] = a.closed / a.at_risk; a["se"] = np.sqrt(a.haz * (1 - a.haz) / a.at_risk)
Z["hazard"] = {int(r.year): float(r.haz) for r in a.itertuples()}

# ---- adjusted differences: linear probability model, errors clustered by opening bank
def lpm(y):
    q = h[h[y].notna()]; cols, names = [np.ones(len(q))], ["const"]
    for col, base, lv in [("size_class", "under_1b", SZ), ("market_type", "large_metro", MK)]:
        for l in lv:
            if l != base: cols.append((q[col] == l).astype(float).values); names.append(l)
    cols.append((q.entry_type != "new_site").astype(float).values); names.append("former_address")
    for yr in range(1996, 2022): cols.append((q.first_year == yr).astype(float).values); names.append(f"y{yr}")
    A = np.column_stack(cols); Y = q[y].values; iv = np.linalg.inv(A.T @ A); b = iv @ A.T @ Y; e = Y - A @ b
    g = pd.factorize(q.open_cert)[0]; G = g.max() + 1; U = np.zeros((G, A.shape[1])); np.add.at(U, g, A * e[:, None]); n, k = A.shape
    V = iv @ (U.T @ U) @ iv * G / (G - 1) * (n - 1) / (n - k); se = np.sqrt(np.diag(V))
    return {m: [float(b[i]), float(se[i])] for i, m in enumerate(names) if not m.startswith("y") and m != "const"} | {"n": n, "clusters": int(G), "r2": float(1 - (e @ e) / ((Y - Y.mean()) ** 2).sum())}
Z["lpm_closed5"], Z["lpm_reach5"] = lpm("c5"), lpm("reach")

# ---- does splitting the reference class help? bank-clustered bootstrap of the score difference
tr, te = h.loc[(h.first_year <= 2010)], h.loc[(h.first_year >= 2015)].copy(); tr = tr.assign(sm=tr.size_class + "|" + tr.market_type); te["sm"] = te.size_class + "|" + te.market_type
base = (tr.c5.mean() - te.c5) ** 2; rng = np.random.default_rng(2026); idx = list(te.reset_index(drop=True).groupby("open_cert").indices.values()); Z["skill"] = {}
draws = [np.concatenate([idx[i] for i in rng.integers(0, len(idx), len(idx))]) for _ in range(1000)]
for name, key in [("size", "size_class"), ("market", "market_type"), ("size_market", "sm")]:
    t = tr.groupby(key).c5.agg(["mean", "size"]); t = t[t["size"] >= 100]["mean"]; f = te[key].map(t).fillna(tr.c5.mean()); sc = ((f - te.c5) ** 2).values
    B = [1 - sc[i].mean() / base.values[i].mean() for i in draws]; Z["skill"][name] = [float(1 - sc.mean() / base.mean()), *map(float, np.percentile(B, [2.5, 97.5]))]
clim = te.c5.mean(); Z["best_constant_brier"] = float(clim * (1 - clim)); Z["test_banks"] = len(idx)
Z["corr_r0_c5"] = {q: float(g.c5.mean()) for q, g in h[h.r0.notna()].groupby(pd.qcut(h.r0, 4, labels=["q1", "q2", "q3", "q4"]), observed=True)}
Z["r0_cuts"] = [float(x) for x in h.r0.quantile([.25, .5, .75])]
g5 = h[h.r0.notna() & h.r5.notna()]; Z["r5_by_r0"] = {q: float(g.r5.median()) for q, g in g5.groupby(pd.qcut(g5.r0, 4, labels=["q1", "q2", "q3", "q4"]), observed=True)}
Z["spearman_r0_r5"] = float(g5.r0.corr(g5.r5, method="spearman")); Z["spearman_r1_r5"] = float(h.site_id.map(w[1]).corr(h.r5, method="spearman"))
assert abs(h.c5.mean() - S["closed5"]) < 1e-9 and len(h) == S["openings_headline"]
# ---- does a site's own early position help? classes = quartiles set on openings through 2010, scored on openings 2015-2021
def early(age):
    q = h.assign(r=h.site_id.map(w[age])).dropna(subset=["r"]); q["late"] = (h.exit_type.str.startswith("closed") & (h.last_year < h.first_year + 5) & (h.last_year >= h.first_year + age)).astype(float)
    a_, b_ = q[q.first_year <= 2010], q[q.first_year >= 2015].copy(); cut = [-np.inf, *a_.r.quantile([.25, .5, .75]), np.inf]; ka, kb = pd.cut(a_.r, cut, labels=False), pd.cut(b_.r, cut, labels=False)
    pr = kb.map(a_.late.groupby(ka).mean()); sc, bs = ((pr - b_.late) ** 2).values, ((a_.late.mean() - b_.late) ** 2).values
    def pin(cls): 
        t, u = a_[a_.r5.notna()], b_[b_.r5.notna()]; L = np.zeros(len(u))
        for t_ in (.1, .25, .5, .75, .9):
            f = kb[u.index].map(t.r5.groupby(ka[t.index]).quantile(t_)) if cls else t.r5.quantile(t_); e = u.r5 - f; L += np.maximum(t_ * e, (t_ - 1) * e).values
        return L / 5, u
    (l1, u), (l0, _) = pin(True), pin(False); r = np.random.default_rng(2026)
    def boot(num, den, banks):
        g = list(pd.Series(range(len(banks))).groupby(banks.values).indices.values()); B = []
        for _ in range(1000): i = np.concatenate([g[j] for j in r.integers(0, len(g), len(g))]); B.append(1 - num[i].mean() / den[i].mean())
        return [float(1 - num.mean() / den.mean()), *map(float, np.percentile(B, [2.5, 97.5]))]
    qa = pd.qcut(q.r, 4, labels=False); return dict(train=len(a_), test=len(b_), test_ratio=len(u), brier=[float(bs.mean()), float(sc.mean())], brier_skill=boot(sc, bs, b_.open_cert), qloss=[float(l0.mean()), float(l1.mean())], qloss_skill=boot(l1, l0, u.open_cert),
        cuts=[float(x) for x in q.r.quantile([.25, .5, .75])], closed=[float(x) for x in q.late.groupby(qa).mean()], r5=[[float(x) for x in q.r5.groupby(qa).quantile(z)] for z in (.1, .25, .5, .75, .9)], spearman=float(q.r.corr(q.r5, method="spearman")), n=len(q))
Z["early"] = {str(a): early(a) for a in (0, 1)}
json.dump(Z, open(f"{R}/report/paper_stats.json", "w"), indent=1)

# ---- figures
sns.set_theme(context="paper", style="ticks", font="serif", font_scale=1.05, rc={"font.serif": ["TeX Gyre Pagella", "Palatino", "DejaVu Serif"], "mathtext.fontset": "cm", "axes.linewidth": .8, "xtick.direction": "in", "ytick.direction": "in",
    "xtick.top": True, "ytick.right": True, "xtick.minor.visible": True, "ytick.minor.visible": True, "legend.frameon": False, "axes.grid": True, "grid.linestyle": ":", "grid.linewidth": .5, "grid.color": "#c4c4c4", "pdf.fonttype": 3})
C = sns.color_palette("colorblind"); pal = [C[0], C[1], C[2], C[3]]; LS = ["-", "--", "-.", ":"]
def save(fig, n): fig.savefig(f"{F}/{n}.pdf", bbox_inches="tight", pad_inches=.03); fig.savefig(f"{F}/{n}.png", dpi=200, bbox_inches="tight", pad_inches=.03); plt.close(fig)
one, two = (3.45, 2.75), (7.1, 2.9)

q = pd.DataFrame(Z["ratio_q"]).T; q.index = q.index.astype(int)
fig, ax = plt.subplots(figsize=one); ax.fill_between(q.index, q[0], q[4], color=C[0], alpha=.13, lw=0, label="10th–90th pct."); ax.fill_between(q.index, q[1], q[3], color=C[0], alpha=.28, lw=0, label="25th–75th pct.")
ax.plot(q.index, q[2], "-o", color=C[0], ms=4.5, label="Median"); ax.axhline(1, color="k", ls="--", lw=.9); ax.text(4.95, 1.02, "established peer level", fontsize=7.5, ha="right")
ax.set(xlabel=r"Survey age $k$ (years)", ylabel=r"Peer ratio $R_{i,k}$", xlim=(0, 5), ylim=(0, 1.6)); ax.xaxis.set_minor_locator(plt.NullLocator()); ax.legend(loc="upper left", fontsize=7.5); save(fig, "fig1_ramp")

fig, ax = plt.subplots(figsize=one)
for k, c, l in [(1, C[1], "-"), (3, C[2], "--"), (5, C[0], "-.")]: sns.kdeplot(x=np.log10(h.site_id.map(w[k]).clip(.005, 30).dropna()), ax=ax, color=c, ls=l, lw=1.5, bw_adjust=.9, label=f"$k={k}$")
ax.axvline(0, color="k", ls="--", lw=.9); ax.set(xlabel=r"Peer ratio $R_{i,k}$ (log scale)", ylabel="Density", xlim=(-2, 1)); ax.set_xticks([-2, -1, 0, 1], ["0.01", "0.1", "1", "10"]); ax.legend(loc="upper left", fontsize=8); save(fig, "fig2_density")

fig, ax = plt.subplots(1, 2, figsize=two, sharey=True)
for A_, keys, lab in [(ax[0], SZ, SL), (ax[1], MK, ML)]:
    for g, c, l in zip(keys, pal, LS):
        k = K[(K.group == g)]; A_.step([0, *k.year], [1, *k.survival], where="post", color=c, ls=l, lw=1.4, label=lab[g]); A_.fill_between([0, *k.year], [1, *k.low], [1, *k.high], step="post", color=c, alpha=.15, lw=0)
    A_.set(xlabel="Years since first survey", xlim=(0, 15), ylim=(.5, 1)); A_.set_xticks(range(0, 16, 3)); A_.legend(loc="lower left", fontsize=8, handlelength=2.2, bbox_to_anchor=(0, 0))
ax[0].set_ylabel(r"Survival $\hat S(k)$"); ax[0].set_title("(a) Bank assets at opening", fontsize=9); ax[1].set_title("(b) Market type", fontsize=9); fig.tight_layout(); save(fig, "fig3_survival")

fig, ax = plt.subplots(figsize=one); ax.errorbar(a.year, 100 * a.haz, 196 * a.se, fmt="o-", color=C[3], ms=4, lw=1.2, capsize=2); ax.set(xlabel=r"Year $k$ since first survey", ylabel="Closing in year $k$ (%)", xlim=(.4, 15.6), ylim=(0, 4.5)); save(fig, "fig4_hazard")

cr = pd.read_csv(f"{T}/time_to_peer_level.csv"); cr = cr[cr.group == "all"]; fig, ax = plt.subplots(figsize=one)
for l, c, ls, m in [(.5, C[0], "-", "o"), (.75, C[1], "--", "s"), (1.0, C[2], "-.", "^")]: k = cr[cr.level == l]; ax.plot(k.year, 100 * k.share_reached, ls=ls, marker=m, ms=3.5, color=c, label=f"$\\tau={l:g}$")
ax.axhline(50, color="k", lw=.7, ls=":"); ax.set(xlabel="Years since first survey", ylabel=r"Sites reaching $R\geq\tau$ (%)", xlim=(0, 15), ylim=(0, 80)); ax.set_xticks(range(0, 16, 3)); ax.legend(loc="upper left", fontsize=8); save(fig, "fig5_reach")

c5 = h.pivot_table(index="market_type", columns="size_class", values="c5", aggfunc="mean").loc[MK, SZ] * 100; n5 = h.pivot_table(index="market_type", columns="size_class", values="c5", aggfunc="size").loc[MK, SZ]; r5 = h.pivot_table(index="market_type", columns="size_class", values="r5", aggfunc="median").loc[MK, SZ]
fig, ax = plt.subplots(1, 2, figsize=(7.1, 2.75))
for A_, m, fmt, cm, t in [(ax[0], c5, "{:.1f}", "rocket_r", "(a) Closed within five years (%)"), (ax[1], r5, "{:.2f}", "mako_r", "(b) Median peer ratio at year 5")]:
    small = n5 < 30; an = np.array([["" if small.iloc[i, j] else fmt.format(m.iloc[i, j]) + f"\n(n={n5.iloc[i, j]:,})" for j in range(4)] for i in range(4)])
    sns.heatmap(m.mask(small), annot=an, fmt="", cmap=cm, ax=A_, cbar_kws={"shrink": .9}, linewidths=.8, annot_kws={"size": 7}, xticklabels=[SL[x] for x in SZ], yticklabels=[ML[x] for x in MK]); A_.set(xlabel="", ylabel=""); A_.set_title(t, fontsize=9); A_.tick_params(which="both", length=0); A_.grid(False); A_.minorticks_off(); A_.tick_params(axis="x", rotation=20); A_.set_facecolor("#eeeeee")
fig.tight_layout(); save(fig, "fig6_heatmap"); Z["cells"] = {"c5": c5.to_dict(), "n": n5.to_dict(), "r5": r5.to_dict()}

g = h.groupby("first_year").agg(c5=("c5", "mean"), n=("c5", "size"), r5=("r5", "median")); g["se"] = np.sqrt(g.c5 * (1 - g.c5) / g.n); fig, ax = plt.subplots(1, 2, figsize=two)
ax[0].errorbar(g.index, 100 * g.c5, 196 * g.se, fmt="o-", ms=3.5, lw=1.1, capsize=1.5, color=C[3]); ax[0].axhline(100 * h.c5.mean(), color="k", ls="--", lw=.8); ax[0].set(xlabel="Opening cohort", ylabel="Closed within five years (%)", ylim=(0, 24)); ax[0].set_title("(a) Closings", fontsize=9)
ax[1].plot(g.index, g.r5, "s-", ms=3.5, lw=1.1, color=C[0]); ax[1].axhline(h.r5.median(), color="k", ls="--", lw=.8); ax[1].set(xlabel="Opening cohort", ylabel=r"Median $R_{i,5}$", ylim=(.3, .7)); ax[1].set_title("(b) Deposit ramp", fontsize=9); fig.tight_layout(); save(fig, "fig7_cohorts"); Z["cohort_range"] = dict(c5=[float(g.c5.min()), int(g.c5.idxmin()), float(g.c5.max()), int(g.c5.idxmax())], r5=[float(g.r5.min()), int(g.r5.idxmin()), float(g.r5.max()), int(g.r5.idxmax())])

e = pd.read_csv(f"{T}/events_by_year.csv", index_col=0).loc[2001:]; fig, ax = plt.subplots(figsize=one); ax.plot(e.index, e.new_sites, "-o", ms=3, color=C[0], label="New sites"); ax.plot(e.index, e.closings, "--s", ms=3, color=C[3], label="Closings"); ax.set(xlabel="Survey year", ylabel="Sites per year", ylim=(0, 4200)); ax.legend(loc="upper right", ncol=2, fontsize=7.5); save(fig, "fig8_flows")

sn = pd.DataFrame(S["sensitivity"]); lab = ["Baseline", "Excl. former branch addresses", "Openings from 1997 on", "Excl. at peer level in year 0", "Excl. within 3 mi of own closing", "Excl. largest opener", "Replacements count as closings", "Add low-start undated sites", "Add all undated sites"]
fig, ax = plt.subplots(figsize=(3.45, 2.9)); y = np.arange(9)[::-1]; ax.plot(100 * sn.closed_by_year5, y, "D", color=C[0], ms=5); ax.hlines(y, 100 * sn.closed_by_year5[0], 100 * sn.closed_by_year5, color=C[0], lw=1); ax.axvline(100 * sn.closed_by_year5[0], color="k", ls="--", lw=.8); ax.axvspan(100 * X["cluster_ci"]["closed5"][1], 100 * X["cluster_ci"]["closed5"][2], color="0.85", lw=0, zorder=0)
ax.set_yticks(y, lab, fontsize=7.5); ax.yaxis.set_minor_locator(plt.NullLocator()); ax.set(xlabel="Closed within five years (%)", xlim=(11, 19)); save(fig, "fig9_sensitivity")
E1 = Z["early"]["1"]; fig, ax = plt.subplots(1, 2, figsize=two); xs = np.arange(4); nm = ["Lowest", "2nd", "3rd", "Highest"]
for j, (k, c) in enumerate([("0", C[1]), ("1", C[0])]): ax[0].bar(xs + (j - .5) * .36, [100 * z for z in Z["early"][k]["closed"]], .34, color=c, label=["First survey", "One year later"][j])
ax[0].set(xticks=xs, ylabel="Later closed by year 5 (%)", xlabel="Quarter of the peer-ratio distribution", ylim=(0, 22)); ax[0].set_xticklabels(nm); ax[0].legend(loc="upper right", fontsize=8); ax[0].set_title("(a) Closing", fontsize=9)
rr = np.array(E1["r5"]); ax[1].bar(xs, rr[3] - rr[1], .5, bottom=rr[1], color=C[0], alpha=.35); ax[1].vlines(xs, rr[0], rr[4], color=C[0], lw=1); ax[1].hlines(rr[2], xs - .25, xs + .25, color="k", lw=1.6); ax[1].axhline(1, color="k", ls="--", lw=.8)
ax[1].set(xticks=xs, ylabel=r"Peer ratio at year 5", xlabel="Quarter of the peer ratio at year 1", ylim=(0, None)); ax[1].set_xticklabels(nm); ax[1].set_title("(b) Year-5 deposits", fontsize=9)
for A_ in ax: A_.xaxis.set_minor_locator(plt.NullLocator())
fig.tight_layout(); save(fig, "fig10_early")
json.dump(Z, open(f"{R}/report/paper_stats.json", "w"), indent=1); print(json.dumps(Z["early"], indent=0)); 0 and print(json.dumps({k: Z[k] for k in Z if k != "cells"}, indent=0)); print(c5.round(1), n5, r5.round(3))

# ---- why the closing side does not carry over: closing by early class, older against newer openings
for age in (0, 1):
    q = h.assign(r=h.site_id.map(w[age])).dropna(subset=["r"]); q["late"] = (h.exit_type.str.startswith("closed") & (h.last_year < h.first_year + 5) & (h.last_year >= h.first_year + age)).astype(float)
    a_ = q[q.first_year <= 2010]; b_ = q[q.first_year >= 2015]; cut = [-np.inf, *a_.r.quantile([.25, .5, .75]), np.inf]
    Z["early"][str(age)] |= {"train_by": [float(x) for x in a_.late.groupby(pd.cut(a_.r, cut, labels=False)).mean()], "test_by": [float(x) for x in b_.late.groupby(pd.cut(b_.r, cut, labels=False)).mean()], "test_n": [int(x) for x in pd.cut(b_.r, cut, labels=False).value_counts().sort_index()]}
    b2 = b_[b_.state.notna()]; u = b_[b_.r5.notna()]; t = a_[a_.r5.notna()]; ku, kt = pd.cut(u.r, cut, labels=False), pd.cut(t.r, cut, labels=False)
    for lo, hi in ((.25, .75), (.1, .9)): Z["early"][str(age)][f"cover{lo}"] = float(((u.r5 >= ku.map(t.r5.groupby(kt).quantile(lo))) & (u.r5 <= ku.map(t.r5.groupby(kt).quantile(hi)))).mean())
Z["events_flow"] = {str(y): [int(e.new_sites[y]), int(e.closings[y])] for y in e.index}
json.dump(Z, open(f"{R}/report/paper_stats.json", "w"), indent=1)

# ---- ownership after five years: passed to another organization, or reorganized under the same holding company
ev = pd.read_parquet(f"{R}/data/processed/branch_events.parquet"); ev = ev[ev.site_id.isin(h.site_id)]; ev = ev[(ev.year - ev.site_id.map(h.set_index("site_id").first_year)).between(1, 5)]
o = h.set_index("site_id"); sold = pd.Series(o.index.isin(ev[ev.event_type == "acquired_by_other_bank"].site_id), o.index); c5_ = o.c5 == 1
f5 = p[p.site_age == 5].drop_duplicates("site_id").set_index("site_id").cert.reindex(o.index); op = f5.notna(); df = op & (f5 != o.open_cert)
Z["owner"] = dict(open5=int(op.sum()), diff=float(df[op].mean()), sold=float((df & sold)[op].mean()), reorg=float((df & ~sold)[op].mean()), closed=float(c5_.mean()), closed_after_sale=float((c5_ & sold).mean()), sold_not_closed=float((~c5_ & sold).mean()), closed_or_sold=float((c5_ | sold).mean()), closed_or_any=float((c5_ | df).mean()))
assert abs(Z["owner"]["closed_or_sold"] - X["closed_or_changed_bank5"]) < 1e-9 and abs(Z["owner"]["diff"] - S["changed_bank5"]) < 1e-9
json.dump(Z, open(f"{R}/report/paper_stats.json", "w"), indent=1)

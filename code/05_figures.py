#!/usr/bin/env python3
"""Plain summary: draws the three charts and writes the spreadsheet of new sites.
Add --draft to stamp the charts as a draft."""
import json, os, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
F, T, P = f"{ROOT}/report/figures", f"{ROOT}/report/tables", f"{ROOT}/data/processed"
os.makedirs(F, exist_ok=True); FINAL = "--draft" not in sys.argv
S = json.load(open(f"{ROOT}/report/stats.json"))
BLUE, ORANGE, INK, MUTE, GRID, BG = "#257de0", "#f47230", "#191919", "#666666", "#e4e4e4", "#ffffff"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": INK, "axes.labelcolor": MUTE, "xtick.color": MUTE, "ytick.color": MUTE,
    "axes.edgecolor": GRID, "figure.facecolor": BG, "axes.facecolor": BG, "axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left", "axes.titleweight": "bold"})
NOTE = f"FDIC Summary of Deposits, 30 June {S['first_year']}-{S['last_year']}; U.S. Census Bureau. "


def save(fig, name, note):
    fig.text(0.01, 0.01, NOTE + note, fontsize=8, color=MUTE, va="bottom", wrap=True)
    if not FINAL:
        fig.text(0.99, 0.985, "DR" + "AFT, not yet verified", ha="right", va="top", fontsize=9, color="#b3261e")
    fig.savefig(f"{F}/{name}.png", dpi=160); plt.close(fig)


s = pd.read_parquet(f"{P}/sites.parquet"); p = pd.read_parquet(f"{P}/panel_branch_year.parquet")
terr = ["PR", "GU", "VI", "MP", "AS", "FM", "PW", "MH"]
new = s[s.genuine_new & ~s.state.isin(terr)].copy(); base = new.loc[(new.first_year.between(S["cohort_first"], S["cohort_last"]))]
v = p[p.dep_valid & p.site_id.isin(base.site_id) & p.site_age.between(0, 5)]
q = v.groupby("site_age").peer_ratio.quantile([.25, .5, .75]).unstack() * 100
q.round(2).to_csv(f"{T}/figure1_data.csv")

fig, ax = plt.subplots(figsize=(8.6, 5.4)); fig.subplots_adjust(left=.1, right=.8, top=.86, bottom=.19)
ax.fill_between(q.index, q[.25], q[.75], color=BLUE, alpha=.18, lw=0); ax.plot(q.index, q[.5], color=BLUE, lw=2, marker="o", ms=8, mec=BG, mew=2)
ax.axhline(100, color=MUTE, lw=1.2, ls=(0, (4, 3)))
for y, t in [(100, "Typical established\nlocal branch"), (q[.5][5], "Median new site"), (q[.75][5], "Top quarter\nstarts here"), (q[.25][5], "Bottom quarter\nends here")]:
    ax.annotate(t, (5.12, y), va="center", fontsize=9.5, annotation_clip=False, color=INK)
for a in (1, 3, 5): ax.annotate(f"{q[.5][a]:.0f}%", (a, q[.5][a]), xytext=(0, 10), textcoords="offset points", ha="center", weight="bold")
ax.set(xlim=(-.1, 5.05), ylim=(0, 112), xlabel="June surveys since the site first appeared", ylabel="Deposits as % of established local branches"); ax.grid(axis="y", color=GRID, lw=.8); ax.set_axisbelow(True)
fig.suptitle("After five years, the typical new branch holds half\nthe deposits of an established neighbor", x=.02, ha="left", weight="bold", fontsize=13.5)
save(fig, "fig1_ramp", f"{S['openings_headline']:,} sites opened\n{S['cohort_first']}-{S['cohort_last']}; sites still reporting in each year.")

o = pd.read_csv(f"{T}/survival_by_group.csv")
lab = {"under_1b": "Bank under \\$1 billion", "1b_10b": "\\$1 to \\$10 billion", "10b_100b": "\\$10 to \\$100 billion", "over_100b": "\\$100 billion or more",
       "large_metro": "Metro, 1 million+ people", "small_metro": "Metro, under 1 million", "micropolitan": "Small-town (micropolitan)", "rural": "Rural"}
r = o[o.group.isin(lab)].set_index("group").loc[list(lab)]; y = np.array([9, 8, 7, 6, 4, 3, 2, 1])
fig, ax = plt.subplots(figsize=(8.6, 5.4)); fig.subplots_adjust(left=.3, right=.95, top=.86, bottom=.19)
ax.hlines(y, r.closed5_low * 100, r.closed5_high * 100, color=BLUE, lw=2); ax.plot(r.closed_by_year5 * 100, y, "o", color=BLUE, ms=9, mec=BG, mew=1.5)
for yy, a, h in zip(y, r.closed_by_year5 * 100, r.closed5_high * 100): ax.annotate(f"{a:.1f}%", (h, yy), xytext=(8, 0), textcoords="offset points", va="center", zorder=5, bbox=dict(fc=BG, ec="none", pad=1.5))
ax.axvline(S["closed5"] * 100, color=MUTE, lw=1.2, ls=(0, (4, 3))); ax.annotate(f"All new sites {S['closed5']*100:.1f}%", (S["closed5"] * 100 + .25, 9.75), ha="left", fontsize=9.5, color=MUTE)
ax.set(xticks=[0, 5, 10, 15, 20], yticks=y, xlim=(0, 21), ylim=(.4, 10.1), xlabel="Share of new sites closed within five years"); ax.set_yticklabels([lab[g] for g in r.index]); ax.tick_params(axis="y", length=0, labelcolor=INK); ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0f}%"); ax.grid(axis="x", color=GRID, lw=.8); ax.set_axisbelow(True); ax.spines["left"].set_visible(False)
fig.suptitle("About one new branch in eight closes within five years", x=.02, ha="left", weight="bold", fontsize=13.5)
save(fig, "fig2_closures", "Bars show 95% intervals.\nBank size is total assets in the opening year, not adjusted for inflation.")

e = pd.read_csv(f"{T}/events_by_year.csv", index_col=0).loc[2001:]
fig, ax = plt.subplots(figsize=(8.6, 5.4)); fig.subplots_adjust(left=.1, right=.85, top=.86, bottom=.17)
for c, col, t, dy in [("new_sites", BLUE, "New sites", -190), ("closings", ORANGE, "Closings", 190)]:
    ax.plot(e.index, e[c], color=col, lw=2); ax.plot(e.index[-1], e[c].iloc[-1], "o", color=col, ms=8, mec=BG, mew=1.5)
    ax.annotate(f"{t}\n{e[c].iloc[-1]:,}", (2026.5, e[c].iloc[-1] + dy), va="center", annotation_clip=False)
ax.set(ylim=(0, None), xlim=(2001, 2026.2), ylabel="Sites per survey year", xlabel="Survey year (12 months ending 30 June)"); ax.yaxis.set_major_formatter(lambda x, _: f"{x:,.0f}"); ax.grid(axis="y", color=GRID, lw=.8); ax.set_axisbelow(True)
fig.suptitle("Closings have outnumbered new sites every year since 2010" if (e.closings > e.new_sites).loc[2010:].all() and e.closings[2009] <= e.new_sites[2009] else "New branch sites and closings by year", x=.02, ha="left", weight="bold", fontsize=13.5)
save(fig, "fig3_openings_closings", "Main offices, retail-store,\nadministrative and internet sites removed. Starts in 2001, when FDIC event records can confirm both lines.")

w = p[p.dep_valid & p.site_age.isin([0, 1, 3, 5])].pivot(index="site_id", columns="site_age", values=["deposits_k", "peer_ratio"]); w.columns = [f"{a}_year{b}" for a, b in w.columns]
x = new.drop(columns=["genuine_new", "ever_main", "open_main", "ever_excluded_type", "retail_name", "metro", "close_hc", "open_hc", "clat", "clon", "est_survey", "open_type", "replaces_site", "pair_miles"]).merge(w, on="site_id", how="left")
x["established"] = x.established.dt.date; x["uninumbr"] = x.uninumbr.astype("Int64"); x["county_pop"] = x.county_pop.astype("Int64"); x["replaced_by_site"] = x.replaced_by_site.astype("Int64")
x["closed_within_5"] = np.where(x.first_year <= S["cohort_last"], (x.exit_type.str.startswith("closed") & (x.last_year < x.first_year + 5)).map({True: "yes", False: "no"}), "too early to tell")
x.sort_values(["first_year", "site_id"]).round(4).to_csv(f"{P}/new_sites.csv", index=False)
print("figures done;", len(x), "new sites written")

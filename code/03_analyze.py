#!/usr/bin/env python3
"""Plain summary: measures how new sites grew and how many closed, checks the results
against FDIC's own event records, and writes every number the documents quote.

Outputs: report/tables/*.csv, report/stats.json, data/processed/qa_report.txt
"""
import json, os
import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
P, T = f"{ROOT}/data/processed", f"{ROOT}/report/tables"
os.makedirs(T, exist_ok=True)
AGES, C0, C1, MIN_N = [1, 3, 5], 1995, 2021, 30     # 2021 openings are the last with a full five years by June 2026
s = pd.read_parquet(f"{P}/sites.parquet"); p = pd.read_parquet(f"{P}/panel_branch_year.parquet")
log = json.load(open(f"{P}/build_log.json")); S = {}; Q = []


def wilson(k, n, z=1.96):
    f = k / n; c = f + z * z / (2 * n); h = z * np.sqrt(f * (1 - f) / n + z * z / (4 * n * n)); q = 1 + z * z / n
    return (c - h) / q, (c + h) / q


ended = lambda x, k: (x.last_year < x.first_year + k)
def outcomes(x):
    """x: openings with at least five later surveys."""
    n = len(x); shut = x.exit_type.str.startswith("closed"); r = {"openings": n}
    for k in (1, 2, 3, 4, 5):
        r[f"closed_by_year{k}"] = (shut & ended(x, k)).mean()
    k5 = int((shut & ended(x, 5)).sum()); r["closed5_low"], r["closed5_high"] = wilson(k5, n)
    r["replaced_by_nearby_site_by_year5"] = ((x.exit_type == "relocated") & ended(x, 5)).mean()
    r["five_year_survival"] = 1 - k5 / n
    for k in AGES:
        r[f"reached_peer_level_by_year{k}"] = (x.first_reach <= k).mean()
    r["largest_bank_share_of_openings"] = x.open_cert.value_counts(normalize=True).iloc[0]
    return r


def ramp(x, k):
    y = wide.loc[wide.index.isin(x.site_id)]
    a, b = y[("deposits_k", k)].dropna(), y[("peer_ratio", k)].dropna()
    r = {"year": k, "sites_reporting": len(a)}
    for q in (10, 25, 50, 75, 90):
        r[f"deposits_k_p{q}"] = round(a.quantile(q / 100)) if len(a) else np.nan
        r[f"peer_ratio_p{q}"] = b.quantile(q / 100)
    r["share_at_or_above_peer"] = (b >= 1).mean()
    return r


v = p[p.dep_valid]
wide = v[v.site_age.isin(AGES + [0, 2, 4, 10])].pivot(index="site_id", columns="site_age", values=["deposits_k", "peer_ratio"])
s["first_reach"] = s.site_id.map(v[v.peer_ratio >= 1].groupby("site_id").site_age.min()).fillna(999)
new = s[s.genuine_new & s.state.isin(set(p.state)) & ~s.state.isin(["PR", "GU", "VI", "MP", "AS", "FM", "PW", "MH"])].copy()
base = new.loc[(new.first_year.between(C0, C1))].copy()
base["era"] = pd.cut(base.first_year, [1994, 1999, 2004, 2009, 2014, 2021], labels=["1995-1999", "2000-2004", "2005-2009", "2010-2014", "2015-2021"]).astype(str)
base["all"] = "all"; base["size_x_market"] = base.size_class + " | " + base.market_type
rows, rr = [], []
for by in ["all", "size_class", "market_type", "era", "size_x_market", "first_year"]:
    for g, x in base.groupby(by):
        if len(x) < MIN_N:
            rows.append({"group_by": by, "group": g, "openings": len(x), "note": "suppressed, fewer than 30 openings"}); continue
        rows.append({"group_by": by, "group": g, **outcomes(x)})
        rr += [{"group_by": by, "group": g, **ramp(x, k)} for k in AGES]
out, rmp = pd.DataFrame(rows), pd.DataFrame(rr)
out.round(4).to_csv(f"{T}/survival_by_group.csv", index=False); rmp.round(4).to_csv(f"{T}/ramp_by_group.csv", index=False)

core = s[~s.entry_type.isin(["excluded_type_or_retail", "main_office", "other_service_type"]) & ~s.ever_excluded_type & ~s.ever_main & ~s.retail_name]
fl = pd.DataFrame({"new_sites": core[core.genuine_new].groupby("first_year").size(),
    "relocations_new_id": core[core.entry_type == "relocation"].groupby("first_year").size(),
    "relocations_same_id": p[p.event == "relocation_same_id"].groupby("year").size(),
    "closings": core[core.exit_type == "closed"].groupby("last_year").size().rename(lambda y: y + 1),
    "closed_or_id_lost": core[core.exit_type == "closed_or_id_lost"].groupby("last_year").size().rename(lambda y: y + 1),
    "sites_reporting": p.groupby("year").size()}).fillna(0).astype(int)
fl.index.name = "survey_year"; fl.to_csv(f"{T}/events_by_year.csv")

# sensitivity
w5 = lambda x: ramp(x, 5)["peer_ratio_p50"]; w0 = wide[("peer_ratio", 0)]
def sens(name, x): 
    o = outcomes(x); return {"version": name, "openings": len(x), "closed_by_year5": o["closed_by_year5"], "median_peer_ratio_year5": w5(x), "reached_peer_level_by_year5": o["reached_peer_level_by_year5"]}
und = s[(s.entry_type == "undated_site") & s.first_year.between(C0, C1)]
y5cert = p[p.site_age == 5].set_index("site_id").cert
SN = pd.DataFrame([sens("headline", base),
    sens("excluding openings at a former branch address", base[base.entry_type == "new_site"]),
    sens("openings from 1997 on (retail-store codes reliable)", base[base.first_year >= 1997]),
    sens("excluding sites already at peer level in their first survey", base[~(base.site_id.map(w0) >= 1)]),
    sens("excluding openings within 3 miles of a same-bank closing", base[~(base.nearest_same_bank_closing_miles <= 3)]),
    sens("excluding the single largest opener", base[base.open_cert != base.open_cert.value_counts().index[0]]),
    sens("nearby replacements counted as closings", base.assign(exit_type=base.exit_type.replace("relocated", "closed"))),
    sens("adding undated sites that started below 25% of peer level", pd.concat([base, und[und.site_id.map(w0) < .25]])),
    sens("adding every undated site (upper bound)", pd.concat([base, und]))])
SN.round(4).to_csv(f"{T}/sensitivity.csv", index=False)

# checks against FDIC event records
def ev(c):
    h = pd.read_csv(f"{ROOT}/data/raw/history_{c}.csv.gz", low_memory=False, usecols=["EFFDATE", "UNINUM", "OFF_SERVTYPE"])
    h["sy"] = h.EFFDATE.str[:4].astype(int) + (h.EFFDATE.str[5:7].astype(int) > 6); return h
h = ev(711); m = new.loc[(new.first_year >= 2001) & new.uninumbr.notna()].merge(h.drop_duplicates("UNINUM"), left_on="uninumbr", right_on="UNINUM", how="left")
k = ev(721).sort_values("EFFDATE").drop_duplicates("UNINUM", keep="last")
c = s[s.exit_type.isin(["closed", "relocated"]) & (s.last_year >= 2000) & s.uninumbr.notna()].merge(k, left_on="uninumbr", right_on="UNINUM", how="left")
b = h[(h.OFF_SERVTYPE == 11) & h.sy.between(2001, 2026)].drop_duplicates("UNINUM").merge(s[["uninumbr", "entry_type"]].dropna(), left_on="UNINUM", right_on="uninumbr", how="left")
never = b.entry_type.isna(); kk = k.set_index("UNINUM").sy
shut_unseen = never & (b.UNINUM.map(kk) == b.sy)
a = outcomes(base); R = {q: ramp(base, q) for q in AGES}
ten = new.loc[(new.first_year.between(C0, 2016))]
S.update(first_year=1994, last_year=2026, rows_loaded=log["rows_loaded"], panel_rows=log["panel_rows"], panel_sites=log["panel_sites"],
    openings_all=int(len(new)), openings_headline=len(base), cohort_first=C0, cohort_last=C1,
    closed5=a["closed_by_year5"], closed5_low=a["closed5_low"], closed5_high=a["closed5_high"], closed3=a["closed_by_year3"], closed1=a["closed_by_year1"], survival5=a["five_year_survival"],
    replaced5=a["replaced_by_nearby_site_by_year5"], closed10=float((ten.exit_type.str.startswith("closed") & ended(ten, 10)).mean()),
    reach={str(q): a[f"reached_peer_level_by_year{q}"] for q in AGES},
    peer_ratio={str(q): {z: R[q][f"peer_ratio_p{z}"] for z in (10, 25, 50, 75, 90)} for q in AGES}, peer_ratio_year0=float(w0[w0.index.isin(base.site_id)].median()),
    deposits_k={str(q): {z: R[q][f"deposits_k_p{z}"] for z in (10, 25, 50, 75, 90)} for q in AGES},
    above_peer_year0=float((w0[w0.index.isin(base.site_id)] >= 1).mean()),
    by={g: {r.group: dict(openings=int(r.openings), closed5=r.closed_by_year5, reach5=r.reached_peer_level_by_year5,
        ratio5=float(rmp[(rmp.group_by == g) & (rmp.group == r.group) & (rmp.year == 5)].peer_ratio_p50.iloc[0])) for r in out[(out.group_by == g) & out.closed_by_year5.notna()].itertuples()} for g in ["size_class", "market_type", "era"]},
    changed_bank5=float((base.site_id.map(y5cert).dropna() != base.set_index("site_id").open_cert.reindex(base.site_id[base.site_id.map(y5cert).notna()]).values).mean()),
    check_opening_record=float(m.sy.notna().mean()), check_opening_timing=float(((m.sy - m.first_year).abs() <= 1).mean()),
    check_closing_record=float(c.sy.notna().mean()), check_closing_timing=float(((c.sy - c.last_year - 1).abs() <= 1)[c.sy.notna()].mean()),
    fdic_openings_2001_2026=len(b), fdic_openings_never_in_deposits=float(never.mean()), fdic_openings_opened_and_closed_between_surveys=float(shut_unseen.mean()),
    largest_opener_share=a["largest_bank_share_of_openings"], n_former_address=int((base.entry_type == "new_site_former_branch_address").sum()),
    missing_coordinates=float(base.olat.isna().mean()), undated_sites=int((s.entry_type == "undated_site").sum()),
    entry_types=log["entry_types"], exit_types=log["exit_types"], sensitivity=SN.round(4).to_dict("records"))
json.dump(S, open(f"{ROOT}/report/stats.json", "w"), indent=1, default=float)

L = ["QA REPORT", "Plain summary: the checks run on the data. Read this before trusting any number.", "", "1. Row counts and where rows went"]
L += [f"   {a}: {b}" for a, b in log.items()]
L += ["", "2. Agreement with FDIC's separate event records (not used to label openings or closings)",
      f"   New sites from 2001 with an FDIC 'Branch Opening' record: {S['check_opening_record']:.1%}; opening survey within 1 year: {S['check_opening_timing']:.1%}",
      f"   Closings and replacements from 2000 with an FDIC 'Branch Closing' record: {S['check_closing_record']:.1%}; within 1 year where present: {S['check_closing_timing']:.1%}",
      f"   FDIC full-service openings 2001-2026: {len(b)}; never seen in a June survey: {S['fdic_openings_never_in_deposits']:.1%} (opened and closed between two surveys: {S['fdic_openings_opened_and_closed_between_surveys']:.1%})",
      "", "3. Where FDIC full-service openings landed in this project"] + ["   " + x for x in b.entry_type.fillna("never in a June survey").value_counts(normalize=True).round(4).to_string().split("\n")]
L += ["", "4. Starting balance by entry type (median share of local peer level in first survey; new sites should be low, older or moved sites high)"]
q0 = p[(p.site_age == 0) & p.dep_valid].merge(s[["site_id", "entry_type"]], on="site_id").groupby("entry_type").peer_ratio.agg(["median", "size"]).round(3)
L += ["   " + x for x in q0.to_string().split("\n")]
L += ["", "5. Range checks", f"   negative deposits: {(p.deposits_k < 0).sum()}   duplicate site-years: {p.duplicated(['site_id', 'year']).sum()}   ages below 0: {(p.site_age < 0).sum()}",
      f"   peer level source: {p.peer_level.replace('', 'none').value_counts(normalize=True).round(4).to_dict()}", f"   headline sites with no map coordinates: {S['missing_coordinates']:.1%}",
      "", "6. Sensitivity"] + ["   " + x for x in SN.round(3).to_string(index=False).split("\n")]
L += ["", "7. Main tables", "   " + out.round(3).drop(columns=["note"], errors="ignore").to_string(index=False).replace("\n", "\n   ")]
open(f"{P}/qa_report.txt", "w").write("\n".join(L) + "\n"); print("\n".join(L[3:])); print(json.dumps({k: S[k] for k in S if k not in ("sensitivity", "entry_types", "exit_types")}, default=float))

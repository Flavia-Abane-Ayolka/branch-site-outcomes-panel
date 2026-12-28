#!/usr/bin/env python3
"""Plain summary: the deeper checks. It lists every branch event with how sure we are of it,
estimates survival in a way that uses recent openings too, measures how long sites take to
reach the local level, tests other definitions, and tests the benchmark on later openings.

Outputs: data/processed/branch_events.parquet, report/tables/*.csv, report/extended.json
"""
import glob, json, os
import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
P, T, RAW = f"{ROOT}/data/processed", f"{ROOT}/report/tables", f"{ROOT}/data/raw"
TERR = ["PR", "GU", "VI", "MP", "AS", "FM", "PW", "MH"]; LAST = 2026; X = {}
s = pd.read_parquet(f"{P}/sites.parquet"); p = pd.read_parquet(f"{P}/panel_branch_year.parquet").sort_values(["site_id", "year"]).reset_index(drop=True)
new = s[s.genuine_new & ~s.state.isin(TERR)].copy(); head = new.loc[(new.first_year.between(1995, 2021))]
save = lambda d, name: d.round(4).to_csv(f"{T}/{name}.csv", index=False)

# ---------- 1. event file ----------
def record(code):
    h = pd.read_csv(f"{RAW}/history_{code}.csv.gz", low_memory=False, usecols=["EFFDATE", "UNINUM"])
    y = h.EFFDATE.str[:4].astype(int) + (h.EFFDATE.str[5:7].astype(int) > 6)
    return set(zip(h.UNINUM, y)) | set(zip(h.UNINUM, y - 1)) | set(zip(h.UNINUM, y + 1))
R = {k: record(c) for k, c in dict(open=711, bought=712, merged=713, closed=721, sold=722, moved=520).items()}
hit = lambda u, y, *ks: np.array([any((a, b) in R[k] for k in ks) for a, b in zip(u.fillna(-1), y)])
q = p.merge(pd.concat([pd.read_csv(f, usecols=["YEAR", "CERT", "BRNUM", "RSSDHCR", "UNINUMBR"], low_memory=False) for f in sorted(glob.glob(f"{RAW}/sod_*.csv.gz"))]).drop_duplicates(["YEAR", "CERT", "BRNUM", "UNINUMBR"])
            .rename(columns=dict(YEAR="year", CERT="cert", BRNUM="brnum", UNINUMBR="uninumbr", RSSDHCR="hc")).astype({"uninumbr": "Int64"}), on=["year", "cert", "brnum", "uninumbr"], how="left")
q = q.drop_duplicates(["site_id", "year"]).sort_values(["site_id", "year"]).reset_index(drop=True); assert len(q) == len(p)
g = q.groupby("site_id"); q["pc"], q["ph"], q["pu"], q["py"] = g.cert.shift(), g.hc.shift(), g.uninumbr.shift(), g.year.shift()
L = s[s.site_id.isin(p.site_id)].copy(); E = []
def add(df, year, typ, ev): E.append(pd.DataFrame({"site_id": df.site_id.values, "year": np.asarray(year), "event_type": typ, "evidence": ev, "uninumbr": df.uninumbr.values}))
for et, typ in {"new_site": "opening", "new_site_former_branch_address": "opening", "relocation": "relocation_new_id", "undated_site": "first_report_undated", "undated_new_reporter": "first_report_undated",
                "older_site_first_reported_late": "first_report_of_older_site", "present_in_1994": "already_open_1994", "other_service_type": "opening_other_service_type"}.items():
    d = L[L.entry_type == et]
    if et in ("undated_site", "undated_new_reporter"): ev = "ambiguous"
    elif et in ("present_in_1994", "older_site_first_reported_late"): ev = "not_an_opening"
    else: ev = np.where(hit(d.uninumbr, d.first_year, "open"), "confirmed_by_fdic_event", np.where(d.established.notna(), "supported_by_fdic_date", "inferred"))
    add(d, d.first_year, typ, ev)
c = q[q.pc.notna() & (q.cert != q.pc)]; rec = hit(c.uninumbr, c.year, "bought", "merged", "sold"); same = (c.hc == c.ph) & (c.hc > 0)
add(c, c.year, np.where(same, "reorganization_same_holding_company", "acquired_by_other_bank"), np.where(rec, "confirmed_by_fdic_event", "inferred"))
m = q[q.event == "relocation_same_id"]; add(m, m.year, "relocation_same_id", np.where(hit(m.uninumbr, m.year, "moved"), "confirmed_by_fdic_event", "inferred"))
u = q[q.pu.notna() & q.uninumbr.notna() & (q.uninumbr != q.pu)]; add(u, u.year, "administrative_id_change", "inferred")
w = q[q.year - q.py > 1]; add(w, w.year, "returned_after_missing_years", "ambiguous")
lastu = q.groupby("site_id").uninumbr.last(); f = L[L.exit_type != "open_in_2026"].copy(); f["uninumbr"] = f.site_id.map(lastu)
add(f, f.last_year + 1, f.exit_type.map({"closed": "closure", "relocated": "replaced_by_nearby_site", "closed_or_id_lost": "closure_or_id_lost"}).values,
    np.where(f.exit_type == "closed_or_id_lost", "ambiguous", np.where(hit(f.uninumbr, f.last_year + 1, "closed"), "confirmed_by_fdic_event", "inferred")))
ev = pd.concat(E, ignore_index=True).sort_values(["site_id", "year", "event_type"]); ev["year"] = ev.year.astype("int16")
ev.to_parquet(f"{P}/branch_events.parquet", index=False, compression="zstd")
et = ev.groupby(["event_type", "evidence"]).size().unstack(fill_value=0); et["total"] = et.sum(axis=1); et.reset_index().to_csv(f"{T}/event_evidence.csv", index=False)
X["events"] = len(ev); X["event_table"] = et.to_dict("index")
print(et.to_string())

# ---------- 2. survival with recent openings censored ----------
own = q[q.pc.notna() & (q.cert != q.pc) & ~((q.hc == q.ph) & (q.hc > 0))].groupby("site_id").year.min()
km_base = new.loc[(new.first_year <= 2025)].copy()
km_base["t"] = km_base.last_year - km_base.first_year + 1; km_base["d"] = km_base.exit_type.str.startswith("closed").astype(int)
km_base.loc[km_base.d == 0, "t"] -= 1                                   # last survey seen; status after that unknown
km_base["era"] = pd.cut(km_base.first_year, [1994, 1999, 2004, 2009, 2014, 2025], labels=["1995-1999", "2000-2004", "2005-2009", "2010-2014", "2015-2025"]).astype(str)
km_base["all"] = "all"; km_base["size_x_market"] = km_base.size_class + " | " + km_base.market_type
def km(x, tmax=15):
    S, v, out = 1.0, 0.0, []
    for t in range(1, tmax + 1):
        n = ((x.t > t) | ((x.t == t) & (x.d == 1)) | ((x.t == t) & (x.d == 0))).sum(); d = ((x.t == t) & (x.d == 1)).sum()
        if n < 30: break
        S *= 1 - d / n; v += d / (n * (n - d)) if n > d else 0
        se = np.sqrt(v) / abs(np.log(S)) if 0 < S < 1 else 0
        out.append((t, n, d, S, S ** np.exp(1.96 * se), S ** np.exp(-1.96 * se)))
    return pd.DataFrame(out, columns=["year", "at_risk", "closed", "survival", "low", "high"])
K = pd.concat([km(x).assign(group_by=b, group=k, openings=len(x)) for b in ["all", "size_class", "market_type", "era", "size_x_market"] for k, x in km_base.groupby(b) if len(x) >= 100])
save(K[["group_by", "group", "openings", "year", "at_risk", "closed", "survival", "low", "high"]], "survival_curves")
kv = lambda k: {int(r.year): [r.survival, r.low, r.high] for r in K[(K.group == k)].itertuples() if r.year in (1, 3, 5, 10, 15)}
X["km"] = {k: kv(k) for k in ["all", "under_1b", "1b_10b", "10b_100b", "over_100b", "large_metro", "small_metro", "micropolitan", "rural", "1995-1999", "2000-2004", "2005-2009", "2010-2014", "2015-2025"]}; X["km_openings"] = len(km_base)
h5 = head[head.exit_type.str.startswith("closed") & (head.last_year < head.first_year + 5)]
X["closed5_after_acquisition"] = float((h5.site_id.map(own) <= h5.last_year).mean())
sold = head.site_id.map(own); left = (head.exit_type.str.startswith("closed") & (head.last_year < head.first_year + 5)) | (sold <= head.first_year + 5)
X["closed_or_changed_bank5"] = float(left.mean())

# ---------- 3. time to reach the local level, closing as a competing outcome ----------
v = p[p.dep_valid & p.site_id.isin(km_base.site_id)][["site_id", "site_age", "peer_ratio"]]
def reach(x, level, tmax=15):
    first = v[v.peer_ratio >= level].groupby("site_id").site_age.min(); r = x.site_id.map(first)
    t = np.where(r.notna(), r, np.where(x.d == 1, x.t, x.t + .5)); e = np.where(r.notna(), 1, np.where(x.d == 1, 2, 0))
    S, F, out = 1.0, 0.0, []
    for k in range(0, tmax + 1):
        n = (t >= k).sum()
        if n < 30: break
        d1, d2 = ((t == k) & (e == 1)).sum(), ((t == k) & (e == 2)).sum(); F += S * d1 / n; S *= 1 - (d1 + d2) / n; out.append((k, n, F))
    return pd.DataFrame(out, columns=["year", "at_risk", "share_reached"])
C = pd.concat([reach(x, l).assign(level=l, group_by=b, group=k) for l in (.5, .75, 1.0) for b in ["all", "size_class", "market_type"] for k, x in km_base.groupby(b)])
save(C[["level", "group_by", "group", "year", "at_risk", "share_reached"]], "time_to_peer_level")
X["reach"] = {str(l): {int(r.year): r.share_reached for r in C[(C.group == "all") & (C.level == l)].itertuples() if r.year in (0, 1, 3, 5, 10, 15)} for l in (.5, .75, 1.0)}
hl = C[(C.group == "all") & (C.level == .5) & (C.share_reached >= .5)]; X["median_years_to_half_level"] = int(hl.year.min()) if len(hl) else None

# ---------- 4. uncertainty that allows for banks opening many branches ----------
wide = p[p.dep_valid & p.site_id.isin(head.site_id) & p.site_age.isin([0, 1, 3, 5])].pivot(index="site_id", columns="site_age", values="peer_ratio")
b = head.set_index("site_id")[["open_cert", "exit_type", "last_year", "first_year"]].join(wide); b["c5"] = b.exit_type.str.startswith("closed") & (b.last_year < b.first_year + 5)
grp = [i for i in b.reset_index(drop=True).groupby("open_cert").indices.values()]; rng = np.random.default_rng(2026); arr = {k: b[k].to_numpy(float) for k in ["c5", 0, 1, 3, 5]}; B = []
for _ in range(500):
    ix = np.concatenate([grp[i] for i in rng.integers(0, len(grp), len(grp))]); B.append([arr["c5"][ix].mean()] + list(np.nanmedian(arr[k][ix]) for k in (0, 1, 3, 5)))
lo, hi = np.percentile(B, [2.5, 97.5], axis=0); X["banks_opening"] = len(grp)
X["cluster_ci"] = {k: [float(np.nanmean(arr["c5"]) if k == "closed5" else np.nanmedian(arr[a])), float(l), float(h)] for k, a, l, h in zip(["closed5", "ratio0", "ratio1", "ratio3", "ratio5"], ["c5", 0, 1, 3, 5], lo, hi)}

# ---------- 5. other definitions ----------
cpi = pd.read_csv(f"{ROOT}/data/reference/cpi_u_june.csv").set_index("year").cpi_u_june
z = p[p.site_id.isin(head.site_id) & p.dep_valid & p.site_age.isin([0, 1, 3, 5])].copy(); z["real_k"] = z.deposits_k * cpi[2026] / z.year.map(cpi)
D = z.groupby("site_age").agg(sites=("site_id", "size"), **{f"nominal_p{a}": ("deposits_k", lambda x, a=a: x.quantile(a / 100)) for a in (25, 50, 75)}, **{f"real2026_p{a}": ("real_k", lambda x, a=a: x.quantile(a / 100)) for a in (25, 50, 75)}).reset_index()
save(D, "deposits_nominal_and_real"); X["deposits"] = D.set_index("site_age").round(0).to_dict("index")
est = p[p.dep_valid & (p.service_type == 11) & (p.deposits_k > 0)].merge(s[["site_id", "established", "first_year"]], on="site_id")
age = est.year - est.established.dt.year.fillna(est.first_year); age = age.where(est.established.notna() | (est.year - est.first_year >= 10), 0)
sz = lambda a: np.digitize(a / 1e6, [1, 10, 100]); est["sz"], z["sz"] = sz(est.bank_assets_k), sz(z.bank_assets_k); est["cty"], z["cty"] = est.county_fips, z.county_fips
def alt(e, keys, stat="median"):
    k = ["year"] + keys; t = e.groupby(k).deposits_k.agg([stat, "size"]).reset_index(); t = t[t["size"] >= 5]
    r = z.merge(t, on=k, how="left"); r["r"] = r.deposits_k / r[stat]; return r
rows = []
for name, r in {"main rule: 10+ year branches, same county": z.assign(r=z.peer_ratio), "peers 5+ years old, same county": alt(est[age >= 5], ["cty"]), "peers 20+ years old, same county": alt(est[age >= 20], ["cty"]),
                "10+ years, same county and bank-size group": alt(est[age >= 10], ["cty", "sz"]), "10+ years, same state and market type": alt(est[age >= 10], ["state", "market_type"]),
                "main rule, excluding sites that ever held $1 billion": z[~z.site_id.isin(p[p.deposits_k >= 1e6].site_id)].assign(r=lambda x: x.peer_ratio)}.items():
    rows.append({"peer_rule": name, "coverage": r.r.notna().mean(), **{f"median_year{k}": r[r.site_age == k].r.median() for k in (0, 1, 3, 5)}, "share_at_level_year5": (r[(r.site_age == 5) & r.r.notna()].r >= 1).mean()})
PR = pd.DataFrame(rows); save(PR, "robustness_peers"); X["peers"] = PR.to_dict("records")
o3 = pd.read_excel(f"{RAW}/cbsa_2003.xls", header=2, dtype=str); o3.columns = [str(c).strip() for c in o3.columns]; o3 = o3[o3["FIPS"].notna()]
kind = o3.set_index(o3["FIPS"].astype(int))[[c for c in o3.columns if c.startswith("Status")][0]]
hh = head.copy(); k3 = hh.county.map(kind[~kind.index.duplicated()]); hh["m2003"] = np.select([k3 == "1", k3 == "2"], ["metro", "micropolitan"], "rural"); hh["m2023"] = hh.market_type.replace({"large_metro": "metro", "small_metro": "metro"})
hh["c5"] = hh.exit_type.str.startswith("closed") & (hh.last_year < hh.first_year + 5); hh["r5"] = hh.site_id.map(wide[5])
G = pd.concat([hh.groupby(c).agg(openings=("c5", "size"), closed5=("c5", "mean"), median_ratio5=("r5", "median")).rename_axis("market").reset_index().assign(boundaries=c[1:]) for c in ("m2003", "m2023")])
save(G, "robustness_geography"); X["geo_same_class"] = float((hh.m2003 == hh.m2023).mean()); X["geo"] = G.to_dict("records")
hh["real_size"] = pd.cut(hh.asset_k * cpi[2026] / hh.first_year.map(cpi) / 1e6, [-1, 1, 10, 100, 1e9], right=False, labels=["under_1b", "1b_10b", "10b_100b", "over_100b"]).astype(str)
RS = hh.groupby("real_size").agg(openings=("c5", "size"), closed5=("c5", "mean"), median_ratio5=("r5", "median")).loc[["under_1b", "1b_10b", "10b_100b", "over_100b"]].reset_index(); save(RS, "robustness_real_bank_size"); X["real_size"] = RS.to_dict("records")

# ---------- 6. does the benchmark help on later openings? ----------
hh["sm"] = hh.size_class + "|" + hh.market_type; tr = hh.loc[(hh.first_year <= 2010)]; te = hh.loc[(hh.first_year >= 2015)]       # everything in tr was known by June 2015
rows = []; qs = [.1, .25, .5, .75, .9]; r5 = te.r5.dropna()
for name, key in {"all openings together": None, "bank size": "size_class", "market type": "market_type", "size and market": "sm"}.items():
    if key:
        a = tr.groupby(key).agg(c=("c5", "mean"), n=("c5", "size")); a = a[a.n >= 100]; pr = te[key].map(a.c).fillna(tr.c5.mean())
        Qt = tr.groupby(key).r5.quantile(qs).unstack(); Qt = Qt[Qt.index.isin(a.index)]; Z = np.vstack([te.loc[r5.index, key].map(Qt[k]).fillna(tr.r5.quantile(k)) for k in qs]).T
    else: pr = pd.Series(tr.c5.mean(), te.index); Z = np.tile(tr.r5.quantile(qs).values, (len(r5), 1))
    e = r5.values[:, None] - Z; rows.append({"reference_class": name, "predicted_closed5": pr.mean(), "actual_closed5": te.c5.mean(), "brier_score": ((pr - te.c5) ** 2).mean(), "quantile_loss": np.maximum(np.array(qs) * e, (np.array(qs) - 1) * e).mean(),
        "inside_middle_half": ((r5.values >= Z[:, 1]) & (r5.values <= Z[:, 3])).mean(), "inside_p10_p90": ((r5.values >= Z[:, 0]) & (r5.values <= Z[:, 4])).mean()})
H = pd.DataFrame(rows); H.round(5).to_csv(f"{T}/holdout_test.csv", index=False); X["holdout"] = dict(train=len(tr), test=len(te), rows=H.to_dict("records"), train_median5=float(tr.r5.median()), test_median5=float(te.r5.median()))
json.dump(X, open(f"{ROOT}/report/extended.json", "w"), indent=1, default=float)
for d in (K[(K.group == "all")], C[C.group == "all"].pivot(index="year", columns="level", values="share_reached"), D, PR, G, RS, H): print(d.round(4).to_string(), "\n")
print(json.dumps({k: X[k] for k in ("events", "km_openings", "closed5_after_acquisition", "closed_or_changed_bank5", "median_years_to_half_level", "cluster_ci", "banks_opening", "geo_same_class")}, default=float, indent=0)); print({k: v.get(5) for k, v in X["km"].items()})

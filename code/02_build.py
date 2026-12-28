#!/usr/bin/env python3
"""Plain summary: turns 33 yearly FDIC files into one table that follows each branch site
through time, and labels every site's opening, moves and closing. Run after 01_fetch.py.

Outputs: data/processed/panel_branch_year.parquet, sites.parquet, build_log.json
"""
import glob, json, os
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sitelib import address_key, is_retail_name, miles, short_move_limit, survey_year

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RAW, OUT = f"{ROOT}/data/raw", f"{ROOT}/data/processed"
FIRST, LAST = 1994, 2026
EXCL_TYPES = {12, 13, 21, 28}      # retail stores, home/internet banking, administrative
STATES50 = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
log = {}


def components(n, a, b):
    g = coo_matrix((np.ones(len(a), dtype=np.int8), (a, b)), shape=(n, n))
    return connected_components(g, directed=False)[1]


def load():
    d = pd.concat([pd.read_csv(f, low_memory=False, dtype={"ZIPBR": str}) for f in sorted(glob.glob(f"{RAW}/sod_*.csv.gz"))], ignore_index=True)
    for c in ["SIMS_ESTABLISHED_DATE", "SIMS_ACQUIRED_DATE"]:
        d[c] = pd.to_datetime(d[c].str.split().str[0], errors="coerce", format="%m/%d/%Y")
    d["ZIPBR"] = d.ZIPBR.fillna("").str.zfill(5)
    pairs = d[["ADDRESBR", "ZIPBR"]].drop_duplicates()
    pairs["akey"] = [address_key(a, z) for a, z in zip(pairs.ADDRESBR, pairs.ZIPBR)]
    d = d.merge(pairs, on=["ADDRESBR", "ZIPBR"], how="left", validate="many_to_one")
    bad = (d.SIMS_LATITUDE.abs() < 1) | (d.SIMS_LONGITUDE.abs() < 1)
    d.loc[bad, ["SIMS_LATITUDE", "SIMS_LONGITUDE"]] = np.nan
    log["rows_loaded"] = len(d)
    return d.sort_values(["YEAR", "CERT", "BRNUM"]).reset_index(drop=True)


def link_sites(d):
    """One id per physical site. FDIC's UNINUMBR where present; otherwise matched by address, then office number."""
    has = d.UNINUMBR.notna()
    log["rows_without_uninumbr"] = int((~has).sum())
    d["site"] = np.where(has, d.UNINUMBR, np.nan)
    d["link"] = np.where(has, "fdic_id", "")
    taken = set(zip(d.UNINUMBR[has].astype(int), d.YEAR[has]))
    d["ok"] = d.CERT.astype(str) + "|" + d.BRNUM.astype(str) + "|" + d.ZIPBR
    for col, tag in [("akey", "address"), ("ok", "office_number")]:
        u = d[d.site.notna() & (d[col] != "")][[col, "site"]].drop_duplicates()
        u = u[~u.duplicated(col, keep=False)].set_index(col).site
        m = d.site.isna() & (d[col] != "")
        cand = d.loc[m, col].map(u).dropna()
        rows, vals = [], []
        for i, sid, yr in zip(cand.index, cand.astype(int), d.YEAR[cand.index]):
            if (sid, yr) not in taken:
                taken.add((sid, yr)); rows.append(i); vals.append(sid)
        d.loc[rows, "site"] = vals; d.loc[rows, "link"] = tag
        log[f"rows_linked_by_{tag}"] = int((d.link == tag).sum())
    r = d.index[d.site.isna()]
    x = d.loc[r]; pos = pd.Series(np.arange(len(r)), index=r); a, b = [], []
    for col in ["akey", "ok"]:
        y = x[x[col] != ""]
        first = y[col].map(pd.Series(y.index, index=y[col])[lambda q: ~q.index.duplicated()])
        a += list(pos[y.index]); b += list(pos[first])
    comp = components(len(r), a, b)
    # a component may hold two offices in one year; split those by office number
    t = pd.DataFrame({"comp": comp, "YEAR": x.YEAR.values, "ok": x.ok.values}, index=r)
    clash = t.duplicated(["comp", "YEAR"], keep=False).groupby(t.comp).transform("any")
    key = pd.Series([f"{c}|{o}" if x else str(c) for c, o, x in zip(t.comp, t.ok, clash)], index=t.index, dtype=object)
    d.loc[r, "site"] = -(pd.factorize(key)[0] + 1.0)
    d.loc[r, "link"] = "project_id"
    log["rows_with_project_id"] = len(r); log["project_id_sites"] = int(pd.Series(key).nunique())
    dup = d.duplicated(["site", "YEAR"])
    log["duplicate_site_years_dropped"] = int(dup.sum())
    d = d[~dup].copy(); d["site"] = d.site.astype(int)
    return d.drop(columns="ok").sort_values(["site", "YEAR"]).reset_index(drop=True)


def ends(d):
    g = d.groupby("site", sort=True)
    f, l = d.loc[g.YEAR.idxmin()].set_index("site"), d.loc[g.YEAR.idxmax()].set_index("site")
    return f, l


def merge_renumbered(d):
    """Join two ids at one address when the second starts as the first ends and it is the same office."""
    f, l = ends(d); est = d.groupby("site").SIMS_ESTABLISHED_DATE.min()
    A = l[(l.akey != "") & (l.YEAR < LAST)].reset_index()[["site", "akey", "YEAR", "CERT"]]
    B = f[(f.akey != "") & (f.YEAR > FIRST)].reset_index()[["site", "akey", "YEAR", "CERT"]]
    p = A.merge(B, on="akey", suffixes=("_a", "_b")); p = p[(p.YEAR_b > p.YEAR_a) & (p.YEAR_b <= p.YEAR_a + 2)]
    sy = survey_year(p.site_b.map(est))
    same = (p.CERT_a == p.CERT_b) | sy.isna() | (sy < p.YEAR_b - 1)
    p = p[same.fillna(True)].sort_values(["YEAR_b", "site_a"]).drop_duplicates("site_a").drop_duplicates("site_b")
    parent = dict(zip(p.site_b, p.site_a))
    def root(s):
        while s in parent: s = parent[s]
        return s
    m = {s: root(s) for s in parent}
    d["site"] = d.site.map(m).fillna(d.site).astype(int)
    log["renumbered_ids_joined"] = len(m)
    assert not d.duplicated(["site", "YEAR"]).any()
    return d.sort_values(["site", "YEAR"]).reset_index(drop=True)


CT = {9001: 9190, 9003: 9110, 9005: 9160, 9007: 9130, 9009: 9170, 9011: 9180, 9013: 9110, 9015: 9150}
FIPSFIX = {12025: 12086, 46113: 46102, 51515: 51019, 51560: 51005, 51780: 51083, 2270: 2158}


def census():
    pop = {}
    for y in range(1994, 2000):
        t = pd.read_csv(f"{RAW}/pop_icen{y}.txt", header=None, names=["x"], sep="\t", dtype=str).x.str.split(n=2, expand=True)
        f, tail = t[1].astype(int), t[2].str.rsplit(n=1).str[-1].astype(int)
        pop[y] = tail.groupby(f.values).sum()
    for name, ys in [("pop_2000_2010", range(2000, 2011)), ("pop_2010_2020", range(2011, 2021)), ("pop_2020_2025", range(2020, 2026))]:
        t = pd.read_csv(f"{RAW}/{name}.csv", encoding="latin1"); t = t[t.COUNTY > 0]; t.index = t.STATE * 1000 + t.COUNTY
        for y in ys:
            s = t[f"POPESTIMATE{y}"]
            pop[y] = s if y not in pop else s.combine_first(pop[y])   # newest vintage wins; old CT counties kept for 2020
    p = pd.DataFrame(pop); p.index.name = "f"
    for a, b in FIPSFIX.items():                                      # carry populations to the current county code
        if a in p.index:
            p.loc[b] = p.loc[b].combine_first(p.loc[a]) if b in p.index else p.loc[a]
    ct = list(CT); p.loc[ct] = p.loc[ct].ffill(axis=1)
    p[2026] = p[2025]
    c = pd.read_excel(f"{RAW}/cbsa_2023.xlsx", header=2, dtype=str).dropna(subset=["FIPS County Code"])
    c["f"] = (c["FIPS State Code"] + c["FIPS County Code"]).astype(int)
    c = c.set_index("f")[["CBSA Code", "CBSA Title", "Metropolitan/Micropolitan Statistical Area"]]
    c.columns = ["cbsa", "cbsa_title", "kind"]; c["metro"] = c.kind.str.startswith("Metro")
    q = pd.read_excel(f"{RAW}/principal_cities_2023.xlsx", header=2, dtype=str).dropna(subset=["Principal City Name"])
    princ = set(zip(q["CBSA Code"], q["Principal City Name"].str.upper().str.replace(r"\s*\(.*\)", "", regex=True)))
    return p, c, princ


def geography(d):
    p, c, princ = census()
    d["cnty_now"] = d.STCNTYBR.astype(int).replace(FIPSFIX).replace(CT)
    d["cbsa"] = d.cnty_now.map(c.cbsa); d["metro"] = d.cnty_now.map(c.metro).fillna(False).astype(bool)
    long = p.stack().rename("county_pop"); long.index.names = ["f", "YEAR"]
    raw = d.STCNTYBR.astype(int).replace(FIPSFIX)
    d["county_pop"] = long.reindex(pd.MultiIndex.from_arrays([raw, d.YEAR])).values
    base = p.drop(index=[i for i in CT if i in p.index])
    ctpop = p.loc[[i for i in CT if i in p.index]].groupby(CT).sum(min_count=1)
    for i in ctpop.index:
        base.loc[i] = base.loc[i].combine_first(ctpop.loc[i]) if i in base.index else ctpop.loc[i]
    cp = base.groupby(base.index.map(c.cbsa)).sum(min_count=1).stack().rename("cbsa_pop")
    d["cbsa_pop"] = cp.reindex(pd.MultiIndex.from_arrays([d.cbsa, d.YEAR])).values
    d["market_type"] = np.select([d.metro & (d.cbsa_pop >= 1e6), d.metro, d.cbsa.notna()],
                                 ["large_metro", "small_metro", "micropolitan"], "rural")
    city = d.CITYBR.fillna("").str.upper().str.strip()
    d["principal_city"] = np.array([k in princ for k in zip(d.cbsa.fillna(""), city)]) & d.metro.values
    us = d.STALPBR.isin(STATES50)
    log["county_pop_match_rate_50_states_dc"] = round(float(d.county_pop[us].notna().mean()), 5)
    log["unmatched_counties"] = sorted(raw[us & d.county_pop.isna()].unique().tolist())
    return d


def label(d):
    hist520 = pd.read_csv(f"{RAW}/history_520.csv.gz", usecols=["EFFDATE", "UNINUM", "ORG_ROLE_CDE"])
    hist520 = hist520[hist520.ORG_ROLE_CDE == "BR"]; dt = pd.to_datetime(hist520.EFFDATE)
    move_evt = set(zip(hist520.UNINUM, survey_year(dt).astype(int)))

    g = d.groupby("site", sort=True)
    d["lat"] = g.SIMS_LATITUDE.ffill(); d["lon"] = g.SIMS_LONGITUDE.ffill()
    d["lat"] = d.groupby("site").lat.bfill(); d["lon"] = d.groupby("site").lon.bfill()
    # moves that keep the same id
    pk, py = g.akey.shift(), g.YEAR.shift()
    dist = miles(d.lat, d.lon, g.SIMS_LATITUDE.shift(), g.SIMS_LONGITUDE.shift())
    num, pnum = d.akey.str.split("|").str[0], pk.str.split("|").str[0]
    changed = (d.akey != "") & pk.notna() & (pk != "") & (num != pnum)
    evt = np.array([(u, y) in move_evt or (u, y + 1) in move_evt or (u, y - 1) in move_evt for u, y in zip(d.UNINUMBR.fillna(-1), d.YEAR)])
    d["relocated_same_id"] = changed & (((dist > 0.1) & (dist <= 25)) | (evt & ~(dist <= 0.02)))
    d["move_miles"] = np.where(d.relocated_same_id & (dist <= 25), dist, np.nan)      # longer "moves" are map errors

    nm = d[["NAMEBR", "ADDRESBR"]].drop_duplicates()
    nm["rn"] = [is_retail_name(a) or is_retail_name(b) for a, b in zip(nm.NAMEBR, nm.ADDRESBR)]
    d = d.merge(nm, on=["NAMEBR", "ADDRESBR"], how="left")
    d["excl_row"] = d.BRSERTYP.isin(EXCL_TYPES)
    d["is_main"] = (d.BKMO == 1) | (d.BRNUM == 0) | d.BRCENM.fillna("").str.contains("M")
    d["no_own_deposits"] = d.BRCENM.fillna("").str.contains("C|N")

    f, l = ends(d); g = d.groupby("site", sort=True)
    s = pd.DataFrame({"first_year": f.YEAR, "last_year": l.YEAR, "years_reported": g.size(),
        "open_cert": f.CERT, "open_hc": f.RSSDHCR, "open_brnum": f.BRNUM, "close_cert": l.CERT, "close_hc": l.RSSDHCR,
        "uninumbr": g.UNINUMBR.first(), "open_type": f.BRSERTYP, "open_main": f.is_main, "ever_main": g.is_main.any(),
        "ever_excluded_type": g.excl_row.any(), "retail_name": g.rn.any(),
        "established": g.SIMS_ESTABLISHED_DATE.min(), "open_address": f.ADDRESBR, "open_city": f.CITYBR, "state": f.STALPBR,
        "zip": f.ZIPBR, "county": f.STCNTYBR, "cbsa": f.cbsa, "metro": f.metro, "principal_city": f.principal_city,
        "market_type": f.market_type, "county_pop": f.county_pop, "asset_k": f.ASSET, "open_akey": f.akey, "close_akey": l.akey,
        "olat": f.lat, "olon": f.lon, "clat": l.lat, "clon": l.lon, "id_source": f.link, "n_moves": g.relocated_same_id.sum()})
    s["metro_c"], s["pc_c"] = l.metro, l.principal_city
    s["est_survey"] = survey_year(s.established)
    s = s.reset_index()

    # moves that change the id: same bank (or same holding company) closes one site and opens another within the 12 CFR 5.3 distance
    o = s[s.first_year > FIRST]; c = s[s.last_year < LAST]; pairs, near = [], []
    for shift in (1, 0):                                   # old site last seen the year before, or the same year
        cc = c.assign(first_year=c.last_year + shift)
        for ko, kc in (("open_cert", "close_cert"), ("open_hc", "close_hc")):
            m = o[["site", "first_year", ko, "olat", "olon", "metro", "principal_city"]].merge(
                cc[["site", "first_year", kc, "clat", "clon"]], left_on=["first_year", ko], right_on=["first_year", kc], suffixes=("_n", "_o"))
            m = m[(m[ko] > 0) & (m.site_n != m.site_o)]
            m["mi"] = miles(m.olat, m.olon, m.clat, m.clon)
            near.append(m[["site_n", "mi"]])
            pairs.append(m[m.mi <= short_move_limit(m.metro, m.principal_city)][["site_n", "site_o", "mi"]])
    p = pd.concat(pairs).sort_values("mi").drop_duplicates(["site_n", "site_o"]).drop_duplicates("site_n").drop_duplicates("site_o")
    life = s.set_index("site")
    p = p[life.first_year.loc[p.site_o].values < life.first_year.loc[p.site_n].values]
    s["replaces_site"] = s.site.map(p.set_index("site_n").site_o); s["replaced_by_site"] = s.site.map(p.set_index("site_o").site_n)
    s["nearest_same_bank_closing_miles"] = s.site.map(pd.concat(near).groupby("site_n").mi.min()).round(3)
    s["pair_miles"] = s.site.map(p.set_index("site_n").mi)

    # another bank's branch stood at the same address within the previous two surveys
    A = s[s.close_akey != ""][["close_akey", "last_year", "site"]]
    m = s[(s.open_akey != "")][["site", "open_akey", "first_year"]].merge(A, left_on="open_akey", right_on="close_akey", suffixes=("", "_a"))
    m = m[(m.site != m.site_a) & (m.last_year >= m.first_year - 2) & (m.last_year <= m.first_year)]
    s["inherited_address"] = s.site.isin(m.site)
    active = set(zip(d.CERT, d.YEAR))
    s["bank_seen_before"] = [(k, y - 1) in active for k, y in zip(s.open_cert, s.first_year)]

    lag = s.first_year - s.est_survey
    s["entry_type"] = np.select([
        s.first_year == FIRST, s.open_main, s.ever_excluded_type | s.retail_name, s.open_type != 11,
        s.replaces_site.notna(), (lag > 1).fillna(False), lag.isna() & ~s.bank_seen_before, lag.isna(), s.inherited_address],
        ["present_in_1994", "main_office", "excluded_type_or_retail", "other_service_type", "relocation",
         "older_site_first_reported_late", "undated_new_reporter", "undated_site", "new_site_former_branch_address"], "new_site")
    s["exit_type"] = np.select([s.last_year == LAST, s.replaced_by_site.notna(), s.id_source == "project_id"],
                               ["open_in_2026", "relocated", "closed_or_id_lost"], "closed")
    s["genuine_new"] = s.entry_type.isin(["new_site", "new_site_former_branch_address"])
    return d, s


def peers(d, s):
    """Typical deposits of established ordinary branches in the same place and year."""
    d = d.merge(s[["site", "established", "ever_excluded_type", "retail_name", "first_year"]], on="site")
    start = d.established.dt.year.fillna(d.first_year)
    ok = (d.BRSERTYP == 11) & ~d.is_main & ~d.no_own_deposits & (d.DEPSUMBR > 0) & ~d.ever_excluded_type & ~d.retail_name
    e = d[ok & (d.YEAR - start >= 10) & ~(d.established.isna() & (d.YEAR - d.first_year < 10))]
    d["peer_median"], d["peer_n"], d["peer_level"] = np.nan, np.nan, ""
    for lvl, keys in [("county", ["cnty_now"]), ("cbsa", ["cbsa"]), ("state_market", ["STALPBR", "market_type"])]:
        k = ["YEAR"] + keys
        t = e.groupby(k).DEPSUMBR.agg(["median", "size"]).reset_index(); t = t[t["size"] >= 5]
        j = d[k].merge(t, on=k, how="left"); fill = (d.peer_level == "").values & j["median"].notna().values
        d.loc[fill, "peer_median"] = j["median"].values[fill]; d.loc[fill, "peer_n"] = j["size"].values[fill]; d.loc[fill, "peer_level"] = lvl
    d["dep_valid"] = ~d.is_main & ~d.no_own_deposits
    d["peer_ratio"] = np.where(d.dep_valid, d.DEPSUMBR / d.peer_median, np.nan)
    return d


def main():
    os.makedirs(OUT, exist_ok=True)
    import time
    t0 = time.time(); say = lambda m: print(f"[{time.time() - t0:5.0f}s] {m}", flush=True)
    d = load(); say("loaded"); d = link_sites(d); say("sites linked"); d = merge_renumbered(d); say("renumbered ids joined")
    d = geography(d); say("places joined"); d, s = label(d); say("events labelled"); d = peers(d, s); say("peer levels computed")
    log["sites_total"] = len(s)
    log["entry_types"] = s.entry_type.value_counts().to_dict(); log["exit_types"] = s.exit_type.value_counts().to_dict()
    gap = s.last_year - s.first_year + 1 - s.years_reported
    log["sites_with_missing_years"] = int((gap > 0).sum()); log["sites_with_gap_over_2"] = int((gap > 2).sum())
    d["event"] = ""
    fy = d.YEAR == d.first_year
    d.loc[fy, "event"] = d.site[fy].map(s.set_index("site").entry_type)
    d.loc[d.relocated_same_id, "event"] = "relocation_same_id"
    ly = d.YEAR == d.site.map(s.set_index("site").last_year)
    d["exit_event"] = np.where(ly, d.site.map(s.set_index("site").exit_type), "")
    s["size_class"] = pd.cut(s.asset_k / 1e6, [-1, 1, 10, 100, 1e9], right=False, labels=["under_1b", "1b_10b", "10b_100b", "over_100b"]).astype(str)
    keep = ~d.BRSERTYP.isin(EXCL_TYPES) & ~d.is_main & ~d.ever_excluded_type & ~d.retail_name
    log["panel_rows_removed_main_office"] = int(d.is_main.sum())
    log["panel_rows_removed_excluded_or_retail"] = int((~keep & ~d.is_main).sum())
    p = d[keep].rename(columns={"YEAR": "year", "CERT": "cert", "BRNUM": "brnum", "UNINUMBR": "uninumbr", "BRSERTYP": "service_type",
        "DEPSUMBR": "deposits_k", "BRCENM": "deposit_basis", "ASSET": "bank_assets_k", "STALPBR": "state", "STCNTYBR": "county_fips",
        "site": "site_id", "link": "id_source", "peer_median": "peer_median_k"})
    p["site_age"] = p.year - p.first_year
    cols = ["site_id", "year", "site_age", "event", "exit_event", "move_miles", "cert", "brnum", "uninumbr", "id_source", "service_type",
            "deposits_k", "deposit_basis", "dep_valid", "peer_median_k", "peer_n", "peer_level", "peer_ratio", "bank_assets_k",
            "state", "county_fips", "cbsa", "market_type", "county_pop", "cbsa_pop", "lat", "lon"]
    p = p[cols].sort_values(["site_id", "year"])
    for c, t in [("cert", "int32"), ("brnum", "int32"), ("year", "int16"), ("site_age", "int16"), ("service_type", "int16"), ("deposits_k", "int64"),
                 ("bank_assets_k", "int64"), ("county_fips", "int32"), ("uninumbr", "Int64"), ("peer_n", "Int64"), ("county_pop", "Int64"), ("cbsa_pop", "Int64")]:
        p[c] = p[c].astype(t)
    p["peer_ratio"] = p.peer_ratio.round(4); p["move_miles"] = p.move_miles.round(3); p[["lat", "lon"]] = p[["lat", "lon"]].round(5)
    log["panel_rows"] = len(p); log["panel_sites"] = int(p.site_id.nunique())
    p.to_parquet(f"{OUT}/panel_branch_year.parquet", index=False, compression="zstd")
    s = s.rename(columns={"site": "site_id"}).drop(columns=["open_akey", "close_akey", "metro_c", "pc_c"])
    s.to_parquet(f"{OUT}/sites.parquet", index=False, compression="zstd")
    json.dump(log, open(f"{OUT}/build_log.json", "w"), indent=1, default=int)
    print(json.dumps(log, indent=1, default=int))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Plain summary: downloads the public FDIC and Census files this project uses and logs
where each came from. Run this first. Files already downloaded are skipped; --force
downloads them again.

Technical: the FDIC API returns at most 10,000 rows per request, so each survey year is
requested state by state and the pieces are checked against the year's published total.
"""
import argparse, csv, gzip, io, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__))
from provenance import record

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
API = "https://api.fdic.gov/banks"
YEARS = range(1994, 2027)
SOD_FIELDS = ("YEAR,CERT,BRNUM,UNINUMBR,NAMEFULL,NAMEBR,ADDRESBR,CITYBR,STALPBR,ZIPBR,STCNTYBR,CNTYNAMB,"
              "BRSERTYP,BRCENM,CONSOLD,BKMO,DEPSUMBR,DEPDOM,ASSET,RSSDHCR,DENOVO,MSABR,"
              "SIMS_ESTABLISHED_DATE,SIMS_ACQUIRED_DATE,SIMS_LATITUDE,SIMS_LONGITUDE")
HIST_FIELDS = ("CHANGECODE,CHANGECODE_DESC,EFFDATE,PROCDATE,ESTDATE,ENDDATE,CERT,UNINUM,FI_UNINUM,OFF_NUM,OFF_NAME,"
               "OFF_PADDR,OFF_PCITY,OFF_PSTALP,OFF_PZIP5,OFF_SERVTYPE,FRM_OFF_PADDR,FRM_OFF_PCITY,FRM_OFF_PZIP5,"
               "FRM_OFF_PSTALP,RELOCATE_FLAG,ORG_ROLE_CDE,OFF_LATITUDE,OFF_LONGITUDE,FRM_OFF_LATITUDE,"
               "FRM_OFF_LONGITUDE,ACQ_CERT,OUT_CERT")
HIST_CODES = [520, 711, 712, 713, 721, 722]
PE = "https://www2.census.gov/programs-surveys/popest"
CENSUS = {
    "pop_2000_2010.csv": f"{PE}/datasets/2000-2010/intercensal/county/co-est00int-tot.csv",
    "pop_2010_2020.csv": f"{PE}/datasets/2010-2020/counties/totals/co-est2020-alldata.csv",
    "pop_2020_2025.csv": f"{PE}/datasets/2020-2025/counties/totals/co-est2025-alldata.csv",
    "cbsa_2023.xlsx": "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx",
    "cbsa_2003.xls": "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2003/historical-delineation-files/0312cbsas-csas.xls",
    "principal_cities_2023.xlsx": "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list2_2023.xlsx",
}
for _y in range(1994, 2000):
    CENSUS[f"pop_icen{_y}.txt"] = f"{PE}/tables/1990-2000/intercensal/st-co/stch-icen{_y}.txt"


def get(url, tries=12):
    """Fetch a page politely: when the server says "too many requests", wait as long as it asks, then retry."""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "branch-site-outcomes-panel/1.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                data = r.read()
            time.sleep(0.3)
            return data
        except Exception as e:
            if i == tries - 1:
                raise RuntimeError(f"{url}: {e}")
            asked = (e.headers.get("Retry-After") or "") if isinstance(e, urllib.error.HTTPError) else ""
            time.sleep(int(asked) + 1 if asked.isdigit() else min(90, 3 * 2 ** i))


def query(ep, filt, fields="", limit=10000):
    q = {"filters": filt, "limit": limit}
    if fields:
        q["fields"] = fields
    d = json.loads(get(f"{API}/{ep}?" + urllib.parse.urlencode(q)))
    return d["meta"]["total"], [x["data"] for x in d["data"]]


def groups(ep, filt, by):
    q = {"filters": filt, "agg_by": by, "agg_limit": 10000, "limit": 0}
    d = json.loads(get(f"{API}/{ep}?" + urllib.parse.urlencode(q)))
    return [(x["data"][by], x["data"]["count"]) for x in d["data"]]


def write(path, rows, fields):
    with gzip.GzipFile(path, "wb", mtime=0) as gz:
        t = io.TextIOWrapper(gz, encoding="utf-8", newline="")
        w = csv.DictWriter(t, fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows); t.flush()


def sod_year(y):
    total, _ = query("sod", f"YEAR:{y}", "YEAR", 1)
    rows = []
    for st, n in groups("sod", f"YEAR:{y}", "STALPBR"):
        assert n <= 10000, (y, st, n)
        rows += query("sod", f'YEAR:{y} AND STALPBR:"{st}"', SOD_FIELDS)[1]
    if len(rows) != total:
        rows += query("sod", f"YEAR:{y} AND !(STALPBR:*)", SOD_FIELDS)[1]
    assert len(rows) == total, (y, len(rows), total)
    rows.sort(key=lambda r: (int(r["CERT"]), int(r["BRNUM"] or 0), int(r["UNINUMBR"] or 0)))
    return total, rows


def hist_code(c):
    total, _ = query("history", f"CHANGECODE:{c}", "CERT", 1)
    rows = []
    for yr, n in groups("history", f"CHANGECODE:{c}", "EFFYEAR"):
        if n <= 10000:
            rows += query("history", f"CHANGECODE:{c} AND EFFYEAR:{yr}", HIST_FIELDS)[1]
        else:
            for m in range(1, 13):
                t, r = query("history", f'CHANGECODE:{c} AND EFFDATE:["{yr}-{m:02d}-01" TO "{yr}-{m:02d}-{[31,29 if int(yr)%4==0 else 28,31,30,31,30,31,31,30,31,30,31][m-1]}"]', HIST_FIELDS)
                assert t <= 10000, (c, yr, m, t)
                rows += r
    rows.sort(key=lambda r: (r.get("EFFDATE") or "", int(r.get("CERT") or 0), int(r.get("UNINUM") or 0), str(sorted(r.items(), key=str))))
    return total, rows


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    os.makedirs(RAW, exist_ok=True)
    def one(y):
        p = f"{RAW}/sod_{y}.csv.gz"
        if a.force or not os.path.exists(p):
            total, rows = sod_year(y); write(p, rows, SOD_FIELDS.split(","))
            return p, f"{API}/sod?filters=YEAR:{y}", f"{total} rows, matches FDIC total"
    with ThreadPoolExecutor(2) as ex:
        for r in ex.map(one, YEARS):
            if r: record(*r); print(r[0][-15:], r[2], flush=True)
    for c in HIST_CODES:
        p = f"{RAW}/history_{c}.csv.gz"
        if a.force or not os.path.exists(p):
            total, rows = hist_code(c); write(p, rows, HIST_FIELDS.split(","))
            note = f"{len(rows)} of {total} rows"; record(p, f"{API}/history?filters=CHANGECODE:{c}", note); print(c, note, flush=True)
    for name, url in CENSUS.items():
        p = f"{RAW}/{name}"
        if a.force or not os.path.exists(p):
            open(p, "wb").write(get(url)); record(p, url); print(name, os.path.getsize(p), flush=True)


if __name__ == "__main__":
    main()

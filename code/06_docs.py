#!/usr/bin/env python3
"""Plain summary: fills the documents with numbers from report/stats.json, so text and data
always agree. Edit the wording in docs/templates/, then run this."""
import glob, json, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
S = json.load(open(f"{ROOT}/report/stats.json")); FINAL = "--draft" not in sys.argv
pc = lambda x, d=1: f"{100 * x:.{d}f}%"
n = lambda x: f"{x:,}"
log = json.load(open(f"{ROOT}/data/processed/build_log.json")); sn = {r["version"]: r["closed_by_year5"] for r in S["sensitivity"]}
get = lambda t: pc(next(v for k, v in sn.items() if t in k))
D = "DR" + "AFT"
V = dict(stamp="Final" if FINAL else D + ", not yet verified,", stamp_line="" if FINAL else f"**{D}: do not use these numbers in public until the checklist is complete.**",
    first_year=S["first_year"], last_year=S["last_year"], cohort_first=S["cohort_first"], cohort_last=S["cohort_last"], openings_headline=n(S["openings_headline"]), openings_all=n(S["openings_all"]),
    panel_rows=n(S["panel_rows"]), panel_sites=n(S["panel_sites"]), closed5=pc(S["closed5"]), closed5_low=pc(S["closed5_low"]), closed5_high=pc(S["closed5_high"]), closed10=pc(S["closed10"]),
    replaced5=pc(S["replaced5"]), sens_lo=pc(min(sn.values())), sens_hi=pc(max(sn.values())), norows=n(log["rows_without_uninumbr"]), undated=n(S["undated_sites"]),
    chk_open=pc(S["check_opening_record"]), chk_close=pc(S["check_closing_record"]), above0=pc(S["above_peer_year0"]), unseen=pc(S["fdic_openings_opened_and_closed_between_surveys"]),
    never_other=pc(S["fdic_openings_never_in_deposits"] - S["fdic_openings_opened_and_closed_between_surveys"]), changed=pc(S["changed_bank5"], 0), topshare=pc(S["largest_opener_share"]),
    n_former=n(S["n_former_address"]), s_former=get("former branch"), s_repl=get("replacements counted"), s_1997=get("1997"),
    **{f"reach{k}": pc(v, 0) for k, v in S["reach"].items()}, **{f"r{k}_{q}": pc(S["peer_ratio"][k][q], 0) for k in "135" for q in ("25", "50", "75")})
X = json.load(open(f"{ROOT}/report/extended.json")); money = lambda k: f"${k / 1000:.1f} million"
row = lambda *c: "| " + " | ".join(str(x) for x in c) + " |"
kinds = ["confirmed_by_fdic_event", "supported_by_fdic_date", "inferred", "ambiguous", "not_an_opening"]
ho = X["holdout"]["rows"]; ci = X["cluster_ci"]["closed5"]
V.update(n_events=n(X["events"]), h50_5=pc(X["reach"]["0.5"]["5"], 0), h50_10=pc(X["reach"]["0.5"]["10"], 0), h100_5=pc(X["reach"]["1.0"]["5"], 0), h100_10=pc(X["reach"]["1.0"]["10"], 0),
    km_n=n(X["km_openings"]), **{f"km{k}": pc(X["km"]["all"][str(k)][0]) for k in (1, 5, 10, 15)}, after_acq=pc(X["closed5_after_acquisition"], 0), closed_or_sold=pc(X["closed_or_changed_bank5"], 0),
    n_banks=n(X["banks_opening"]), c_lo=pc(ci[1]), c_hi=pc(ci[2]), **{f"real{k}": money(X["deposits"][str(k)]["real2026_p50"]) for k in (1, 3, 5)}, geo_same=pc(X["geo_same_class"], 0),
    n_test=n(X["holdout"]["test"]), ho_pred=pc(ho[0]["predicted_closed5"]), ho_act=pc(ho[0]["actual_closed5"]),
    event_table="\n".join([row("Event", *[k.replace("_", " ") for k in kinds], "total"), "|---" * 7 + "|"] + [row(k.replace("_", " "), *(n(int(v.get(c, 0))) for c in kinds), n(int(v["total"]))) for k, v in X["event_table"].items()]),
    peer_table="\n".join([row("Peer rule", "Sites with a peer value", "Median at year 5"), "|---|---|---|"] + [row(r["peer_rule"], pc(r["coverage"], 0), pc(r["median_year5"], 0)) for r in X["peers"]]),
    holdout_table="\n".join([row("Reference class", "Closing error (Brier, lower is better)", "Growth error (quantile loss, lower is better)", "Later sites inside the middle-half range (50% expected)"), "|---|---|---|---|"] + [row(r["reference_class"], f"{r['brier_score']:.4f}", f"{r['quantile_loss']:.4f}", pc(r["inside_middle_half"], 0)) for r in ho]))
for f in glob.glob(f"{ROOT}/docs/templates/*.md"):
    t = re.sub(r"\{\{(\w+)\}\}", lambda m: str(V[m.group(1)]), open(f, encoding="utf-8").read())
    name = os.path.basename(f); open(f"{ROOT}/{'' if name == 'README.md' else 'docs/'}{name}", "w", encoding="utf-8").write(t)
print("documents written")

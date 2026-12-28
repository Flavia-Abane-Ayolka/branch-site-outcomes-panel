"""Plain summary: small automatic checks that the project's rules behave as described. Run: python -m pytest tests"""
import importlib, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "code"))
from sitelib import address_key, is_retail_name, miles, short_move_limit, survey_year
build = importlib.import_module("02_build")


def test_same_address_written_two_ways():
    assert address_key("220 E Bonita Ave", "91773") == address_key("220 East Bonita Avenue, Ste 4", "91773") != ""
    assert address_key("One Main Street", "04101") == address_key("1 Main St.", "04101")
    assert address_key("220 E Bonita Ave", "91773") != address_key("222 E Bonita Ave", "91773")

def test_no_house_number_gives_no_key():
    assert address_key("Main Street", "04101") == "" and address_key(None, "04101") == ""

def test_store_names():
    assert is_retail_name("Kroger West Broad Branch") and is_retail_name("Newington In-Store Branch") and is_retail_name("Wal-Mart Branch")
    for n in ["Ellicott City @ Giant", "Landmark @giant Branch", "Devon Acme Branch", "Harrisburg/Weis Branch", "Inside Shop &save", "Stop&shop New Roc City", "Winn-Dixie Highway 96 Branch", "Hannaford Drive Branch", "Martin's Dual Highway"]:
        assert is_retail_name(n), n
    for n in ["Acme Branch", "Martins Ferry", "Lowes Boulevard", "Giant Lane", "Big Bear Lake Branch", "Smiths Grove", "Bloomfield Branch", "Marketplace Branch", "Lowesville Branch", "Kroger Drive Branch"]:
        assert not is_retail_name(n), n
    assert not is_retail_name("Main Street") and not is_retail_name("Shawsville Branch") and not is_retail_name("Main Street Branch")

def test_survey_year_turns_over_on_1_july():
    assert list(survey_year(pd.Series(pd.to_datetime(["2004-06-30", "2004-07-01"])))) == [2004, 2005]

def test_distance_and_limits():
    assert abs(miles(43.0, -70.0, 44.0, -70.0) - 69.1) < .2
    assert np.allclose(short_move_limit(np.array([True, True, False]), np.array([True, False, False])), [1000 / 5280, 1, 2])

def rows(*r):
    d = pd.DataFrame(r, columns=["YEAR", "CERT", "BRNUM", "UNINUMBR", "ADDRESBR", "ZIPBR", "est"])
    d["akey"] = [address_key(a, z) for a, z in zip(d.ADDRESBR, d.ZIPBR)]
    d["SIMS_ESTABLISHED_DATE"] = pd.to_datetime(d.est); return d

def test_missing_id_is_recovered_through_a_merger():
    d = build.link_sites(rows((2009, 1, 5, np.nan, "10 Elm St", "04092", None), (2010, 1, 5, np.nan, "10 Elm Street", "04092", None), (2011, 2, 77, 900., "10 Elm St", "04092", "2009-01-05")))
    assert d.site.nunique() == 1

def test_different_buildings_stay_apart():
    d = build.link_sites(rows((2009, 1, 5, np.nan, "10 Elm St", "04092", None), (2010, 1, 6, np.nan, "99 Oak St", "04092", None)))
    assert d.site.nunique() == 2

def test_new_bank_in_an_old_bank_building_is_a_new_site():
    d = build.link_sites(rows((2009, 1, 5, 100., "10 Elm St", "04092", "1980-01-01"), (2010, 2, 3, 200., "10 Elm St", "04092", "2010-02-01")))
    assert build.merge_renumbered(d).site.nunique() == 2

def test_same_bank_renumbered_is_one_site():
    d = build.link_sites(rows((2009, 1, 5, 100., "10 Elm St", "04092", "1980-01-01"), (2010, 1, 5, 200., "10 Elm St", "04092", "1980-01-01")))
    assert build.merge_renumbered(d).site.nunique() == 1


def test_survival_estimate_by_hand():
    import pandas as pd
    src = open(os.path.join(os.path.dirname(__file__), "..", "code", "04_extended.py"), encoding="utf-8").read()
    ns = {"np": np, "pd": pd}; exec(src[src.index("def km("):src.index("K = pd.concat")], ns)
    x = pd.DataFrame({"t": [1] * 10 + [1] * 30 + [2] * 6 + [3] * 54, "d": [1] * 10 + [0] * 30 + [1] * 6 + [0] * 54})
    k = ns["km"](x).set_index("year").survival                # 10 of 100 close, 30 leave view, then 6 of 60 close
    assert abs(k[1] - .9) < 1e-9 and abs(k[2] - .81) < 1e-9

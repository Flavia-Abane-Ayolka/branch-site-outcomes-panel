# Methodology

Plain summary: how the data was built and measured, and why each choice was made. Every number is filled in by the code.

## 1. Sources

The FDIC Summary of Deposits, {{first_year}} to {{last_year}}, was taken through the FDIC public API, year by year and state by state. Each year's row count matches the FDIC's own total. The FDIC's field dictionary is kept in `data/reference/`. FDIC event history, Census county populations, Census metro definitions (2023, and 2003 as a test) and the BLS consumer price index complete the inputs. `data/raw/PROVENANCE.txt` records the address, size, date and SHA-256 fingerprint of each download. The price index is 33 June values copied from the BLS series CUUR0000SA0 page on 28 December 2026.

## 2. Following a site through time

The FDIC number UNINUMBR is meant to stay with a location whoever owns it. It is missing on {{norows}} rows, all before 2011. Those rows are matched by cleaned address and ZIP code, then by bank, office number and ZIP code. A match is refused if the site already has a row that year. Two FDIC numbers at one address are joined when the second starts as the first ends and the bank is the same or the establishment date is old.

## 3. Events, and how sure we are

First or last appearance alone never makes an opening or a closing "confirmed". `branch_events.parquet` lists {{n_events}} events with one of these evidence labels:

| Label | Meaning |
|---|---|
| confirmed_by_fdic_event | A matching FDIC event record exists within one survey year |
| supported_by_fdic_date | No event record, but the FDIC establishment date fits. FDIC opening records in this file start in August 1999 |
| inferred | Seen in the deposit data only |
| ambiguous | Undated, or the site's ID may have been lost |
| not_an_opening | Already open in 1994, or an older site first reported late |

{{event_table}}

Counts cover sites in the panel, including US territories. "Reorganization" means the certificate changed while the holding company stayed the same.

## 4. New sites

A new site is an ordinary full-service branch (FDIC type 11) that first appears after {{first_year}}, has an establishment date no more than one survey earlier, is not a main office, is not in a store, and does not replace a nearby site of the same bank under 12 CFR 5.3. Service types follow the FDIC dictionary. Removed: 12 and 28 (retail), 13 (home banking), 21 (administrative), and main offices. Any site whose branch name or address ever mentions a supermarket or store chain is also removed, whatever its code. The full list is in `code/sitelib.py`. As a conflict-of-interest precaution, two Maine store brands are removed even where they appear only as a street name. Sites present in 1994 are left-censored: their true start is unknown, so they are never treated as openings.

## 5. Growth against established peers

The peer level is the median deposit balance of type 11 branches at least ten years old in the same county and year, with at least five peers. If there are too few, the metro area is used, then the state and market type. Year 0 is the first June survey.

Time to reach a level is estimated with closing as a competing outcome, so sites that close are not dropped. Of all new sites, {{h50_5}} had reached half the peer level by year 5 and {{h50_10}} by year 10. For the full peer level the shares are {{h100_5}} and {{h100_10}}.

## 6. Survival

Two measures are given.

1. **Fixed group.** Openings from {{cohort_first}} to {{cohort_last}}, each with five full years of follow-up: {{closed5}} closed within five years.
2. **Kaplan-Meier.** All {{km_n}} openings through 2025. Sites still open in {{last_year}}, and sites replaced nearby, are censored. Survival is {{km1}} at year 1, {{km5}} at year 5, {{km10}} at year 10 and {{km15}} at year 15.

A change of owner is not a closing. Of the closings within five years, {{after_acq}} came after the site had passed to another bank. Counting either a closing or a change of bank gives {{closed_or_sold}} within five years.

## 7. Uncertainty

Branches opened by one bank are not independent. The intervals quoted in the README come from 500 resamples of whole banks ({{n_banks}} banks). The five-year closing rate is {{closed5}}, interval {{c_lo}} to {{c_hi}}. Intervals in `survival_by_group.csv` and `survival_curves.csv` treat branches as independent and are too narrow for groups dominated by a few banks.

## 8. Robustness

**Definition of a new site.** Under nine versions, five-year closings run from {{sens_lo}} to {{sens_hi}} (`sensitivity.csv`).

**Peer group.** Median share of peer level at year 5:

{{peer_table}}

**Inflation.** In June {{last_year}} dollars, the median new site held {{real1}} at year 1, {{real3}} at year 3 and {{real5}} at year 5. Ratios to peers in the same year are not affected by inflation.

**Metro boundaries.** Using 2003 instead of 2023 definitions, {{geo_same}} of sites keep the same class, and closing rates by market type move by less than one percentage point.

**Bank size.** Using assets in {{last_year}} dollars changes group membership but not the pattern (`robustness_real_bank_size.csv`).

## 9. Does the benchmark predict later openings?

The reference classes were set using openings through 2010, whose five-year results were known by June 2015. They were then tested on {{n_test}} openings from 2015 to 2021.

{{holdout_table}}

The benchmark predicted {{ho_pred}} closing; {{ho_act}} did. Splitting by bank size and market type improves accuracy by well under 1%. For this purpose, the single overall reference class does almost as well as the finer ones. Group differences describe the past; they should not be read as precise forecasts.

## 10. What this is not

Deposits are not profit, cash flow, return on investment or productivity. A closing is not evidence of financial failure. The project recommends no locations, forecasts no sales, and ranks no institution. FDIC data does not cover credit unions. Credit unions may find the results useful for comparison, but no credit union branch is in the data.

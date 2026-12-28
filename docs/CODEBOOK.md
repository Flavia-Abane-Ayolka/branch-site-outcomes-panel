# Codebook

Plain summary: what every column means. Deposits and assets are in thousands of dollars. Open this when you meet a column you do not know.

## `new_sites.csv` and `sites.parquet` (one row per site)

`new_sites.csv` holds only new sites in the 50 states and DC. `sites.parquet` holds every site and a few working columns.

| Column | Meaning | Source |
|---|---|---|
| site_id | Project ID. Equals the FDIC location number where one exists; negative when the project assigned it | derived |
| uninumbr | First FDIC location number seen for the site | FDIC UNINUMBR |
| first_year, last_year, years_reported | First and last June survey, and number of surveys with a row | derived |
| entry_type | How the site entered (table below) | derived |
| exit_type | `open_in_2026`; `closed`; `relocated` (replaced nearby by the same bank); `closed_or_id_lost` (no FDIC number, so an ending may be only a lost link) | derived |
| closed_within_5 | yes, no, or too early to tell (opened after 2021) | derived |
| open_cert, open_brnum, close_cert | Bank certificate and office number at opening; certificate in the last survey | FDIC CERT, BRNUM |
| established | Earliest establishment date on file | FDIC SIMS_ESTABLISHED_DATE |
| open_address, open_city, state, zip, county | Location when first seen; county is a FIPS code | FDIC |
| cbsa, market_type, principal_city | 2023 metro area; `large_metro` (1 million+ people that year), `small_metro`, `micropolitan`, `rural`; whether in a principal city | Census |
| county_pop | County population that year | Census |
| asset_k, size_class | Bank's total assets at opening, and its group | FDIC ASSET |
| olat, olon | Map position at opening | FDIC |
| n_moves | Moves recorded under the same site ID | derived |
| replaced_by_site | Site that replaced this one | derived |
| nearest_same_bank_closing_miles | Distance to the nearest same-bank site that ended in the opening year or the year before | derived |
| inherited_address | A different site ended at this address within the previous two surveys | derived |
| id_source | How the first row was identified: `fdic_id`, `address`, `office_number`, `project_id` | derived |
| deposits_k_yearN, peer_ratio_yearN | Deposits, and deposits divided by peer median, N surveys after the first | FDIC, derived |

### entry_type

| Value | Meaning | Counted as new |
|---|---|---|
| new_site | Ordinary full-service branch whose FDIC date fits its first survey | yes |
| new_site_former_branch_address | Same, at an address another site left within two surveys | yes |
| relocation | Same bank or holding company ended a site within the 12 CFR 5.3 distance | no |
| older_site_first_reported_late | FDIC date is more than one survey before the first row | no |
| undated_site, undated_new_reporter | No date on file; the second also belongs to a bank not seen the year before | no |
| present_in_1994 | Already in the first survey | no |
| main_office, excluded_type_or_retail, other_service_type | Outside the scope. "Other" covers drive-through, military, mobile and trust offices | no |

## `panel_branch_year.parquet` (one row per site and year)

Main offices, retail-store, internet and administrative sites are removed.

| Column | Meaning |
|---|---|
| site_id, year, site_age | Site, June survey, and surveys since first seen (counted from 1994 for older sites) |
| event | Entry type in the first year; `relocation_same_id` when the address moved under the same ID |
| exit_event | Exit type, on the last row. The closing falls between this survey and the next |
| move_miles | Distance moved, where known. Moves over 25 miles are blank because they are usually map errors |
| cert, brnum, uninumbr, id_source | Identifiers for that row |
| service_type | FDIC office type: 11 full service; 22 military; 23 drive-through; 29 mobile or seasonal; 30 trust; others rare |
| deposits_k | Deposits on 30 June |
| deposit_basis | FDIC BRCENM: E estimated, C combined with another office, N no deposits |
| dep_valid | False when deposits are reported elsewhere (C or N) |
| peer_median_k, peer_n, peer_level | Peer median, number of peers, and whether county, metro area or state market type was used |
| peer_ratio | deposits_k divided by peer_median_k |
| bank_assets_k, state, county_fips, cbsa, market_type, county_pop, cbsa_pop, lat, lon | As above, for that year. 2026 population repeats 2025 |

## `branch_events.parquet` (one row per event)

| Column | Meaning |
|---|---|
| site_id, uninumbr | The site, and its FDIC number at the time |
| year | June survey in which the change first shows. For closings, the first survey without the site |
| event_type | opening; relocation_new_id; relocation_same_id; acquired_by_other_bank; reorganization_same_holding_company; administrative_id_change; returned_after_missing_years; closure; replaced_by_nearby_site; closure_or_id_lost; already_open_1994; first_report_undated; first_report_of_older_site; opening_other_service_type |
| evidence | confirmed_by_fdic_event, supported_by_fdic_date, inferred, ambiguous, not_an_opening. See METHODOLOGY.md |

## Main tables in `report/tables/`

| File | Contents |
|---|---|
| survival_by_group.csv, ramp_by_group.csv | Fixed 1995 to 2021 openings: closings, and deposit quantiles at years 1, 3 and 5 |
| survival_curves.csv | Kaplan-Meier survival by year, with sites at risk and 95% intervals |
| time_to_peer_level.csv | Share that had reached 50%, 75% and 100% of peer level, by year |
| deposits_nominal_and_real.csv | Deposits in current and June 2026 dollars, in thousands |
| event_evidence.csv, events_by_year.csv | Event counts by evidence, and by year |
| sensitivity.csv, robustness_*.csv | Other definitions, peers, metro boundaries and bank size |
| holdout_test.csv | Test of the benchmark on openings from 2015 to 2021 |

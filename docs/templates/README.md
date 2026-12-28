# Branch Site Outcomes Panel

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25730248.svg)](https://doi.org/10.5281/zenodo.25730248)

**Status:** {{stamp}} v1.1.0 | **Maintainer:** Flavia Abane Ayolka, [ORCID 0009-0002-0001-7550](https://orcid.org/0009-0002-0001-7550) | **License:** code MIT, data CC BY 4.0

**In plain terms:** When an organization wants to open a new location, it approves a forecast. It seldom publishes what happened next. Bank branches are a rare public exception. This project follows every ordinary US bank branch site from {{first_year}} to {{last_year}} and shows how fast new ones grew and how many closed.

New here? Read [docs/START_HERE.md](docs/START_HERE.md). Terms are explained in [docs/GLOSSARY.md](docs/GLOSSARY.md).

## What the record shows

Based on {{openings_headline}} new sites that opened between the {{cohort_first}} and {{cohort_last}} surveys:

| After | Median new site, as a share of established local branches | Middle half of sites | Had reached the established level at least once |
|---|---|---|---|
| 1 year | {{r1_50}} | {{r1_25}} to {{r1_75}} | {{reach1}} |
| 3 years | {{r3_50}} | {{r3_25}} to {{r3_75}} | {{reach3}} |
| 5 years | {{r5_50}} | {{r5_25}} to {{r5_75}} | {{reach5}} |

**{{closed5}} closed within five years** (95% interval {{c_lo}} to {{c_hi}}, allowing for banks that open many branches). Another {{replaced5}} were replaced by a nearby site of the same bank. Under nine versions of the rules, the five-year closing rate runs from {{sens_lo}} to {{sens_hi}}. A closing is not evidence that a branch failed.

![Ramp curve](report/figures/fig1_ramp.png)

The deposit shares cover sites still open and reporting. The last column counts closed sites as "not reached" unless they got there first.

## What is new here

A 2023 Federal Reserve note, [Size and Survival of Entrants to Retail Banking](https://www.federalreserve.gov/econres/notes/feds-notes/size-and-survival-of-entrants-to-retail-banking-20230901.html), already studied the growth and survival of new branches from 1975 to 2020. It reports that almost 30% close within ten years; this panel finds {{closed10}}, using different rules. This project adds an open, rebuildable site-level panel through {{last_year}}, growth measured against established branches in the same place and year, and full distributions by bank size and market type.

## Using it as an outside view

Tested on {{n_test}} later openings, the overall figures predicted closings almost as well as figures split by bank size and market type. Start with the overall numbers and treat group differences as background. Credit unions can compare their plans with these results, but the FDIC data contains no credit union branches.

The raw source files belong to the FDIC, the Census Bureau and BLS. The site IDs, event labels, peer levels and tables are derived by this project.

## Files

| File | What it is |
|---|---|
| `data/processed/new_sites.csv` | One row per new site ({{openings_all}} rows). Opens in Excel. |
| `data/processed/panel_branch_year.parquet` | The full panel: {{panel_rows}} branch-years, {{panel_sites}} sites. For R or Python. |
| `data/processed/sites.parquet` | Every site, including excluded ones, with the reason for its label |
| `data/processed/branch_events.parquet` | {{n_events}} openings, moves, ownership changes and closings, each with its evidence label |
| `report/tables/` | Ramp curves, survival curves, time to reach peer level, robustness and hold-out tests |
| `data/processed/qa_report.txt` | All checks |
| `docs/METHODOLOGY.md` | How everything was done, and why |
| `docs/CODEBOOK.md`, `docs/LIMITATIONS.md` | Column definitions, and what this cannot tell you |

## Run it

```
pip install -r requirements.txt
python code/01_fetch.py      # about 30 minutes, 313 MB from FDIC and Census; pauses when the FDIC asks it to
python code/02_build.py      # under 2 minutes, needs about 8 GB of memory
python code/03_analyze.py
python code/04_extended.py
python code/05_figures.py
python code/06_docs.py
python code/07_paper_analysis.py   # extra results and figures for the preprint
python -m pytest tests
```

The raw files are not stored here. `data/raw/PROVENANCE.txt` lists each one's web address, size, date and fingerprint. The FDIC can revise past years, so a later download may differ slightly.

## How sites are labeled

1. **One ID per site.** The FDIC location number is used where present. Rows without one ({{norows}}, all before 2011) are matched by address, then by office number.
2. **New site.** An ordinary full-service branch, first seen after {{first_year}}, whose FDIC opening date fits that survey.
3. **Not new.** Acquired branches keep their site ID. Older branches first reported late, and undated sites, are set aside.
4. **Relocation.** The same bank or holding company closes one site and opens another within the short-distance limits in [12 CFR 5.3](https://www.law.cornell.edu/cfr/text/12/5.3): 1,000 feet in a principal city, one mile elsewhere in a metro area, two miles outside.
5. **Removed.** Main offices, retail-store, administrative and internet types. Store branches coded as ordinary branches are screened by name.
6. **Peer level.** Median deposits of ordinary branches at least ten years old, same county and year, minimum five.

**Outside check.** {{chk_open}} of new sites since 2001 have an FDIC "Branch Opening" record, and {{chk_close}} of closings since 2000 have a "Branch Closing" record. Those records were not used to label openings or closings, though they come from the same agency, so this is a consistency check and not fully independent proof.

This project measures outcomes after the fact. It contains no site-selection or sales-forecast model and does not rank institutions.

## Sources

| Source | Years | Terms |
|---|---|---|
| [FDIC Summary of Deposits](https://api.fdic.gov/banks/docs) | {{first_year}} to {{last_year}} | US government public data |
| [FDIC BankFind event history](https://api.fdic.gov/banks/docs) | through December 2026 | US government public data |
| [Census county population](https://www2.census.gov/programs-surveys/popest/) | 1994 to 2025 | US government public data |
| [BLS consumer price index, CUUR0000SA0](https://data.bls.gov/timeseries/CUUR0000SA0) | June 1994 to June 2026 | US government public data |
| [Census metropolitan area files](https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/) | 2003 and 2023 | US government public data |

AI assistance: Claude (Anthropic) helped write the code and draft the documents.

## Citation

Ayolka, F. A. (2026). *Branch Site Outcomes Panel* (Version 1.1.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.25730248

This DOI always leads to the newest version. Version 1.0.0 is https://doi.org/10.5281/zenodo.25730249. Version 1.1.0 adds the preprint's analysis script (`code/07_paper_analysis.py`) and its results (`report/paper_stats.json`). The data are unchanged.

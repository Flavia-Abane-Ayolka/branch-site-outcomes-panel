# Start Here

Plain summary: what this project is, in one page. Terms are explained in [GLOSSARY.md](GLOSSARY.md).

**What it is.** A free public dataset that shows what happened to {{openings_all}} new US bank branches after they opened.

**Why it matters.** Organizations approve new locations on a forecast, and seldom publish the result. Boards then have little to compare the next forecast with. It is like buying a house without seeing what nearby houses sold for. This dataset supplies the comparison.

**Where the information comes from.** All sources are free and public.

| Source | In plain terms | One row is |
|---|---|---|
| FDIC Summary of Deposits | A yearly count of deposits at every insured bank branch | One branch in one year |
| FDIC event history | Official records of openings, closings and moves | One event |
| Census population and metro files | County populations, and which counties form a metro area | One county |

**How to use it.** Open `data/processed/new_sites.csv` in Excel, or start with the tables in `report/tables/`. To judge a proposal, find the row for a similar bank size and market type, then compare the forecast with the range shown.

**Before you cite it,** read [LIMITATIONS.md](LIMITATIONS.md).

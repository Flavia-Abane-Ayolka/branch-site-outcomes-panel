# Limitations

Plain summary: what this project cannot tell you, and where the data is weak. Read before citing anything.

1. **Deposits are not profit.** The FDIC reports deposits per branch, not cost, income or customers. A site can hold few deposits and still pay its way.
2. **Banks decide where deposits are booked.** Large accounts may be booked at one office. Medians limit the effect; averages would be misleading. Some new sites also start with accounts moved from other branches: {{above0}} were already at the peer level in their first survey.
3. **One snapshot a year.** A site seen first in June may be 1 day or 12 months old, or somewhat older. "Year 1" is the next June survey. Sites that open and close between two surveys are never seen: {{unseen}} of FDIC-recorded full-service openings from 2001 to 2026. A further {{never_other}} never appear for other reasons. True early closing rates are therefore a little higher.
4. **Lost IDs before 2011.** {{norows}} rows have no FDIC location number, mostly savings-bank branches. Most were matched by address or office number. {{undated}} undated sites could not be classed as new or old and are outside the headline. Some were real openings, so results for {{cohort_first}} to 2010 likely understate closings slightly. Including all of them gives {{sens_hi}}, an upper bound.
5. **Closing is not the same as failing.** By year five, {{changed}} of surviving sites report under a different bank certificate, through merger, sale or reorganization. Some closings follow a merger, not weak results.
6. **Deposit curves describe survivors.** Closed sites drop out of the medians. Use the "reached peer level" column for a measure that keeps them.
7. **Peers are local, not matched.** The comparison is with older branches in the same county and year, whatever their bank or street. It is descriptive and does not show cause.
8. **Some store branches may remain.** The FDIC's code for store branches was little used before 1997, and some store branches carry the ordinary code in later years too. Branches whose name or address mentions a supermarket or store chain are removed. A store branch with an ordinary name and code cannot be detected and may remain.
9. **Bank size is not adjusted for inflation.** One billion dollars in 1995 was a larger bank than in 2021. Compare size groups within an era.
10. **Uneven weight.** One institution opened {{topshare}} of all headline sites, and more in some groups. The tables show the largest opener's share, and groups under 30 openings are suppressed.
11. **Market types use 2023 metro boundaries for all years.** County populations for 2011 to 2019 are the 2020-vintage estimates, before the 2020 census revision.
12. **Banks only.** Credit unions do not report branch deposits to the FDIC. Applying these results to them, or to other industries, is a judgment.
13. **Many closings before late 1999 are inferred.** FDIC opening and closing records in this project start in August 1999. See the evidence labels in `branch_events.parquet`.
14. **Reference classes add little precision.** In the hold-out test, splitting by size and market improved predictions by well under 1%.

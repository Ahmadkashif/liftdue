# liftdue: what it must do

**User:** a service manager at a lift company, or a building owner, planning January's calls.

**Core idea:** rank every lift by the risk that no yearly (Category 1) safety test is filed for it, using only what was public at the start of the year.

## Criteria

1. Features for a test year use violations from two or more years back, because the newer ones are not out on 1 January.
2. The held-out year is not used for fitting or tuning, and neither are violations that came out after 1 January of that year.
3. The ranking is compared with a simple rule a manager could use, on every lift and on lifts with no known miss.
4. Each ranked lift comes with the reasons that raised its score.
5. `rank` reads the city's two files as they are, and explains bad files and years it can't rank.
6. The demo runs offline, writes one self-contained page, and labels what is recorded and what is made up.

## Out of scope

Late filings that were still accepted, five-year tests, repair deadlines, and whether a lift is safe.

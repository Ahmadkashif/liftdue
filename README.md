# liftdue

In New York City every lift needs a yearly safety test, and owners who don't file it get a violation. liftdue ranks lifts by the risk that the filing will be missed, so a service manager knows whom to call first in January.

![The demo page](demo/screenshot.png)

## Quick start

```sh
uv run liftdue demo      # offline, writes demo/index.html
uv run pytest
```

To rank real lifts, download the two files described in [DATA_LICENSES.md](DATA_LICENSES.md), then:

```sh
uv run liftdue rank --devices devices.csv --violations violations.csv --year 2027 --top 20
uv run liftdue rank --devices devices.csv --violations violations.csv --year 2027 --building 1000001
```

## How it works

1. A miss is a "failure to file" violation for the yearly Category 1 test. The city says filings not submitted by 21 January of the following year are not accepted and these violations are issued ([Department of Buildings](https://www.nyc.gov/site/buildings/safety/elevator-compliance.page), read 2026-12-31).
2. Violations come out many months later. On 1 January 2025 the newest public ones were for test year 2023, so that is where the features stop.
3. The features are the lift's own past misses and unproven repairs, the same for other lifts in the building, the kind of lift, the borough and the area.
4. A logistic regression turns them into a risk. Its weights are readable in [model.json](src/liftdue/data/model.json), and scoring needs only the Python standard library.

No language model is used.

## Measured results

Fitted on test years 2021 to 2023 and tested on 2025. The penalty was chosen on 2023.

| Test year 2025 | Every lift | Lifts with no known miss |
|---|---|---|
| Lifts | 87,515 | 76,506 |
| Missed the filing | 5.4% | 2.2% |
| Missed, in the top 5% by liftdue | 56.0% | 7.6% |
| Missed, in the top 5% by the simple rule | 53.0% | 3.5% |
| Gain in the top 5%, 95% interval | 1.8 to 4.1 points | 2.6 to 6.2 points |
| AUC, liftdue / simple rule | 0.858 / 0.798 | 0.683 / 0.518 |

The simple rule sorts by the lift's own misses in the last two known years, then by its building's. Intervals come from resampling whole buildings.

- **Repeat cases are easy.** The simple rule finds most of them, and the model adds only 3 points.
- **The model helps most with lifts that have no known miss.** Even there, 92% of its top 5% did file.
- **The percentages run high.** The model expected 7.4% to miss and 5.4% did, because misses have become rarer since 2022. Trust the order more than the number. The Brier score is 0.0358, against 0.0395 for using only the last known year.

## Limits

- The city's lift list shows today's status only. Which lifts were in use in an earlier year is worked out from it, so some are wrongly in or out. 348 misses in 2025 belong to lifts this leaves out.
- Violations later dismissed still count as misses.
- Lifts filed late but accepted can't be seen in these files.
- For test year 2021, misses three known years back can't be seen, because this kind of violation starts with test year 2018.
- Tested on one year in one city.
- A missed filing is a paperwork record. It does not show that a lift is unsafe or that anyone did wrong. This is not legal advice.

## Data

DOB NOW Elevator Safety Compliance and DOB Safety Violations, from NYC Open Data. No records are in this repo. See [DATA_LICENSES.md](DATA_LICENSES.md). The code is under the [MIT licence](LICENSE).

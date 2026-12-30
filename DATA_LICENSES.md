# Data sources and terms

The MIT licence covers the code only.

| File | Dataset | Columns fetched |
|---|---|---|
| `devices.csv` | [DOB NOW Elevator Safety Compliance](https://data.cityofnewyork.us/d/e5aq-a4j2) | device number, type, status, status date, equipment type, report years and dates, building number, borough, neighbourhood |
| `violations.csv` | [DOB Safety Violations](https://data.cityofnewyork.us/d/855j-jady), only rows where `device_type` is `Elevators` | device number, violation type, issue date, cycle end date, status, building number |

- **Publisher:** New York City Department of Buildings, through NYC Open Data.
- **Version:** rows as published on 2026-12-31 (the city updates both daily). 120,999 lift rows and 285,006 violation rows.
- **How fetched:** 2026-12-31, one request per file to the documented API (`https://data.cityofnewyork.us/resource/<id>.csv` with `$select`, `$where` and `$limit=500000`), with a generic client name. Street addresses were not fetched. The files hold no names of people.
- **Terms:** the dataset pages show no licence. New York City Administrative Code 23-502(d) says: "Such public data sets shall be made available without any registration requirement, license requirement or restrictions on their use provided that the department may require a third party providing to the public any public data set, or application utilizing such data set, to explicitly identify the source and version of the public data set, and a description of any modifications made to such public data set." Read 2026-12-31 in an unofficial copy at https://nyc-laws.readthedocs.io/en/latest/nycadmincode/t23/c05/
- **Changes made:** rows were turned into one row per lift and test year, with counts for the building and area.
- **In this repo:** no records. `model.json` holds the weights and `results.json` holds summary scores. The buildings in the demo are made up.

The City of New York does not endorse this project.

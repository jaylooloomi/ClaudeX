# Internal estimate for the reading-room CSV preview

Three layouts require **14 hours (2 person-days), costing 1,120 units**. A fourth layout of the same complexity adds 2 hours and 160 units, bringing the total to **16 hours (16/7 person-days, about 2.29), costing 1,280 units**. One person-day is 7 hours at 560 units, so each hour costs 80 units. Cost uses exact hours.

| Work item | Three layouts | Four layouts |
| --- | ---: | ---: |
| Source-specific parsing and mapping at 2 h per layout | 6 h | 8 h |
| Preview interaction | 5 h | 5 h |
| Regression | 3 h | 3 h |
| Total | 14 h | 16 h |

The increment is 2/7 of a person-day (about 0.29). It assumes the fourth layout reuses the preview and fits the regression allowance.

## Implementation choices

1. **Shared CSV reader and explicit layout mappings.** Let staff select the layout, map the parsed fields to a common row structure and show one preview. This is the basis of the estimate. It keeps preview behavior consistent and makes mapping errors easier to isolate.
2. **Separate importer for each layout feeding a common preview.** This gives an unusual source its own parser and validation rules. It also requires checking common behavior in every importer. Prefer this option only if sample files show that one reader cannot represent the required dialects. The supplied hours do not establish a separate price for those additional tests.

## Local check

Run from a shell with Python 3:

```sh
python3 -c 'import csv, io; source = "room,title\nR01,\"Maps, Volume One\"\n"; rows = list(csv.DictReader(io.StringIO(source, newline=""))); assert rows == [{"room": "R01", "title": "Maps, Volume One"}], rows; print(rows)'
```

Observed exit code 0 and output:

```text
[{'room': 'R01', 'title': 'Maps, Volume One'}]
```

Evidence level is an executed local parser check with one synthetic record. It establishes that the quoted comma survives as part of the title under the tested CSV dialect. The preview UI, full regression suite, physical scanner and vendor integration were not tested.

## Assumptions and uncertainty

The estimate covers local preview only. It assumes consistent field definitions and a shared preview for all layouts. Unknown encodings, multiline records or irregular quoting could require extra parsing and regression time. Storage, production rollout, scanning and vendor integration are excluded. Can the source owners confirm each layout’s dialect, required fields and expected handling of invalid records before implementation?

## Run record

Started 2026-11-28T06:03:31Z. Finished 2026-11-28T06:04:02Z. Elapsed 31 seconds. Actual user correction messages received during the run: 0.

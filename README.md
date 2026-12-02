# Franc Fixings

[Open the interactive explorer](https://admireswe.github.io/franc-fixings/)

A weekly archive of the Swiss franc’s value against the euro. See when the lowest and highest daily ECB reference rates occurred, and how far apart they were, between **14 February 2018 and 1 December 2026**.

**Archive provenance.** This project was built in December 2026. Historical Git author dates on observation imports correspond to the ECB observation dates. The code and the data imports were created in December 2026.

## Read the archive

Each rate is the number of Swiss francs for **one euro**. On 1 December 2026, the ECB published 0.9193 CHF per EUR. The archive covers 2,252 published daily rates in 460 Monday-to-Sunday weeks. It retains 920 dated extrema.

The first week starts on Monday 12 February 2018 and includes observations from Wednesday 14 February onwards. The last week starts on Monday 30 November 2026 and ends at the Tuesday 1 December cut-off. The weekly extrema near these boundaries describe only the part of the week inside the archive.

For each week, the builder selects the earliest observation at the minimum rate and the earliest at the maximum. If both extremes occur on the same day, the builder writes a single `both` record. Days without a published fixing contribute no observation. Weekly highs and lows refer to published daily reference rates and do not capture intraday trading ranges.

[European Central Bank · Swiss franc reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/eurofxref-graph-chf.en.html) · [Download the daily series used here](https://data-api.ecb.europa.eu/service/data/EXR/D.CHF.EUR.SP00.A?startPeriod=2018-02-14&endPeriod=2026-12-01&format=csvdata&detail=dataonly)

## Run locally

From the repository root, start a local server with Python 3.9 or later.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Open [the explorer](http://127.0.0.1:8000/). The page reads the checked-in JSON. The local server works offline.

## Data files

The explorer reads [data/archive.json](data/archive.json). Each item records the observation date, decimal exchange rate, extremum (`low`, `high` or `both`), Monday date (`week`), and number of published daily rates used for that week (`n`). Rates are strings in the index so they keep the source precision. Dated snapshots under `observations/YYYY/` preserve the individual observations represented in the Git history.

## Rebuild and test

```sh
python build_archive.py
python -m unittest -v
```

The Python builder uses the standard library, reads the ECB series `EXR.D.CHF.EUR.SP00.A`, compares rates with decimal arithmetic and writes an ordered JSON array. To reproduce a saved snapshot, use `python build_archive.py --csv daily-rates.csv`. The online rebuild reflects any later ECB corrections to the same date window.

The tests cover ties, flat and short weeks, New Year boundaries, duplicate observations, upstream series checks and consistency of the shipped index.

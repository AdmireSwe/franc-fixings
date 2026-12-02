"""Rebuild the EUR/CHF weekly extrema from the ECB daily reference series."""

import argparse
import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
import io
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

START = date(2018, 2, 14)
END = date(2026, 12, 1)
SERIES = "EXR.D.CHF.EUR.SP00.A"
URL = (
    "https://data-api.ecb.europa.eu/service/data/EXR/D.CHF.EUR.SP00.A"
    f"?startPeriod={START}&endPeriod={END}&format=csvdata&detail=dataonly"
)
DEFAULT_OUTPUT = Path(__file__).parent / "data" / "archive.json"


def weekly_extrema(observations):
    """Select the earliest date at each extreme; retain one record for flat weeks."""
    by_week = defaultdict(list)
    for day, rate in sorted(observations.items()):
        monday = day - timedelta(days=day.weekday())
        by_week[monday].append((day, rate))

    records = []
    for monday, days in sorted(by_week.items()):
        low = min(days, key=lambda entry: entry[1])
        high = max(days, key=lambda entry: entry[1])
        selected = [(low, "both")] if low == high else [(low, "low"), (high, "high")]
        for (day, rate), kind in sorted(selected):
            records.append({
                "date": day.isoformat(),
                "rate": format(rate, "f"),
                "kind": kind,
                "week": monday.isoformat(),
                "n": len(days),
            })
    return records


def observations_from_csv(source):
    reader = csv.DictReader(source)
    required = {"KEY", "TIME_PERIOD", "OBS_VALUE"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("CSV must include KEY, TIME_PERIOD and OBS_VALUE")
    result = {}
    for row in reader:
        if row["KEY"] != SERIES:
            raise ValueError(f"Unexpected series on CSV line {reader.line_num}")
        day = date.fromisoformat(row["TIME_PERIOD"])
        if not START <= day <= END:
            continue
        rate = Decimal(row["OBS_VALUE"])
        if not rate.is_finite() or rate <= 0:
            raise ValueError(f"Invalid rate on {day}")
        if day in result:
            raise ValueError(f"Duplicate observation on {day}")
        result[day] = rate
    if START not in result or END not in result:
        raise ValueError(f"Expected published observations on both {START} and {END}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Read a saved SDMX CSV instead of downloading")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.csv:
        source = args.csv.open(encoding="utf-8-sig", newline="")
    else:
        response = urlopen(Request(URL, headers={"User-Agent": "FrancFixings/1.0"}), timeout=30)
        source = io.TextIOWrapper(response, encoding="utf-8-sig", newline="")
    with source:
        observations = observations_from_csv(source)
    records = weekly_extrema(observations)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    # Keep one record per line so a source revision is straightforward to inspect.
    rows = (json.dumps(row, separators=(",", ":"), ensure_ascii=False) for row in records)
    data = "[\n" + ",\n".join(rows) + "\n]\n"
    with NamedTemporaryFile(dir=args.output.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(data.encode("utf-8"))
    try:
        temporary.replace(args.output)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"{len(observations)} daily rates; {len({r['week'] for r in records})} weeks; "
          f"{len(records)} dated observations")


if __name__ == "__main__":
    main()

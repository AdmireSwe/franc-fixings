import csv
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
import unittest

from build_archive import END, SERIES, START, observations_from_csv, weekly_extrema


def read_rows(entries):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(["KEY", "TIME_PERIOD", "OBS_VALUE"])
    writer.writerows(entries)
    stream.seek(0)
    return observations_from_csv(stream)


class ArchiveTests(unittest.TestCase):
    def test_selects_first_extreme_on_ties_in_chronological_order(self):
        observations = {
            date(2022, 1, 7): Decimal("0.900"),
            date(2022, 1, 5): Decimal("0.900"),
            date(2022, 1, 3): Decimal("1.02"),
            date(2022, 1, 4): Decimal("1.02"),
        }
        records = weekly_extrema(observations)
        self.assertEqual([(r["date"], r["kind"], r["rate"]) for r in records],
                         [("2022-01-03", "high", "1.02"), ("2022-01-05", "low", "0.900")])
        self.assertTrue(all(r["n"] == 4 and r["week"] == "2022-01-03" for r in records))

    def test_partial_and_flat_weeks_across_calendar_year(self):
        observations = {d: Decimal("1.0") for d in
                        [date(2020, 12, 31), date(2021, 1, 1), date(2021, 1, 4)]}
        records = weekly_extrema(observations)
        self.assertEqual([(r["date"], r["week"], r["kind"], r["n"]) for r in records], [
            ("2020-12-31", "2020-12-28", "both", 2),
            ("2021-01-04", "2021-01-04", "both", 1),
        ])

    def test_source_bounds_series_duplicates_and_invalid_rates(self):
        edges = [(SERIES, START, "1.2"), (SERIES, END, "0.9193")]
        self.assertEqual(len(read_rows([*edges, (SERIES, END + timedelta(days=1), "0.95")])), 2)
        invalid_rows = [(SERIES, START, "1.3"), ("EXR.D.USD.EUR.SP00.A", START, "1.2"),
                        (SERIES, START + timedelta(days=1), "NaN"),
                        (SERIES, START + timedelta(days=1), "-0.3")]
        for row in invalid_rows:
            with self.subTest(row=row), self.assertRaises(ValueError):
                read_rows([*edges, row])
        with self.assertRaises(ValueError):
            read_rows(edges[:1])

    def test_committed_index_has_unique_ordered_dates_and_consistent_week_pairs(self):
        archive = Path(__file__).parent / "data" / "archive.json"
        records = json.loads(archive.read_text())
        days = [r["date"] for r in records]
        self.assertEqual(days, sorted(set(days)))
        by_week = {}
        for row in records:
            day = date.fromisoformat(row["date"])
            self.assertTrue(START <= day <= END)
            monday = date.fromisoformat(row["week"])
            self.assertEqual(monday.weekday(), 0)
            self.assertTrue(0 <= (day - monday).days <= 6)
            by_week.setdefault(monday, []).append(row)
        for group in by_week.values():
            self.assertEqual(len({r["n"] for r in group}), 1)
            kinds = {r["kind"]: Decimal(r["rate"]) for r in group}
            if "both" in kinds:
                self.assertEqual(len(group), 1)
            else:
                self.assertEqual(len(group), 2)
                self.assertLess(kinds["low"], kinds["high"])


if __name__ == "__main__":
    unittest.main()

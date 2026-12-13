import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import commute_book as cb


def run(path, *argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cb.main(["--file", path] + list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "book.json")

    def r(self, *argv):
        return run(self.path, *argv)


class Parsing(unittest.TestCase):
    def test_minutes(self):
        self.assertEqual(cb.parse_minutes("25"), 25)
        for bad in ("0", "-3", "2.5", "abc"):
            with self.assertRaises(cb.BookError):
                cb.parse_minutes(bad)

    def test_km(self):
        self.assertEqual(cb.parse_km("12.5"), 12.5)
        for bad in ("-1", "1.234", "abc"):
            with self.assertRaises(cb.BookError):
                cb.parse_km(bad)

    def test_dates_and_times(self):
        with self.assertRaises(cb.BookError):
            cb.parse_date("2026-12-32")
        with self.assertRaises(cb.BookError):
            cb.parse_time("8am")

    def test_slug(self):
        self.assertEqual(cb.slug("Green Park Flat #3B"), "green-park-flat-3b")


class Listings(Base):
    def test_add_listing(self):
        code, out, _ = self.r("listing", "Green Park flat", "--to", "Cyber Hub", "--claim", "20")
        self.assertEqual(code, 0)
        self.assertIn("listing green-park-flat: Green Park flat, ad claims 20 min to Cyber Hub", out)

    def test_duplicate_listing(self):
        self.r("listing", "Green Park flat", "--to", "Cyber Hub", "--claim", "20")
        code, _, err = self.r("listing", "green park flat", "--to", "Cyber Hub", "--claim", "25")
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)

    def test_zero_claim_rejected(self):
        code, _, err = self.r("listing", "X", "--to", "Y", "--claim", "0")
        self.assertEqual(code, 2)
        self.assertIn("1 or more", err)


class Runs(Base):
    def setUp(self):
        super().setUp()
        self.r("listing", "Green Park flat", "--to", "Cyber Hub", "--claim", "20")

    def test_run_logged(self):
        code, out, _ = self.r("run", "Green Park flat", "--on", "2026-12-11", "--at", "08:10",
                              "--minutes", "28", "--peak", "yes", "--km", "12.5")
        self.assertEqual(code, 0)
        self.assertIn("run r1 for green-park-flat: 2026-12-11 08:10, 28 min, 12.5 km", out)

    def test_unknown_listing(self):
        code, _, err = self.r("run", "Ghost", "--on", "2026-12-11", "--at", "08:10",
                              "--minutes", "28", "--peak", "yes")
        self.assertEqual(code, 2)
        self.assertIn("add it first", err)

    def test_bad_peak_value(self):
        code, _, _ = self.r("run", "Green Park flat", "--on", "2026-12-11", "--at", "08:10",
                            "--minutes", "28", "--peak", "maybe")
        self.assertEqual(code, 2)

    def test_zero_minutes(self):
        code, _, err = self.r("run", "Green Park flat", "--on", "2026-12-11", "--at", "08:10",
                              "--minutes", "0", "--peak", "yes")
        self.assertEqual(code, 2)
        self.assertIn("1 or more", err)


class Report(Base):
    def setUp(self):
        super().setUp()
        self.r("listing", "Green Park flat", "--to", "Cyber Hub", "--claim", "20")
        self.r("run", "Green Park flat", "--on", "2026-12-11", "--at", "08:10",
               "--minutes", "28", "--peak", "yes", "--km", "12.5")
        self.r("run", "Green Park flat", "--on", "2026-12-12", "--at", "18:30",
               "--minutes", "55", "--peak", "yes")
        self.r("run", "Green Park flat", "--on", "2026-12-10", "--at", "23:00",
               "--minutes", "22", "--peak", "no")
        self.r("listing", "Sector 9", "--to", "Cyber Hub", "--claim", "15")
        self.r("run", "Sector 9", "--on", "2026-12-11", "--at", "09:00",
               "--minutes", "30", "--peak", "yes")
        self.r("listing", "Noida flat", "--to", "Sector 62", "--claim", "40")
        self.r("run", "Noida flat", "--on", "2026-12-11", "--at", "10:00",
               "--minutes", "35", "--peak", "yes")
        self.r("listing", "Dwarka flat", "--to", "Cyber Hub", "--claim", "30")
        self.r("run", "Dwarka flat", "--on", "2026-12-11", "--at", "22:00",
               "--minutes", "25", "--peak", "no")
        self.r("listing", "Untimed flat", "--to", "Cyber Hub", "--claim", "18")

    def test_counts_and_extremes(self):
        code, out, _ = self.r("report", "Green Park flat", "--as-of", "2026-12-13")
        self.assertEqual(code, 0)
        self.assertIn("runs: 3 (2 peak, 1 off peak), fastest 22 min, slowest 55 min", out)
        self.assertIn("r2 2026-12-12 18:30 peak, 55 min", out)
        self.assertIn("r3 2026-12-10 23:00 off peak, 22 min", out)

    def test_speed_text(self):
        _, out, _ = self.r("report", "Green Park flat", "--as-of", "2026-12-13")
        self.assertIn("r1 2026-12-11 08:10 peak, 28 min, 12.5 km (27 km/h)", out)

    def test_optimistic_flag(self):
        _, out, _ = self.r("report", "Green Park flat", "--as-of", "2026-12-13")
        self.assertIn("! CLAIM OPTIMISTIC: ad says 20 min, your fastest run was 22 min and the slowest 55 min", out)

    def test_single_and_off_peak_flags(self):
        _, out, _ = self.r("report", "Sector 9", "--as-of", "2026-12-13")
        self.assertIn("! CLAIM OPTIMISTIC: ad says 15 min, your fastest run was 30 min", out)
        self.assertIn("! SINGLE RUN: timed once, so it is not a pattern yet", out)
        self.assertNotIn("NOT TIMED AT PEAK", out)

    def test_no_peak_flag(self):
        _, out, _ = self.r("report", "Dwarka flat", "--as-of", "2026-12-13")
        self.assertIn("! NOT TIMED AT PEAK: every run you logged was off peak", out)
        self.assertNotIn("CLAIM OPTIMISTIC", out)

    def test_claim_holds(self):
        _, out, _ = self.r("report", "Noida flat", "--as-of", "2026-12-13")
        self.assertNotIn("CLAIM OPTIMISTIC", out)
        self.assertNotIn("ONLY OFF PEAK", out)

    def test_ordering_and_untimed(self):
        _, out, _ = self.r("report", "--as-of", "2026-12-13")
        order = [line.split(":")[0].strip() for line in out.split("\n")
                 if line.startswith("  ") and ": ad says" in line and not line.strip().startswith("!")]
        self.assertEqual(order, ["green-park-flat", "sector-9", "dwarka-flat", "noida-flat",
                                 "untimed-flat"])
        self.assertIn("no timed run yet:", out)

    def test_as_of_excludes_later_runs(self):
        _, out, _ = self.r("report", "Green Park flat", "--as-of", "2026-12-10")
        self.assertIn("runs: 1 (0 peak, 1 off peak), fastest 22 min, slowest 22 min", out)
        self.assertIn("! NOT TIMED AT PEAK", out)

    def test_unknown_listing_filter(self):
        code, _, err = self.r("report", "Ghost", "--as-of", "2026-12-13")
        self.assertEqual(code, 2)
        self.assertIn("add it first", err)

    def test_empty_book(self):
        empty = os.path.join(self.dir.name, "empty.json")
        code, out, _ = run(empty, "report", "--as-of", "2026-12-13")
        self.assertEqual(code, 0)
        self.assertIn("no listings yet", out)
        self.assertFalse(os.path.exists(empty))

    def test_report_is_read_only(self):
        with open(self.path, "rb") as fh:
            before = fh.read()
        self.r("report", "--as-of", "2026-12-13")
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(), before)


class Durability(Base):
    def test_failed_write_keeps_old_file(self):
        self.r("listing", "A flat", "--to", "X", "--claim", "20")
        with open(self.path, "rb") as fh:
            before = fh.read()
        with mock.patch("os.replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                run(self.path, "listing", "B flat", "--to", "X", "--claim", "20")
        with open(self.path, "rb") as fh:
            self.assertEqual(fh.read(), before)
        leftovers = [n for n in os.listdir(self.dir.name) if n.startswith(".commute-book-")]
        self.assertEqual(leftovers, [])

    def test_corrupt_file(self):
        with open(self.path, "w") as fh:
            fh.write("{not json")
        code, _, err = self.r("report", "--as-of", "2026-12-13")
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_store_shape(self):
        self.r("listing", "A flat", "--to", "X", "--claim", "20")
        self.r("run", "A flat", "--on", "2026-12-11", "--at", "08:00", "--minutes", "30", "--peak", "yes")
        with open(self.path) as fh:
            data = json.load(fh)
        self.assertEqual(data["listings"]["a-flat"]["claim_min"], 20)
        self.assertTrue(data["runs"][0]["peak"])
        self.assertEqual(data["next_run"], 2)

    def test_missing_required_arg_exit_2(self):
        self.assertEqual(self.r("run", "A flat")[0], 2)


if __name__ == "__main__":
    unittest.main()

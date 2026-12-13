#!/usr/bin/env python3
"""commute-book: what a property ad's commute claim looks like against your own runs.

An ad says "20 minutes to Cyber Hub". You time the drive yourself, at peak and
off peak, on the days you actually went. This keeps those runs and reports, per
listing, the ad's claim against your fastest and slowest run, so you can see
which claims hold and which only hold at 11 pm.

Zero dependencies, Python 3.9+. Data is one JSON file, replaced atomically.
"""
import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from decimal import Decimal, InvalidOperation

DEFAULT_FILE = "commute-book.json"


class BookError(Exception):
    pass


def parse_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise BookError("bad date %r, use YYYY-MM-DD" % text)


def parse_time(text):
    try:
        return datetime.strptime(text, "%H:%M").time()
    except ValueError:
        raise BookError("bad time %r, use HH:MM (24-hour)" % text)


def parse_minutes(text):
    try:
        value = int(text)
    except (TypeError, ValueError):
        raise BookError("bad minutes %r, use a whole number" % text)
    if value < 1:
        raise BookError("minutes must be 1 or more")
    return value


def parse_km(text):
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise BookError("bad distance %r" % text)
    if not value.is_finite() or value < 0:
        raise BookError("distance must be zero or more")
    if value != value.quantize(Decimal("0.01")):
        raise BookError("distance has more than 2 decimals")
    return float(value)


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not s:
        raise BookError("name needs letters or digits")
    return s


def load(path):
    if not os.path.exists(path):
        return {"listings": {}, "runs": [], "next_run": 1}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise BookError("cannot read %s: %s" % (path, exc))
    for key in ("listings", "runs", "next_run"):
        if key not in data:
            raise BookError("%s is not a commute-book file" % path)
    return data


def save(path, data):
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".commute-book-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def find_listing(data, name):
    key = slug(name)
    if key not in data["listings"]:
        raise BookError("no listing %r, add it first" % name)
    return key


def cmd_listing(data, args):
    key = slug(args.name)
    if key in data["listings"]:
        raise BookError("listing %r already exists" % key)
    data["listings"][key] = {
        "name": args.name,
        "landmark": args.to,
        "claim_min": parse_minutes(args.claim),
        "note": args.note or "",
    }
    print("listing %s: %s, ad claims %d min to %s"
          % (key, args.name, data["listings"][key]["claim_min"], args.to))


def cmd_run(data, args):
    key = find_listing(data, args.listing)
    at = parse_time(args.at)
    if args.peak not in ("yes", "no"):
        raise BookError("--peak must be yes or no")
    run_id = "r%d" % data["next_run"]
    data["next_run"] += 1
    data["runs"].append({
        "id": run_id,
        "listing": key,
        "date": parse_date(args.on).isoformat(),
        "at": at.strftime("%H:%M"),
        "peak": args.peak == "yes",
        "minutes": parse_minutes(args.minutes),
        "km": parse_km(args.km) if args.km is not None else None,
    })
    print("run %s for %s: %s %s, %d min%s"
          % (run_id, key, data["runs"][-1]["date"], data["runs"][-1]["at"],
             data["runs"][-1]["minutes"],
             ", %s km" % args.km if args.km is not None else ""))


def speed_text(run):
    if run["km"] is None or run["minutes"] <= 0:
        return ""
    speed = run["km"] / (run["minutes"] / 60.0)
    return ", %.1f km (%.0f km/h)" % (run["km"], speed)


def listing_numbers(data, key, as_of):
    runs = [r for r in data["runs"]
            if r["listing"] == key and parse_date(r["date"]) <= as_of]
    numbers = {
        "runs": runs,
        "count": len(runs),
        "peak": [r for r in runs if r["peak"]],
        "off_peak": [r for r in runs if not r["peak"]],
        "best": None,
        "worst": None,
    }
    if runs:
        numbers["best"] = min(runs, key=lambda r: (r["minutes"], r["date"], r["at"]))
        numbers["worst"] = max(runs, key=lambda r: (r["minutes"], r["date"], r["at"]))
    return numbers


def flags_for(listing, numbers):
    flags = []
    claim = listing["claim_min"]
    if not numbers["runs"]:
        return flags
    best = numbers["best"]["minutes"]
    worst = numbers["worst"]["minutes"]
    if claim < best:
        flags.append("CLAIM OPTIMISTIC: ad says %d min, your fastest run was %d min and the "
                     "slowest %d min" % (claim, best, worst))
    elif claim < worst:
        flags.append("CLAIM HOLDS ONLY OFF PEAK: ad says %d min, your slowest run was %d min"
                     % (claim, worst))
    if not numbers["peak"]:
        flags.append("NOT TIMED AT PEAK: every run you logged was off peak")
    if numbers["count"] == 1:
        flags.append("SINGLE RUN: timed once, so it is not a pattern yet")
    return flags


def cmd_report(data, args):
    as_of = parse_date(args.as_of)
    keys = sorted(data["listings"])
    if args.listing:
        keys = [find_listing(data, args.listing)]
    print("commute-book report as of %s" % as_of.isoformat())
    print("Only what you logged is counted. These are your own timed runs, not a map estimate.")
    if not keys:
        print("no listings yet")
        return
    rows = []
    untimed = []
    for key in keys:
        listing = data["listings"][key]
        numbers = listing_numbers(data, key, as_of)
        if not numbers["runs"]:
            untimed.append((key, listing))
            continue
        rows.append((key, listing, numbers, numbers["worst"]["minutes"] - listing["claim_min"]))
    rows.sort(key=lambda row: (-row[3], row[0]))
    if rows:
        print("")
        print("listings with timed runs, biggest gap against the claim first:")
        for key, listing, numbers, gap in rows:
            print("  %s: ad says %d min to %s" % (key, listing["claim_min"], listing["landmark"]))
            print("    runs: %d (%d peak, %d off peak), fastest %d min, slowest %d min"
                  % (numbers["count"], len(numbers["peak"]), len(numbers["off_peak"]),
                     numbers["best"]["minutes"], numbers["worst"]["minutes"]))
            for item in sorted(numbers["runs"], key=lambda r: (r["date"], r["at"])):
                print("    %s %s %s %s, %d min%s"
                      % (item["id"], item["date"], item["at"],
                         "peak" if item["peak"] else "off peak",
                         item["minutes"], speed_text(item)))
            if listing["note"]:
                print("    note: %s" % listing["note"])
            for flag in flags_for(listing, numbers):
                print("    ! %s" % flag)
    if untimed:
        print("")
        print("no timed run yet:")
        for key, listing in untimed:
            print("  %s: ad says %d min to %s" % (key, listing["claim_min"], listing["landmark"]))


def build_parser():
    p = argparse.ArgumentParser(prog="commute_book.py",
                                description="Check a property ad's commute claim against your own runs.")
    p.add_argument("--file", default=DEFAULT_FILE, help="data file (default %s)" % DEFAULT_FILE)
    sub = p.add_subparsers(dest="command", required=True)

    l = sub.add_parser("listing", help="add a property listing and the commute it claims")
    l.add_argument("name")
    l.add_argument("--to", required=True, help="the landmark the ad gives a time to")
    l.add_argument("--claim", required=True, help="minutes the ad claims")
    l.add_argument("--note")

    r = sub.add_parser("run", help="log a drive you actually timed")
    r.add_argument("listing")
    r.add_argument("--on", required=True, help="date YYYY-MM-DD")
    r.add_argument("--at", required=True, help="time you left HH:MM")
    r.add_argument("--minutes", required=True, help="door-to-door minutes")
    r.add_argument("--peak", required=True, choices=["yes", "no"], help="was this a peak-hour run")
    r.add_argument("--km", help="distance in km, if you noted it")

    rp = sub.add_parser("report", help="compare the claims with your runs")
    rp.add_argument("listing", nargs="?")
    rp.add_argument("--as-of", required=True, help="date YYYY-MM-DD")
    return p


HANDLERS = {
    "listing": cmd_listing,
    "run": cmd_run,
    "report": cmd_report,
}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        data = load(args.file)
        HANDLERS[args.command](data, args)
        if args.command in ("listing", "run"):
            save(args.file, data)
    except BookError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

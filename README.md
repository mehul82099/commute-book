# commute-book

A property ad says "20 minutes to Cyber Hub". Twenty minutes from where, at
what hour, on which day? This keeps the claim and the drives you actually
timed, and reports, per listing, the claim against your fastest and slowest
run. A claim that only holds at 11 pm shows up as a flag instead of a
surprise after you move in.

Zero dependencies. Python 3.9+. Single file. Data lives in one JSON store
written with atomic replace.

## The itch

Razorpay's [Fix My Itch](https://razorpay.com/m/fix-my-itch/) initiative
lists (Real Estate category, itch score 85.5, verified on the live page on
2026-12-13):

> How do property ads lie about commute times?

That list is AI-curated from crowdsourced problems; inclusion is not proof of
market demand. This repo is one small take on one entry. It does not call a
maps API, know traffic, or judge an ad's honesty. It gives a house hunter one
place to write down the claim and their own timed runs, and it does the
comparison arithmetic.

## What exists already

A dated look at the landscape (2026-12-12): commute information for house
hunting is a product category. A web search that day surfaced commute
features and calculators on property sites and products: HomeHelper
("commute clarity for every home search"), Home Yahan's commute intelligence,
DesiAcres' commute finder for Bangalore, a drive-time view on Mumbai Property
Exchange, Flatscanner, Sachi, Housdy, and TravelTime's property portal API for
commute search. By their titles and descriptions these estimate travel time
from map and traffic data, or rank listings by it. None of them was installed
or tested for this note, so this repo does not compare features. It makes no
uniqueness claim. It differs only in scope, as far as their descriptions go:
free, offline, one file, no account, no map data, and it records the times you
measured yourself against what the ad said, including peak and off-peak runs.

## Install

Python 3.9 or newer. No dependencies, nothing to install:

```
curl -O https://raw.githubusercontent.com/mehul82099/commute-book/main/commute_book.py
python3 commute_book.py --help
```

## Commands

Use `--file PATH` before the command to pick the store (default
`commute-book.json` in the current folder). The store is created by the first
command that writes.

| Command | What it does |
|---|---|
| `listing NAME --to LANDMARK --claim MIN [--note T]` | add a listing and the commute the ad claims; the id is the name in lowercase with dashes |
| `run LISTING --on D --at HH:MM --minutes N --peak yes\|no [--km K]` | log a drive you timed; prints `r1`, `r2`, ... |
| `report [LISTING] --as-of D` | compare claims with runs; read-only |

Rules, all explicit:

- A run is your own door-to-door minutes, with the date and the time you left.
  Peak or off peak is what you say it was; the tool does not guess from the
  clock.
- Per listing: runs counted, how many were peak and off peak, the fastest and
  slowest run, and every run listed with its date, time and (if you gave the
  distance) the average speed in km/h.
- CLAIM OPTIMISTIC: the ad's minutes are below your fastest run.
- CLAIM HOLDS ONLY OFF PEAK: the ad's minutes are at or above your fastest run
  but below your slowest.
- NOT TIMED AT PEAK: every run you logged for that listing was off peak.
- SINGLE RUN: only one run logged, so it is not a pattern yet.
- Listings are ordered by the gap between the slowest run and the claim, so
  the biggest gaps come first. Listings with no run are listed separately.
- Runs dated after `--as-of` are left out. The tool never reads the clock.

## A run

Quoted arguments are shown as typed in a shell; the output is verbatim from a
real run (error text goes to stderr and is shown after the command).

```
$ python3 commute_book.py listing "Green Park 3BHK" --to "Cyber Hub" --claim 20 --note "broker's WhatsApp"
listing green-park-3bhk: Green Park 3BHK, ad claims 20 min to Cyber Hub
$ python3 commute_book.py run "Green Park 3BHK" --on 2026-12-10 --at 23:00 --minutes 22 --peak no --km 14.2
run r1 for green-park-3bhk: 2026-12-10 23:00, 22 min, 14.2 km
$ python3 commute_book.py run "Green Park 3BHK" --on 2026-12-11 --at 08:15 --minutes 47 --peak yes --km 14.2
run r2 for green-park-3bhk: 2026-12-11 08:15, 47 min, 14.2 km
$ python3 commute_book.py run "Green Park 3BHK" --on 2026-12-12 --at 18:40 --minutes 55 --peak yes
run r3 for green-park-3bhk: 2026-12-12 18:40, 55 min
$ python3 commute_book.py listing "Sector 62 flat" --to "Sector 62 metro" --claim 10
listing sector-62-flat: Sector 62 flat, ad claims 10 min to Sector 62 metro
$ python3 commute_book.py run "Sector 62 flat" --on 2026-12-11 --at 09:00 --minutes 26 --peak yes --km 9.5
run r4 for sector-62-flat: 2026-12-11 09:00, 26 min, 9.5 km
$ python3 commute_book.py listing "Sohna Road flat" --to "Cyber Hub" --claim 35
listing sohna-road-flat: Sohna Road flat, ad claims 35 min to Cyber Hub
$ python3 commute_book.py run "Sohna Road flat" --on 2026-12-11 --at 21:30 --minutes 33 --peak no
run r5 for sohna-road-flat: 2026-12-11 21:30, 33 min
$ python3 commute_book.py report --as-of 2026-12-13
commute-book report as of 2026-12-13
Only what you logged is counted. These are your own timed runs, not a map estimate.

listings with timed runs, biggest gap against the claim first:
  green-park-3bhk: ad says 20 min to Cyber Hub
    runs: 3 (2 peak, 1 off peak), fastest 22 min, slowest 55 min
    r1 2026-12-10 23:00 off peak, 22 min, 14.2 km (39 km/h)
    r2 2026-12-11 08:15 peak, 47 min, 14.2 km (18 km/h)
    r3 2026-12-12 18:40 peak, 55 min
    note: broker's WhatsApp
    ! CLAIM OPTIMISTIC: ad says 20 min, your fastest run was 22 min and the slowest 55 min
  sector-62-flat: ad says 10 min to Sector 62 metro
    runs: 1 (1 peak, 0 off peak), fastest 26 min, slowest 26 min
    r4 2026-12-11 09:00 peak, 26 min, 9.5 km (22 km/h)
    ! CLAIM OPTIMISTIC: ad says 10 min, your fastest run was 26 min and the slowest 26 min
    ! SINGLE RUN: timed once, so it is not a pattern yet
  sohna-road-flat: ad says 35 min to Cyber Hub
    runs: 1 (0 peak, 1 off peak), fastest 33 min, slowest 33 min
    r5 2026-12-11 21:30 off peak, 33 min
    ! NOT TIMED AT PEAK: every run you logged was off peak
    ! SINGLE RUN: timed once, so it is not a pattern yet
$ python3 commute_book.py run "Ghost flat" --on 2026-12-13 --at 09:00 --minutes 20 --peak yes
error: no listing 'Ghost flat', add it first
```

The last command exits with code 2.

## Limits

- It records what you type. It does not fetch traffic, map a route, or know
  whether the ad's landmark is the one you care about.
- Your run is one drive on one day. Traffic, roadworks and school holidays
  change it; the tool reports what you logged, nothing more.
- Peak and off peak are your labels, not measured congestion.
- Average speed is simple distance over time. It says nothing about the route.
- Minutes are whole numbers. Distances are km with up to 2 decimals.
- Single user, one local file. No sync, no backups, no encryption. Listing
  names, notes and times are stored in plain text in the JSON file.
- Durability is limited to this: the store is written to a temp file and
  swapped in with an atomic replace, so a failed write leaves the old store
  in place. This is tested. Nothing more is claimed.

## Tests

```
python -m unittest -v
```

26 tests, standard library only, no clock or timezone dependence. CI runs on
ubuntu-24.04 and windows-latest with Python 3.9 and 3.13.

## License

MIT. See LICENSE.

"""Read the city's lift list and its violations, and turn them into one row per lift and test year."""

import csv
import math
from collections import defaultdict

TYPES = ("Elevator", "Accessibility Lift", "Escalator", "Dumbwaiter")
BOROUGHS = ("Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island")
LAG = 2  # on 1 January the newest finished year of violations is two test years back
STEADY = 50  # a neighbourhood's own rate counts fully only with many more lifts than this
NO_BUILDING = {"", "1000000", "2000000", "3000000", "4000000", "5000000"}  # placeholders in the city's data
DEVICE_COLUMNS = {"device_number", "device_type", "device_status", "status_date", "bin", "borough", "ntaname"}
VIOLATION_COLUMNS = {"device_number", "violation_type", "cycle_end_date"}

NAMES = (
    "missed_last", "missed_before", "missed_both", "missed_third", "open_defect_last", "open_defect_before",
    "others_missed_last", "others_missed_before", "others_open_defect", "only_lift", "log_lifts_in_building", "area_rate",
    "is_accessibility_lift", "is_escalator", "is_dumbwaiter", "in_brooklyn", "in_queens", "in_bronx", "in_staten_island",
)  # fmt: skip


def rows(path, needed):
    with open(path, newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        lost = needed - set(r.fieldnames or [])
        if lost:
            raise ValueError(f"{path} needs the columns {', '.join(sorted(lost))}")
        yield from r


def year(text):
    return int(text[:4]) if text[:4].isdigit() else 0


def read_devices(path):
    """{device number: row}. A number listed twice keeps its last row."""
    return {r["device_number"]: r for r in rows(path, DEVICE_COLUMNS) if r["device_number"]}


def read_violations(path):
    """(missed, defects): the test years in which each lift had no yearly test filed, or no proof of repair filed."""
    missed, defects = defaultdict(set), defaultdict(set)
    for r in rows(path, VIOLATION_COLUMNS):
        kind, when = r["violation_type"], year(r["cycle_end_date"])
        if not when:
            continue
        if kind.startswith("FTF-VT-CAT1-"):
            missed[r["device_number"]].add(when)
        elif kind.startswith("FTC-VT-CAT1-"):
            defects[r["device_number"]].add(when)
    return missed, defects


def in_use(device, history, target):
    """Was this lift in use at the start of the target year, as far as today's list can tell?"""
    if device["device_type"] not in TYPES:
        return False
    since = year(device["status_date"])
    known = any(y <= target - LAG for y in history)
    if device["device_status"] == "Active":
        return 0 < since < target or known
    return known and since >= target and device["device_status"] != "Work in Progress"


def table(devices, missed, defects, target):
    """[(device number, building, features)] for the test year `target`, from test years up to target - 2 only."""
    none = frozenset()
    cut = target - LAG
    lifts = [d for k, d in devices.items() if in_use(d, missed.get(k, none) | defects.get(k, none), target)]
    building, area = defaultdict(list), defaultdict(list)
    for d in lifts:
        k = d["device_number"]
        building[d["bin"]].append(k)
        area[d["ntaname"]].append(cut in missed.get(k, none))
    overall = sum(map(sum, area.values())) / max(1, len(lifts))
    counts = {b: (len(v), sum(cut in missed.get(k, none) for k in v), sum(cut - 1 in missed.get(k, none) for k in v),
                  sum(cut in defects.get(k, none) for k in v)) for b, v in building.items()}  # fmt: skip
    rate = {a: (sum(v) + STEADY * overall) / (len(v) + STEADY) for a, v in area.items()}
    out = []
    for d in lifts:
        k = d["device_number"]
        m, f = missed.get(k, none), defects.get(k, none)
        a, b, c, e, g = cut in m, cut - 1 in m, cut - 2 in m, cut in f, cut - 1 in f
        n, ma, mb, fa = (1, a, b, e) if d["bin"] in NO_BUILDING else counts[d["bin"]]
        o = max(1, n - 1)
        x = [a, b, a and b, c, e, g, (ma - a) / o, (mb - b) / o, (fa - e) / o, n == 1, math.log(n), rate[d["ntaname"]]]
        x += [d["device_type"] == t for t in TYPES[1:]] + [d["borough"] == t for t in BOROUGHS[1:]]
        out.append((k, d["bin"], [float(v) for v in x]))
    return out

"""Rank lifts by the risk that their yearly safety test is not filed."""

import argparse
import csv
import sys
import time
from pathlib import Path

from . import __version__


def main(argv=None):
    parser = argparse.ArgumentParser(prog="liftdue", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("demo", help="show the recorded test results and rank made-up buildings, offline")
    p.add_argument("--out", default="demo/index.html")
    p = sub.add_parser("rank", help="rank real lifts from the city's two files, as CSV")
    p.add_argument("--devices", required=True)
    p.add_argument("--violations", required=True)
    p.add_argument("--year", type=int, required=True, help="the test year to look ahead to")
    p.add_argument("--building", action="append", default=[], help="only this building number (BIN); repeat for more")
    p.add_argument("--top", type=int, default=50, help="how many lifts to list")
    p = sub.add_parser("train", help="fit and test again, needs numpy")
    p.add_argument("--devices", required=True)
    p.add_argument("--violations", required=True)
    p.add_argument("--out", default="data/model", help="where to write model.json and results.json")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            from . import demo

            start = time.time()
            print(demo.run(args.out))
            print(f"wrote {args.out} in {time.time() - start:.1f}s")
        elif args.command == "rank":
            rank(args)
        else:
            from .train import run

            r = run(args.devices, args.violations, args.out)["all"]
            print(f"top 5%: {r['top']:.1%} missed, simple rule {r['simple_top']:.1%}. Wrote {Path(args.out)}")
    except ImportError as e:
        print(f"liftdue: training needs numpy ({e}). Run it with uv, which installs it", file=sys.stderr)
        return 2
    except (ValueError, OSError) as e:
        print(f"liftdue: {e}", file=sys.stderr)
        return 2
    return 0


def rank(args):
    from .model import load, reasons, risk
    from .records import LAG, read_devices, read_violations, table

    if args.top < 1:
        raise ValueError("--top must be at least 1")
    missed, defects = read_violations(args.violations)
    known = max((y for v in missed.values() for y in v), default=0)
    if args.year - LAG > known:
        raise ValueError(f"violations are only known up to test year {known}, so {known + LAG} is the last year that can be ranked")
    if args.year - LAG < min((y for v in missed.values() for y in v), default=0):
        raise ValueError("the violations file does not go back far enough for that year")
    model, wanted = load(), set(args.building)
    lifts = [t for t in table(read_devices(args.devices), missed, defects, args.year) if not wanted or t[1] in wanted]
    if not lifts:
        raise ValueError("no lift in use matches")
    lifts.sort(key=lambda t: (-risk(model, t[2]), t[0]))
    w = csv.writer(sys.stdout)
    w.writerow(["rank", "device_number", "building", "risk", "reasons"])
    for i, (device, building, x) in enumerate(lifts[: args.top], 1):
        w.writerow([i, device, building, round(risk(model, x), 3), "; ".join(reasons(model, x))])

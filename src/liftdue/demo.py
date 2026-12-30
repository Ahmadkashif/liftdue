"""Show the recorded test results and rank the lifts of made-up buildings, offline."""

import json
from pathlib import Path

from .model import DATA, WORDS, load, reasons, risk
from .records import NAMES, table

YEAR = 2027
# Made-up buildings. (name, borough, [(lift, type, missed years, years with an unproven repair)])
PLACES = [
    ("Alder House", "Brooklyn", [("A1", "Elevator", (2025, 2024), ()), ("A2", "Elevator", (), (2025,))]),
    ("Birch Clinic", "Queens", [("B1", "Accessibility Lift", (), ())]),
    ("Cedar Offices", "Manhattan", [(f"C{i}", "Elevator", (), ()) for i in range(1, 7)]),
    ("Dogwood Diner", "Bronx", [("D1", "Dumbwaiter", (2024,), ())]),
    ("Elm Court", "Brooklyn", [("E1", "Elevator", (), (2025, 2024)), ("E2", "Elevator", (2025,), ()), ("E3", "Elevator", (), ())]),
    ("Fir Station", "Manhattan", [("F1", "Escalator", (), (2025,)), ("F2", "Escalator", (), ()), ("F3", "Elevator", (), ())]),
]


def example():
    model = load()
    devices, missed, defects, names = {}, {}, {}, {}
    for i, (name, borough, lifts) in enumerate(PLACES):
        names[f"x{i}"] = name
        for lift, kind, m, f in lifts:
            devices[lift] = {"device_number": lift, "device_type": kind, "device_status": "Active", "status_date": "2015-01-01",
                             "bin": f"x{i}", "borough": borough, "ntaname": "made up"}  # fmt: skip
            missed[lift], defects[lift] = set(m), set(f)
    out = []
    for lift, building, x in table(devices, missed, defects, YEAR):
        x[NAMES.index("area_rate")] = model["average"]["area_rate"]  # a made-up street has no real neighbourhood
        out.append({"lift": lift, "building": names[building], "type": devices[lift]["device_type"], "x": x,
                    "risk": risk(model, x), "why": reasons(model, x)})  # fmt: skip
    return sorted(out, key=lambda r: (-r["risk"], r["lift"])), model


def run(out="demo/index.html"):
    r = json.loads((DATA / "results.json").read_text())
    lifts, model = example()
    data = {"r": r, "lifts": lifts, "m": model, "names": NAMES, "words": WORDS, "year": YEAR}
    page = (DATA / "page.html").read_text().replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/"))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return summary(r, lifts)


def summary(r, lifts):
    lines = [
        "Recorded results of the held-out test (not recomputed here).",
        f"Test year {r['held_out']}, ranked with what was known on 1 January {r['held_out']}. Share that missed the filing:", "",
        f"{'':<26}{'lifts':>8}{'all':>8}{'top 5%, liftdue':>18}{'top 5%, simple rule':>21}",
    ]  # fmt: skip
    for name, key in (("every lift", "all"), ("lifts with no known miss", "clean")):
        s = r[key]
        lines.append(f"{name:<26}{s['lifts']:>8,}{s['rate']:>8.1%}{s['top']:>18.1%}{s['simple_top']:>21.1%}")
    lines += ["", "Scored now: lifts in six made-up buildings, riskiest first."]
    for t in lifts[:5]:
        lines.append(f"  {t['lift']}  {t['building']:<15}{t['risk']:>5.0%}  {'; '.join(t['why'][:2])}")
    return "\n".join(lines)

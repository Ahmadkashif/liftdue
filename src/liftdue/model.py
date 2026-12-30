"""Score a lift with the stored weights, and say what pushed the score up."""

import json
import math
from pathlib import Path

from .records import NAMES

DATA = Path(__file__).parent / "data"
WORDS = {
    "missed_last": "missed its yearly test filing in the last known year",
    "missed_before": "missed it the year before that",
    "missed_third": "missed it three known years ago",
    "open_defect_last": "had a defect with no repair proof on file",
    "open_defect_before": "had an unproven repair the year before",
    "others_missed_last": "other lifts in the building missed theirs",
    "others_missed_before": "other lifts in the building missed theirs the year before",
    "others_open_defect": "other lifts in the building had unproven repairs",
    "only_lift": "the only lift in its building",
    "area_rate": "many missed filings in the area",
    "is_accessibility_lift": "accessibility lifts miss more often",
    "is_escalator": "escalators miss more often",
    "is_dumbwaiter": "dumbwaiters miss more often",
}


def load(path=DATA / "model.json"):
    model = json.loads(Path(path).read_text())
    if tuple(model["weights"]) != NAMES:
        raise ValueError("the stored weights don't match this version of the features")
    return model


def risk(model, x):
    z = model["start"] + sum(w * v for w, v in zip(model["weights"].values(), x, strict=True))
    return 1 / (1 + math.exp(-z))


def reasons(model, x, most=3):
    """The features that raise this lift's score most against the average lift."""
    push = [(w * (v - a), n) for (n, w), v, a in zip(model["weights"].items(), x, model["average"].values(), strict=True)]
    return [WORDS[n] for p, n in sorted(push, reverse=True) if p > 0.1 and n in WORDS][:most]

"""Fit on test years whose violations were out by 1 January of the held-out year, then score that year."""

import json
from pathlib import Path

import numpy as np

from . import records

FIT, TUNE = (2021, 2022), 2023
HELD_OUT = 2025
FINAL_FIT = (2021, 2022, 2023)  # violations for 2023 came out in 2024. Those for 2024 came out only in August 2025
PENALTIES = (1.0, 10.0, 100.0, 1000.0)
TOP = 0.05
ROUNDS = 300


def fit(x, y, penalty):
    """Logistic regression with a squared penalty on scaled weights. Returns (start, weights) on the raw scale."""
    mean, sd = x.mean(0), np.maximum(x.std(0), 1e-9)
    z = np.column_stack([np.ones(len(x)), (x - mean) / sd])
    w = np.zeros(z.shape[1])
    pull = np.full(len(w), penalty)
    pull[0] = 0
    for _ in range(50):
        p = 1 / (1 + np.exp(-z @ w))
        step = np.linalg.solve((z * (p * (1 - p))[:, None]).T @ z + np.diag(pull + 1e-9), z.T @ (y - p) - pull * w)
        w += step
        if abs(step).max() < 1e-8:
            break
    raw = w[1:] / sd
    return w[0] - raw @ mean, raw


def predict(m, x):
    return 1 / (1 + np.exp(-(m[0] + x @ m[1])))


def auc(y, s):
    order = np.argsort(s, kind="stable")
    v = s[order]
    first, last = np.searchsorted(v, v, "left"), np.searchsorted(v, v, "right")
    rank = np.empty(len(s))
    rank[order] = (first + last + 1) / 2
    n = y.sum()
    return float((rank[y == 1].sum() - n * (n + 1) / 2) / (n * (len(y) - n)))


def top_rate(y, s, share=TOP):
    """Share of misses among the top-scored lifts. Lifts tied at the cut count in part, so order in the file can't help."""
    k = max(1, int(len(y) * share))
    cut = np.sort(s)[::-1][k - 1]
    above, tied = s > cut, s == cut
    return float((y[above].sum() + (k - above.sum()) * y[tied].mean()) / k)


def weighted(y, s, share=TOP):
    """A function giving (auc, top_rate) for whole-number weights per lift. It sorts once, so resampling is quick."""
    order = np.argsort(-s, kind="stable")
    y, s = y[order], s[order]
    start = np.flatnonzero(np.r_[True, s[1:] != s[:-1]])  # ties share a group

    def score(w):
        w = w[order]
        hit = np.add.reduceat(w * y, start).astype(float)
        size = np.add.reduceat(w, start).astype(float)
        miss, total = size - hit, size.sum()
        below = miss.sum() - np.cumsum(miss)
        k, seen, hits = max(1, int(total * share)), np.cumsum(size), np.cumsum(hit)
        i = np.searchsorted(seen, k)
        before = (seen[i - 1], hits[i - 1]) if i else (0.0, 0.0)
        return (hit * (below + miss / 2)).sum() / (hit.sum() * miss.sum()), (before[1] + (k - before[0]) * hit[i] / size[i]) / k

    return score


def simple(x):
    """What a manager can do by hand: sort by the lift's own past misses, newest first, then its building's."""
    c = {n: x[:, i] for i, n in enumerate(records.NAMES)}
    return 4 * c["missed_last"] + 2 * c["missed_before"] + c["others_missed_last"]


def clean(x):
    return (x[:, 0] + x[:, 1] + x[:, 3]) == 0


def compare(y, s, base, building, seed=36):
    """Model and simple rule on the same lifts, with 95% intervals of the gain from resampling whole buildings."""
    out = {"lifts": len(y), "missed": int(y.sum()), "rate": float(y.mean()),
           "auc": auc(y, s), "simple_auc": auc(y, base), "top": top_rate(y, s), "simple_top": top_rate(y, base)}  # fmt: skip
    ids, inv = np.unique(building, return_inverse=True)
    ours, theirs = weighted(y, s), weighted(y, base)
    rng, a, t = np.random.default_rng(seed), [], []
    for _ in range(ROUNDS):
        w = np.bincount(rng.integers(len(ids), size=len(ids)), minlength=len(ids))[inv]
        m, b = ours(w), theirs(w)
        a.append(m[0] - b[0])
        t.append(m[1] - b[1])
    out["auc_gain_95"] = np.quantile(a, [0.025, 0.975]).tolist()
    out["top_gain_95"] = np.quantile(t, [0.025, 0.975]).tolist()
    return out


def bands(y, s, n=10):
    order = np.argsort(s, kind="stable")
    return [{"said": float(s[g].mean()), "missed": float(y[g].mean()), "lifts": len(g)} for g in np.array_split(order, n)]


def run(devices, violations, out):
    d, (missed, defects) = records.read_devices(devices), records.read_violations(violations)
    data = {}
    for year in sorted({*FIT, TUNE, *FINAL_FIT, HELD_OUT}):
        t = records.table(d, missed, defects, year)
        data[year] = (np.array([r[2] for r in t]), np.array([year in missed.get(r[0], ()) for r in t], int),
                      np.array([r[1] if r[1] not in records.NO_BUILDING else r[0] for r in t]))  # fmt: skip
    join = lambda years: (np.vstack([data[y][0] for y in years]), np.hstack([data[y][1] for y in years]))  # noqa: E731
    loss = lambda y, p: float(-np.mean(np.where(y == 1, np.log(p), np.log(1 - p))))  # noqa: E731
    tried = {p: loss(data[TUNE][1], predict(fit(*join(FIT), p), data[TUNE][0])) for p in PENALTIES}
    penalty = min(tried, key=tried.get)
    m = fit(*join(FINAL_FIT), penalty)
    x, y, building = data[HELD_OUT]
    s, base, ok = predict(m, x), simple(x), clean(x)
    past = join(FINAL_FIT)
    by_last = [past[1][past[0][:, 0] == v].mean() for v in (0, 1)]
    results = {
        "held_out": HELD_OUT, "fit": list(FINAL_FIT), "penalty": penalty, "tuning": {str(k): v for k, v in tried.items()},
        "all": compare(y, s, base, building), "clean": compare(y[ok], s[ok], base[ok], building[ok]),
        "said": float(s.mean()), "brier": float(((s - y) ** 2).mean()),
        "simple_brier": float(((np.where(x[:, 0] == 1, by_last[1], by_last[0]) - y) ** 2).mean()),
        "bands": bands(y, s),
        "years": {str(k): {"lifts": len(v[1]), "rate": float(v[1].mean())} for k, v in data.items()},
        "outside": sum(HELD_OUT in v for v in missed.values()) - int(y.sum()),
    }  # fmt: skip
    model = {"weights": dict(zip(records.NAMES, m[1].tolist(), strict=True)), "start": float(m[0]),
             "average": dict(zip(records.NAMES, past[0].mean(0).tolist(), strict=True)), "fit": list(FINAL_FIT)}  # fmt: skip
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "model.json").write_text(json.dumps(model, indent=1) + "\n")
    (out / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    return results

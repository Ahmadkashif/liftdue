"""All lifts and buildings here are invented."""

import csv
import io
import json
import os
import re

import numpy as np
import pytest

from liftdue import demo, train
from liftdue.cli import main
from liftdue.model import DATA, load, reasons, risk
from liftdue.records import NAMES, in_use, read_devices, read_violations, table

I = {n: i for i, n in enumerate(NAMES)}  # noqa: E741


def device(k, bin_="1000001", kind="Elevator", status="Active", since="2015-01-01", borough="Manhattan", area="A"):
    return {"device_number": k, "device_type": kind, "device_status": status, "status_date": since, "bin": bin_, "borough": borough, "ntaname": area}


def rows(devices, missed, defects=None, year=2025):
    return {k: x for k, _, x in table({d["device_number"]: d for d in devices}, missed, defects or {}, year)}


def test_features_come_from_two_or_more_years_back():
    ds = [device("a"), device("b")]
    x = rows(ds, {"a": {2023, 2022}, "b": {2024, 2025}}, {"b": {2023}})
    assert [x["a"][I[n]] for n in ("missed_last", "missed_before", "missed_both", "missed_third")] == [1, 1, 1, 0]
    assert x["b"][I["missed_last"]] == 0 and x["b"][I["open_defect_last"]] == 1
    # What happened in 2024 and 2025 was not public on 1 January 2025, so it can't change anything.
    assert x == rows(ds, {"a": {2023, 2022, 2024, 2025}}, {"b": {2023, 2024}})


def test_building_features_leave_the_lift_itself_out():
    x = rows([device("a"), device("b"), device("c"), device("d", "1000002")], {"a": {2023}, "b": {2023}})
    assert x["a"][I["others_missed_last"]] == 0.5 and x["c"][I["others_missed_last"]] == 1
    assert x["d"][I["only_lift"]] == 1 and x["a"][I["only_lift"]] == 0


def test_placeholder_building_numbers_are_not_one_building():
    x = rows([device("a", "1000000"), device("b", "1000000")], {"a": {2023}})
    assert x["b"][I["others_missed_last"]] == 0 and x["b"][I["only_lift"]] == 1


def test_who_counts_as_in_use():
    assert in_use(device("a"), set(), 2025) and not in_use(device("a", since="2025-03-01"), set(), 2025)
    assert in_use(device("a", since="2025-03-01"), {2022}, 2025)  # new status, but it was already on record
    assert in_use(device("a", status="Removed", since="2026-02-01"), {2022}, 2025)
    assert not in_use(device("a", status="Removed", since="2024-02-01"), {2022}, 2025)
    assert not in_use(device("a", kind="Personnel Hoist"), {2022}, 2025) and not in_use(device("a", since=""), set(), 2025)


def test_fit_finds_a_known_pattern():
    rng = np.random.default_rng(1)
    x = rng.normal(size=(20000, 2)) * [1, 5]
    y = (rng.random(20000) < 1 / (1 + np.exp(-(-1 + x @ [0.8, -0.2])))).astype(int)
    start, w = train.fit(x, y, 1.0)
    assert start == pytest.approx(-1, abs=0.08) and w == pytest.approx([0.8, -0.2], abs=0.06)


def test_scores_with_ties_do_not_depend_on_file_order():
    y, s = np.array([1, 0, 0, 0] * 10), np.zeros(40)
    assert train.top_rate(y, s) == pytest.approx(0.25) and train.auc(y, s) == pytest.approx(0.5)
    assert train.auc(y, y.astype(float)) == 1 and train.top_rate(y, y.astype(float)) == 1


def test_quick_scores_match_the_plain_ones():
    rng = np.random.default_rng(3)
    y, s, w = rng.integers(0, 2, 500), rng.integers(0, 40, 500) / 40, rng.integers(0, 4, 500)
    assert train.weighted(y, s)(np.ones(500, int)) == pytest.approx((train.auc(y, s), train.top_rate(y, s)))
    yy, ss = np.repeat(y, w), np.repeat(s, w)
    assert train.weighted(y, s)(w) == pytest.approx((train.auc(yy, ss), train.top_rate(yy, ss)))


def test_reasons_match_the_record():
    m = load()
    x = rows([device("a"), device("b"), device("c")], {"a": {2023}})
    assert risk(m, x["a"]) > 3 * risk(m, x["b"])
    assert reasons(m, x["a"])[0].startswith("missed its yearly test") and "missed its yearly test filing in the last known year" not in reasons(m, x["b"])


@pytest.fixture
def files(tmp_path):
    d, v = tmp_path / "d.csv", tmp_path / "v.csv"
    ds = [device("a"), device("b"), device("c", "1000002")]
    with open(d, "w", newline="") as f:
        w = csv.DictWriter(f, ds[0])
        w.writeheader()
        w.writerows(ds)
    v.write_text("device_number,violation_type,cycle_end_date\na,FTF-VT-CAT1-CO,2023-12-31\nb,FTC-VT-CAT1-CO,2022-12-31\n"
                 "b,FTF-VT-PER-CO,2023-12-31\nc,FTF-VT-CAT1-NJ,2024-12-31\nb,FTF-VT-CAT1-CO,\n")  # fmt: skip
    return str(d), str(v)


def test_files_are_read_by_kind_of_violation(files):
    missed, defects = read_violations(files[1])
    assert missed["a"] == {2023} and missed["c"] == {2024} and 2023 not in missed["b"] and defects["b"] == {2022}
    assert len(read_devices(files[0])) == 3


def rank(files, *extra):
    return main(["rank", "--devices", files[0], "--violations", files[1], *extra])


def test_rank_command(files, capsys):
    assert rank(files, "--year", "2025") == 0
    got = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert got[0]["device_number"] == "a" and [r["rank"] for r in got] == ["1", "2", "3"]
    assert [float(r["risk"]) for r in got] == sorted((float(r["risk"]) for r in got), reverse=True)
    assert rank(files, "--year", "2025", "--building", "1000002") == 0
    assert len(capsys.readouterr().out.splitlines()) == 2


@pytest.mark.parametrize("extra, message", [
    (["--year", "2027"], "2026 is the last year"), (["--year", "1990"], "far enough"), (["--year", "2025", "--building", "9"], "no lift"),
    (["--year", "2025", "--top", "0"], "at least 1")])  # fmt: skip
def test_bad_requests_are_explained(files, extra, message, capsys):
    assert rank(files, *extra) == 2
    assert message in capsys.readouterr().err


def test_bad_files_are_explained(files, capsys):
    assert rank((files[1], files[1]), "--year", "2025") == 2 and rank(("gone.csv", files[1]), "--year", "2025") == 2
    err = capsys.readouterr().err
    assert "needs the columns" in err and "gone.csv" in err


def test_demo_is_self_contained_and_labelled(tmp_path):
    text = demo.run(tmp_path / "p.html")
    page = (tmp_path / "p.html").read_text()
    assert not re.search(r"""(src|href)=|https?://|@import|url\(""", page)
    assert "Recorded results" in text and "made-up" in text and "made-up buildings" in page and "NYC Open Data" in page


def test_no_lift_records_are_shipped():
    assert sorted(p.name for p in DATA.iterdir()) == ["model.json", "page.html", "results.json"]


@pytest.mark.skipif("LIFTDUE_DATA" not in os.environ, reason="set LIFTDUE_DATA to the folder with devices.csv and violations.csv")
def test_published_results_repeat_on_the_real_files(tmp_path):
    folder = os.environ["LIFTDUE_DATA"]
    got = train.run(f"{folder}/devices.csv", f"{folder}/violations.csv", tmp_path)
    want = json.loads((DATA / "results.json").read_text())
    for part in ("all", "clean"):
        for key, value in want[part].items():
            assert got[part][key] == pytest.approx(value, abs=1e-6), key

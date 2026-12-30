import json
import re

import pytest

from line_balancing import (
    ROOT, TAKT_TIMES, load_tasks, longest_task_first, optimise, station_loads,
)

HOURS, PREDS = load_tasks(ROOT / "data" / "tasks.csv")


@pytest.mark.parametrize("takt", TAKT_TIMES)
@pytest.mark.parametrize("method", [longest_task_first, optimise])
def test_plan_is_valid(method, takt):
    plan = method(HOURS, PREDS, takt)
    assert set(plan) == set(HOURS)
    assert max(station_loads(plan, HOURS)) <= takt
    assert all(plan[p] <= plan[t] for t in HOURS for p in PREDS[t])


@pytest.mark.parametrize("takt", TAKT_TIMES)
def test_optimum_is_never_worse_than_rule(takt):
    rule = longest_task_first(HOURS, PREDS, takt)
    best = optimise(HOURS, PREDS, takt)
    assert max(best.values()) <= max(rule.values())


def test_web_page_shows_the_exported_plans():
    exported = json.loads((ROOT / "results" / "station_plans.json").read_text("utf-8"))
    page = (ROOT / "index.html").read_text("utf-8")
    block = re.search(r'id="plan-data">(.*?)</script>', page, re.DOTALL)[1]
    assert json.loads(block) == exported
    assert [p["takt"] for p in exported["plans"]] == TAKT_TIMES
    assert {t: v["hours"] for t, v in exported["tasks"].items()} == HOURS
    for entry in exported["plans"]:
        for method in ("rule", "optimised"):
            plan = {t: s for s, tasks in enumerate(entry[method], 1) for t in tasks}
            assert sorted(sum(entry[method], [])) == sorted(HOURS)
            assert max(station_loads(plan, HOURS)) <= entry["takt"]
            assert all(plan[p] <= plan[t] for t in HOURS for p in PREDS[t])


def test_small_case_with_known_answer():
    # 5+5 and 4+6 fill two stations exactly.
    hours = {"A": 5, "B": 5, "C": 4, "D": 6}
    preds = {"A": [], "B": ["A"], "C": ["B"], "D": ["C"]}
    assert station_loads(optimise(hours, preds, 10), hours) == [10, 10]


def test_takt_shorter_than_longest_task_is_rejected():
    with pytest.raises(ValueError):
        optimise(HOURS, PREDS, max(HOURS.values()) - 1)

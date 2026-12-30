"""Assembly line balancing for a simplified, synthetic aircraft assembly line.

Assign every task to a station so that
  * no station has more work than the takt time (hours available per aircraft),
  * no task is placed before the tasks it depends on,
  * as few stations as possible are used.
"""

import json
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from ortools.sat.python import cp_model

ROOT = Path(__file__).parent
BASE_TAKT = 32
TAKT_TIMES = [40, 36, 32, 28, 24, 20, 18, 16]

BLUE, ORANGE, INK, GREY = "#257de0", "#f47230", "#191919", "#666666"


def load_tasks(path):
    """Return ({task: hours}, {task: [predecessors]})."""
    table = pd.read_csv(path, keep_default_na=False)
    hours = {row.task: int(row.hours) for row in table.itertuples()}
    preds = {
        row.task: row.predecessors.split(";") if row.predecessors else []
        for row in table.itertuples()
    }
    return hours, preds


def check_takt(hours, takt):
    if max(hours.values()) > takt:
        raise ValueError("Takt time is shorter than the longest task.")


def longest_task_first(hours, preds, takt):
    """Simple rule: fill one station at a time with the longest task that fits."""
    check_takt(hours, takt)
    plan, station, used = {}, 1, 0
    while len(plan) < len(hours):
        ready = [
            t for t in hours
            if t not in plan
            and all(p in plan for p in preds[t])
            and used + hours[t] <= takt
        ]
        if ready:
            task = max(ready, key=hours.get)
            plan[task] = station
            used += hours[task]
        else:
            if used == 0:
                raise ValueError("The task dependencies contain a cycle.")
            station, used = station + 1, 0
    return plan


def solve(hours, preds, takt, n_stations, minimise):
    """Solve one model. minimise is 'stations' or 'peak' (the busiest station)."""
    model = cp_model.CpModel()
    stations = range(1, n_stations + 1)

    # x[t, s] = 1 if task t is done at station s
    x = {(t, s): model.new_bool_var(f"{t}_{s}") for t in hours for s in stations}
    position = {t: sum(s * x[t, s] for s in stations) for t in hours}

    # Each task is done exactly once.
    for t in hours:
        model.add_exactly_one(x[t, s] for s in stations)

    # A task cannot be at an earlier station than its predecessors.
    for t in hours:
        for p in preds[t]:
            model.add(position[p] <= position[t])

    # No station exceeds the peak, and the peak never exceeds takt time.
    peak = model.new_int_var(0, takt, "peak")
    for s in stations:
        model.add(sum(hours[t] * x[t, s] for t in hours) <= peak)

    if minimise == "stations":
        last = model.new_int_var(1, n_stations, "last")
        for t in hours:
            model.add(position[t] <= last)
        model.minimize(last)
    else:
        model.minimize(peak)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 60
    solver.parameters.num_workers = 1  # repeatable results
    solver.parameters.random_seed = 1
    if solver.solve(model) != cp_model.OPTIMAL:
        raise RuntimeError("No proven optimal solution found.")
    return {t: s for t in hours for s in stations if solver.value(x[t, s])}


def optimise(hours, preds, takt):
    """Step 1: fewest stations. Step 2: lowest peak load with that many stations."""
    upper_bound = max(longest_task_first(hours, preds, takt).values())
    fewest = max(solve(hours, preds, takt, upper_bound, "stations").values())
    return solve(hours, preds, takt, fewest, "peak")


def station_loads(plan, hours):
    loads = [0] * max(plan.values())
    for task, station in plan.items():
        loads[station - 1] += hours[task]
    return loads


def efficiency(plan, hours, takt):
    """Share of the available station time that is spent working."""
    return sum(hours.values()) / (max(plan.values()) * takt)


def plan_all_takt_times(hours, preds):
    """Return {takt: (simple rule plan, optimised plan)}."""
    return {
        takt: (longest_task_first(hours, preds, takt), optimise(hours, preds, takt))
        for takt in TAKT_TIMES
    }


def compare_takt_times(plans, hours):
    rows = []
    for takt, (rule, best) in plans.items():
        rows.append({
            "takt_hours": takt,
            "minimum_possible": math.ceil(sum(hours.values()) / takt),
            "rule_stations": max(rule.values()),
            "optimal_stations": max(best.values()),
            "rule_efficiency_pct": round(100 * efficiency(rule, hours, takt), 1),
            "optimal_efficiency_pct": round(100 * efficiency(best, hours, takt), 1),
            "rule_peak_hours": max(station_loads(rule, hours)),
            "optimal_peak_hours": max(station_loads(best, hours)),
        })
    return pd.DataFrame(rows)


def tasks_by_station(plan):
    """Return one list of tasks per station, in station order."""
    stations = [[] for _ in range(max(plan.values()))]
    for task, station in plan.items():
        stations[station - 1].append(task)
    return stations


def export_plans(plans, tasks_path, json_path, page_path):
    """Save every station plan as JSON and refresh the copy inside the web page."""
    table = pd.read_csv(tasks_path, keep_default_na=False)
    text = json.dumps({
        "tasks": {row.task: {"name": row.name, "hours": int(row.hours)}
                  for row in table.itertuples()},
        "plans": [{"takt": takt,
                   "rule": tasks_by_station(rule),
                   "optimised": tasks_by_station(best)}
                  for takt, (rule, best) in plans.items()],
    }, separators=(",", ":")).replace("<", "\\u003c")  # safe inside <script>
    json_path.write_text(text + "\n", encoding="utf-8")

    if page_path.exists():
        page, found = re.subn(
            r'(<script type="application/json" id="plan-data">).*?(</script>)',
            lambda m: f"{m[1]}\n{text}\n{m[2]}",
            page_path.read_text(encoding="utf-8"), flags=re.DOTALL)
        if found != 1:
            raise ValueError(f"Expected one plan-data block in {page_path.name}.")
        page_path.write_text(page, encoding="utf-8")


def tidy(ax):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0, colors=GREY)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)


def plot_loads(rule, best, hours, takt, path):
    """Workload per station for both methods, against the takt time."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, plan, title in [(axes[0], rule, "Longest task first"),
                            (axes[1], best, "Optimised")]:
        loads = station_loads(plan, hours)
        labels = [f"S{i}" for i in range(1, len(loads) + 1)]
        bars = ax.bar(labels, loads, color=BLUE, width=0.6)
        ax.bar_label(bars, padding=-16, color="white")
        ax.axhline(takt, color=INK, linewidth=1.2, linestyle="--")
        ax.set_title(f"{title}: {len(loads)} stations", loc="left", color=INK)
        ax.set_ylim(0, takt * 1.2)
        tidy(ax)
    axes[0].set_ylabel("Work per station (hours)", color=GREY)
    axes[0].text(-0.4, takt * 1.03, f"Takt time {takt} h", color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def plot_takt(results, path):
    """Number of stations needed as takt time gets shorter."""
    fig, ax = plt.subplots(figsize=(8, 4.4))
    places = range(len(results))
    for offset, column, label, color in [
        (-0.2, "rule_stations", "Longest task first", ORANGE),
        (0.2, "optimal_stations", "Optimised", BLUE),
    ]:
        bars = ax.bar([i + offset for i in places], results[column],
                      width=0.37, color=color, label=label)
        ax.bar_label(bars, padding=3, color=INK)
    ax.set_xticks(list(places), results["takt_hours"])
    ax.set_xlabel("Takt time (hours per aircraft): shorter means faster production",
                  color=GREY)
    ax.set_ylabel("Stations needed", color=GREY)
    ax.set_yticks(range(0, 21, 5))
    ax.legend(frameon=False, loc="upper left")
    tidy(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    tasks_path = ROOT / "data" / "tasks.csv"
    hours, preds = load_tasks(tasks_path)

    plans = plan_all_takt_times(hours, preds)
    rule, best = plans[BASE_TAKT]
    results = compare_takt_times(plans, hours)
    export_plans(plans, tasks_path, out / "station_plans.json", ROOT / "index.html")

    pd.DataFrame({
        "task": list(hours),
        "hours": list(hours.values()),
        "rule_station": [rule[t] for t in hours],
        "optimal_station": [best[t] for t in hours],
    }).to_csv(out / "station_plan.csv", index=False)
    results.to_csv(out / "takt_comparison.csv", index=False)
    plot_loads(rule, best, hours, BASE_TAKT, out / "station_loads.png")
    plot_takt(results, out / "takt_comparison.png")

    print(f"{len(hours)} tasks, {sum(hours.values())} hours of work")
    print(results.to_string(index=False))


if __name__ == "__main__":
    main()

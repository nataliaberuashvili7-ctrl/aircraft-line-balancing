# Aircraft assembly line balancing

**[Live demo](https://nataliaberuashvili7-ctrl.github.io/aircraft-line-balancing/)**

A Python model that assigns assembly tasks to stations so that an aircraft line
meets its takt time with as few stations as possible.

**The data is synthetic.** The 24 tasks, durations and dependencies are invented
for this project. They do not come from any manufacturer.

## Why I made this

I enjoy learning how big factories work and how their assembly lines are designed to run efficiently. My courses in Operations Research, Basics of Manufacturing Technologies, Process Modelling and Simulation, and Advanced Production System Design helped me understand how parts are made and assembled into one final product.

What I noticed in the results is that optimisation does not always save a station. At a 28-hour takt time it needs 10 stations instead of 11, but at 24 hours both methods need 11.

## Result

At a takt time of 32 hours, the optimised plan needs **8 stations instead of 9**,
and line efficiency rises from **82.6% to 93.0%** compared with a simple
"longest task first" rule.

![Work per station](results/station_loads.png)

## What happens when production speeds up?

A shorter takt time means more aircraft, but also more stations.

| Takt time (h) | Rule: stations | Optimised: stations | Rule: efficiency | Optimised: efficiency |
|---:|---:|---:|---:|---:|
| 40 | 7 | 7 | 85.0% | 85.0% |
| 36 | 7 | 7 | 94.4% | 94.4% |
| 32 | 9 | 8 | 82.6% | 93.0% |
| 28 | 11 | 10 | 77.3% | 85.0% |
| 24 | 11 | 11 | 90.2% | 90.2% |
| 20 | 15 | 14 | 79.3% | 85.0% |
| 18 | 17 | 16 | 77.8% | 82.6% |
| 16 | 18 | 18 | 82.6% | 82.6% |

![Stations needed at each takt time](results/takt_comparison.png)

- Optimisation saves one station in 4 of the 8 cases. In the other 4, the simple
  rule already finds the minimum number of stations.
- Going from a 36-hour to a 32-hour takt time costs one extra station when
  optimised, but two with the simple rule.

## Method

1. **Baseline:** fill one station at a time with the longest task that is ready
   and still fits.
2. **Optimisation, step 1:** find the fewest stations (OR-Tools CP-SAT).
3. **Optimisation, step 2:** keep that number of stations and minimise the
   workload of the busiest one.

Constraints: every task is done once, no station exceeds takt time, and no task
is placed before its predecessors.

Line efficiency = total work / (number of stations × takt time)

## Run it

```bash
pip install -r requirements.txt
python line_balancing.py
pytest
```

The tasks are in `data/tasks.csv`. Tables and charts are written to `results/`.

## Web page

Open `index.html` in a browser to compare the two plans at each takt time. It
needs no server or build step. Running `line_balancing.py` refreshes the data
inside the page.

## Limitations

- Durations are fixed. Real tasks vary, so a station loaded to 100% of takt time
  would often run late.
- Each station works on one task at a time. Real aircraft stations run tasks in
  parallel with several teams.
- Worker skills, tooling, space and the cost of a station are not included.

## Possible next steps

- Add random task durations and measure how often each station misses takt time.
- Allow parallel teams and limit the number of workers per station.

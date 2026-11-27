# Intelligent University Timetable Optimization

CSE366 Artificial Intelligence course project. A constraint-aware timetabling system that builds
university timetables with three AI techniques and compares them experimentally:

- **CSP**: backtracking search with MRV, forward checking and optional LCV (finds *feasible* timetables)
- **SA**: Simulated Annealing (optimises soft preferences)
- **GA**: Genetic Algorithm with group-block crossover and repair (optimises soft preferences)
- **CSP+SA**: hybrid, where CSP builds a feasible timetable and SA improves it

```
Input data (courses, instructors, rooms, slots, constraints)
        -> CSP | SA | GA | CSP+SA
        -> performance comparison (runtime, hard violations, soft penalty, convergence)
        -> final optimised timetable (CSV / JSON / PNG)
```

Pure Python 3.10+ (numpy + matplotlib). No database or web server is needed.
Step-by-step setup and usage: see `instructions.pdf`.

## Quick start

```bash
pip install -r requirements.txt     # numpy, matplotlib, scipy, pytest
python run.py demo                      # ~10 s: all algorithms on a small instance + charts
python run.py solve --algo sa --size large
python run.py compare                   # full experiment (about 5 min), writes results/
python run.py ablation                  # CSP heuristics experiment
python run.py stats                     # significance tests from results/runs.csv
python -m pytest -q tests               # 27 unit tests
```

`solve` options: `--algo {csp,sa,ga,csp+sa}`, `--size {small,medium,large,tight}`, `--seed N`,
`--budget N` (cost evaluations), `--instance file.json`, `--out dir`.
Outputs: timetable as `.csv`, `.json` and a weekly-grid `.png` per student group, plus a convergence chart.

## Project layout

```
run.py                    command-line interface
timetable/
  model.py                data model, cost function, repair operator
  validator.py            INDEPENDENT hard-constraint checker + infeasibility proofs
  generator.py            reproducible synthetic datasets (small/medium/large/tight)
  csp.py  sa.py  ga.py    the three algorithms
  experiments.py          fair comparison runner, statistics, CSP ablation
  plots.py                matplotlib timetable grids and charts
  storage.py              JSON / CSV import and export
tests/test_timetable.py   27 unit tests
results/                  experiment outputs (CSV, tables, charts) reported below
instructions.pdf          step-by-step setup and usage guide
```

## Problem model

One **meeting** = one class period of a course for a student group, taught by one instructor.
A timetable assigns every meeting a `(slot, room)`; the week has 5 days x 6 periods = 30 slots.

**Hard constraints** (a timetable with any violation is invalid):

1. a room hosts at most one meeting per slot
2. an instructor teaches at most one meeting per slot
3. a student group attends at most one meeting per slot
4. room capacity >= enrollment
5. room type matches (lecture room vs lab)
6. an instructor is not scheduled in their unavailable slots

**Soft constraints** (weighted penalties, lower is better): gaps in a group's day (3),
instructor's undesired slots (2), more than 3 classes per day for an instructor (2),
a course meeting twice on the same day (2), room more than twice the class size (1),
first/last period of the day (1).

Search cost = `1000 x hard violations + soft penalty`, so feasibility always dominates.

## Algorithms

| | Representation | Key operators |
|---|---|---|
| **CSP** | one variable per meeting, domain = valid (slot, room) pairs | MRV + degree tie-break, forward checking with undo trail, optional LCV, time limit |
| **SA** | `(slot, room)` per meeting | move one meeting (70%) or swap two (30%); geometric cooling T 2.0 to 0.05 |
| **GA** | same list as a chromosome | tournament selection (3), group-block crossover (0.9), mutation ~1 gene/child, elitism 2, **repair** of clashes, population 20 |
| **CSP+SA** | CSP result as SA's start | SA with the same budget |

Fairness rules: SA, GA and CSP+SA get the **same number of cost evaluations**; each algorithm's
parameters were tuned with a comparable small sweep (documented in `sa.py` / `ga.py`); instances
are fixed per size and runs differ only by random seed; **every result is re-checked by
`validator.py`**, which shares no code with the solvers' cost function (0 disagreements in 160 runs).

## Results

10 runs per algorithm and size (instance seed 1; run seeds 1000-1009). Soft penalty is the mean ± std over feasible
runs (lower is better); the 160 runs are all in `results/runs.csv`.

| Size | Meetings | Algorithm | Feasible | Soft penalty | Best | Runtime (s) | Evals |
|---|---|---|---|---|---|---|---|
| small | 20 | CSP | 100% | 57.5 ± 14.5 | 34 | 0.00 | 20 |
| small | 20 | SA | 100% | 3.0 ± 0.0 | 3 | 0.17 | 10000 |
| small | 20 | GA | 100% | 3.0 ± 0.0 | 3 | 0.35 | 10000 |
| small | 20 | CSP+SA | 100% | 3.0 ± 0.0 | 3 | 0.18 | 10000 |
| medium | 40 | CSP | 100% | 90.7 ± 10.8 | 80 | 0.00 | 40 |
| medium | 40 | SA | 100% | 1.0 ± 0.0 | 1 | 0.62 | 20000 |
| medium | 40 | GA | 100% | 1.1 ± 0.3 | 1 | 1.17 | 20000 |
| medium | 40 | CSP+SA | 100% | 1.0 ± 0.0 | 1 | 0.60 | 20000 |
| large | 95 | CSP | 100% | 250.7 ± 19.3 | 230 | 0.02 | 95 |
| large | 95 | SA | 100% | 10.2 ± 0.4 | 10 | 2.02 | 30000 |
| large | 95 | GA | 100% | 12.5 ± 1.0 | 11 | 3.93 | 30000 |
| large | 95 | CSP+SA | 100% | 10.3 ± 0.5 | 10 | 2.04 | 30000 |
| tight | 106 | CSP | 100% | 276.9 ± 19.8 | 233 | 0.00 | 109 |
| tight | 106 | SA | 100% | 82.3 ± 5.4 | 74 | 2.29 | 30000 |
| tight | 106 | GA | 100% | 74.9 ± 5.3 | 63 | 5.01 | 30000 |
| tight | 106 | CSP+SA | 100% | 81.1 ± 4.1 | 74 | 2.30 | 30000 |

Statistical tests (Mann-Whitney U, `results/significance.md`):

| Size | Comparison | p-value | Verdict |
|---|---|---|---|
| medium | SA vs GA | 0.37 | no significant difference |
| large | SA vs GA | 0.0002 | **SA better** |
| tight | SA vs GA | 0.0097 | **GA better** |
| large | SA vs CSP+SA | 0.65 | no significant difference |
| tight | SA vs CSP+SA | 0.76 | no significant difference |

**What the experiments show**

1. **CSP alone gives valid but poor timetables.** It is instant and always feasible here, but its soft penalty is 20-25x worse
   than SA/GA on large instances, because it ignores preferences. CSP answers "is there a valid timetable?"; SA/GA answer "which is best?".
2. **On easy instances all optimisers tie.** Small and medium reach the same optimum (3 and 1).
3. **The winner depends on how constrained the instance is.** On the large, roomy instance SA beats GA (10.2 vs 12.5) and is
   about 2x faster per evaluation. On the crowded "tight" instance GA wins (74.9 vs 82.3): its repair operator keeps every
   candidate nearly valid, while SA starts with many violations and needs ~9,000 evaluations to become feasible
   (see `results/convergence_tight.png`).
4. **The CSP+SA hybrid gives no measurable gain** over plain SA (p = 0.65 and 0.76); SA already reaches feasibility by itself on these sizes.

### CSP heuristic ablation (4 "tight" instances, 5 s limit)

| Configuration | Instance 1 (106) | Instance 2 (82) | Instance 3 (92, impossible) | Instance 4 (103) | Solved |
|---|---|---|---|---|---|
| MRV + FC | 106 nodes | 82 nodes | >680,275 (timeout) | 103 nodes | 3/4 |
| MRV + FC + LCV | 106 nodes | 82 nodes | >448,885 (timeout) | 103 nodes | 3/4 |
| FC only (no MRV) | >1,723,166 (timeout) | >1,949,722 (timeout) | >1,149,679 (timeout) | 103 nodes | 1/4 |
| MRV only (no FC) | 106 nodes | 82 nodes | >518,036 (timeout) | 103 nodes | 3/4 |
| plain backtracking | >1,056,046 (timeout) | >1,008,090 (timeout) | >974,411 (timeout) | 103 nodes | 1/4 |

- **MRV is the decisive heuristic**: with it, a solution is found with zero backtracking (nodes = number of meetings); without it, the search
  runs past a million nodes and times out.
- **Forward checking and LCV made no measurable difference here**, since MRV already avoids dead ends on these instances.
- **Instance 3 is impossible**: instructor Dr. E must teach 28 meetings but is available for only 25 slots. CSP cannot prove this by search
  (a 90 s run visited 8.3 million nodes without an answer), but `validator.necessary_conditions()` proves it instantly by counting.

## Limitations

- Data is **synthetic**, generated from a seed; no real university data was used.
- Results come from **one fixed instance per size**, with 10 runs of different seeds each; conclusions are about these instances, not all timetabling problems.
- Each meeting is exactly one period; no multi-period labs, no per-room equipment, no travel time.
- Algorithm parameters were tuned with small sweeps (3 seeds), not exhaustively.
- Python runtime is not representative of an optimised implementation; the *evaluation count* is the fair measure.

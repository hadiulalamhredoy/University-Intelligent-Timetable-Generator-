#!/usr/bin/env python3
"""Command-line interface for the timetable optimizer.

  python run.py demo                          # quick end-to-end demo (~10 s)
  python run.py generate --size medium        # write an instance to JSON
  python run.py solve --algo sa --size large  # solve one instance, save charts + CSV
  python run.py compare                       # full GA vs SA vs CSP experiment
  python run.py ablation                      # CSP heuristic ablation (MRV / FC / LCV)
  python run.py stats                         # significance tests from results/runs.csv
"""
from __future__ import annotations

import argparse
import os
import sys

from timetable import experiments as ex
from timetable import plots, storage
from timetable.generator import PRESETS, generate
from timetable.validator import validate


def _instance(args):
    if getattr(args, "instance", None):
        return storage.load_instance(args.instance)
    return generate(args.size, seed=args.seed)


def _out(args, default):
    d = getattr(args, "out", None) or default
    os.makedirs(d, exist_ok=True)
    return d


def cmd_generate(args):
    inst = generate(args.size, seed=args.seed)
    out = args.out or f"instance_{args.size}_seed{args.seed}.json"
    storage.save_instance(inst, out)
    print(f"{inst.name}: {len(inst.meetings)} meetings, {len(inst.rooms)} rooms, "
          f"{len(inst.instructors)} instructors, {inst.n_groups} groups -> {out}")


def cmd_solve(args):
    inst = _instance(args)
    budget = args.budget or ex.DEFAULT_BUDGET.get(args.size, 20000)
    algo = {"csp": "CSP", "sa": "SA", "ga": "GA", "csp+sa": "CSP+SA"}[args.algo]
    res = ex.run_algo(inst, algo, args.seed, budget)
    out = _out(args, "output")
    print(f"Instance : {inst.name} ({len(inst.meetings)} meetings, {len(inst.rooms)} rooms)")
    print(f"Algorithm: {algo}   runtime {res.runtime:.2f}s   evaluations {res.evals}")
    if res.assignment is None:
        print("Result   : no feasible timetable found "
              f"({'time limit hit' if res.extra.get('timed_out') else 'search space exhausted'})")
        return 1
    errs = validate(inst, res.assignment)
    print(f"Hard violations: {res.hard}   soft penalty: {res.soft}   validator: "
          f"{'OK, no conflicts' if not errs else f'{len(errs)} problems'}")
    for e in errs[:10]:
        print("  -", e)
    tag = f"{inst.name}_{algo.lower().replace('+', '_')}"
    storage.save_schedule(res.assignment, os.path.join(out, f"{tag}.json"))
    storage.export_csv(inst, res.assignment, os.path.join(out, f"{tag}.csv"))
    plots.save_all_groups_png(inst, res.assignment, os.path.join(out, f"{tag}_timetable.png"),
                              heading=f"{algo} timetable - {inst.name}")
    if res.history:
        plots.save_convergence_png({(args.size, algo): [res]}, args.size, res.evals,
                                   os.path.join(out, f"{tag}_convergence.png"))
    print(f"Saved timetable (JSON/CSV/PNG) in {out}/")
    return 0 if not errs else 1


def cmd_compare(args):
    budgets = {s: args.budget for s in args.sizes} if args.budget else None
    print(f"Comparing {', '.join(ex.ALGOS)} on {args.sizes}, {args.runs} runs each ...")
    rows, results = ex.compare(args.sizes, runs=args.runs, budgets=budgets)
    summary = ex.summarize(rows)
    out = _out(args, "results")
    ex.write_csv(rows, os.path.join(out, "runs.csv"))
    table = ex.summary_markdown(summary)
    with open(os.path.join(out, "summary.md"), "w") as f:
        f.write(table + "\n")
    plots.save_comparison_png(summary, os.path.join(out, "comparison.png"))
    sig = ex.significance_markdown(rows)
    with open(os.path.join(out, "significance.md"), "w") as f:
        f.write(sig + "\n")
    for size in args.sizes:
        b = (budgets or ex.DEFAULT_BUDGET).get(size, ex.DEFAULT_BUDGET[size])
        plots.save_convergence_png(results, size, b, os.path.join(out, f"convergence_{size}.png"))
        # best schedule of the best algorithm on this size -> timetable image
        best = min((r for (sz, _), lst in results.items() if sz == size for r in lst if r.feasible),
                   key=lambda r: r.soft, default=None)
        if best:
            inst = generate(size, seed=1)
            plots.save_all_groups_png(inst, best.assignment, os.path.join(out, f"timetable_{size}.png"),
                                      heading=f"Best timetable ({best.algorithm}, soft={best.soft}) - {size}")
    print()
    print(table)
    print("\nSignificance (Mann-Whitney U on soft penalty):")
    print(sig)
    bad = sum(s["validator_mismatch"] for s in summary)
    print(f"\nIndependent validator disagreed with the solver's own check in {bad} runs.")
    print(f"Saved runs.csv, summary.md and charts in {out}/")


def cmd_stats(args):
    rows = ex.read_csv(os.path.join(args.out, "runs.csv"))
    sig = ex.significance_markdown(rows)
    with open(os.path.join(args.out, "significance.md"), "w") as f:
        f.write(sig + "\n")
    print(sig)


def cmd_ablation(args):
    print("CSP ablation on the tight instance ...")
    rows = ex.csp_ablation(size=args.size, seeds=tuple(range(1, args.instances + 1)),
                           time_limit=args.time_limit)
    out = _out(args, "results")
    ex.write_csv(rows, os.path.join(out, "csp_ablation.csv"))
    table = ex.ablation_markdown(rows)
    with open(os.path.join(out, "csp_ablation.md"), "w") as f:
        f.write(table + "\n")
    plots.save_ablation_png(rows, os.path.join(out, "csp_ablation.png"))
    print()
    print(table)
    print(f"\nSaved in {out}/")


def cmd_demo(args):
    print("== Demo: small instance, every algorithm once ==")
    inst = generate("small", seed=1)
    out = _out(args, "output")
    for algo in ex.ALGOS:
        res = ex.run_algo(inst, algo, seed=1, budget=8000)
        errs = len(validate(inst, res.assignment)) if res.assignment else "n/a"
        print(f"  {algo:7s} hard={res.hard} soft={res.soft} time={res.runtime:.2f}s validator_errors={errs}")
        if algo == "SA":
            plots.save_all_groups_png(inst, res.assignment, os.path.join(out, "demo_timetable.png"),
                                      heading="SA timetable - small demo")
            plots.save_convergence_png({("small", "SA"): [res]}, "small", res.evals,
                                       os.path.join(out, "demo_convergence.png"))
    print(f"Charts saved in {out}/")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_inst(sp):
        sp.add_argument("--size", choices=list(PRESETS), default="medium")
        sp.add_argument("--seed", type=int, default=1, help="instance/solver seed")

    g = sub.add_parser("generate", help="write a synthetic instance to JSON")
    add_inst(g)
    g.add_argument("--out")
    g.set_defaults(fn=cmd_generate)

    s = sub.add_parser("solve", help="solve one instance with one algorithm")
    add_inst(s)
    s.add_argument("--algo", choices=["csp", "sa", "ga", "csp+sa"], default="sa")
    s.add_argument("--instance", help="load an instance JSON instead of generating one")
    s.add_argument("--budget", type=int, help="cost-evaluation budget (SA/GA)")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_solve)

    c = sub.add_parser("compare", help="GA vs SA vs CSP vs CSP+SA experiment")
    c.add_argument("--sizes", nargs="+", choices=list(PRESETS), default=["small", "medium", "large", "tight"])
    c.add_argument("--runs", type=int, default=10)
    c.add_argument("--budget", type=int, help="override the evaluation budget for all sizes")
    c.add_argument("--out")
    c.set_defaults(fn=cmd_compare)

    a = sub.add_parser("ablation", help="CSP heuristic ablation")
    a.add_argument("--size", choices=list(PRESETS), default="tight")
    a.add_argument("--instances", type=int, default=4, help="number of instance seeds")
    a.add_argument("--time-limit", type=float, default=5.0)
    a.add_argument("--out")
    a.set_defaults(fn=cmd_ablation)

    t = sub.add_parser("stats", help="significance tests from an existing results/runs.csv")
    t.add_argument("--out", default="results")
    t.set_defaults(fn=cmd_stats)

    d = sub.add_parser("demo", help="quick demo on the small instance")
    d.add_argument("--out")
    d.set_defaults(fn=cmd_demo)

    args = p.parse_args(argv)
    return args.fn(args) or 0


if __name__ == "__main__":
    sys.exit(main())

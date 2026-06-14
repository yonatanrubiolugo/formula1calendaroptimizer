"""
Full Experimental Runner 
"""

import json
import sys
import os
import csv
import time
import math
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data.loader import DataLoader
from model.objective import ObjectiveFunction
from model.constraints import ConstraintChecker
from construction.initializer import Initializer
from construction.strategy_a import StrategyA
from construction.strategy_b import StrategyB
from construction.strategy_c import StrategyC
from neighbourhood.operators import NeighbourhoodOperators
from search.simulated_annealing import SimulatedAnnealing
from search.tabu_search import TabuSearch
from search.vns import VNS


def run_single_experiment(data, config, strategy_cls, method_cls, alpha):
    """Run one experiment and return results dict."""
    obj = ObjectiveFunction(data, config)
    cons = ConstraintChecker(config)
    nb = NeighbourhoodOperators(data, config, obj, cons)

    cal = Initializer(data, config, obj).initialize()
    cal = strategy_cls(data, config, obj, cons).construct(cal, alpha)

    t0 = time.time()
    if method_cls is not None:
        searcher = method_cls(obj, nb, config)
        cal2, info = searcher.search(cal, alpha)
    else:
        cal2 = cal
        info = {"iterations": 0}
    elapsed = time.time() - t0

    details = obj.evaluate_detailed(cal2, alpha)

    return {
        "objective": details["objective"],
        "carbon_kg": details["carbon_total"],
        "benefit": details["benefit_total"],
        "races": details["num_races"],
        "air_km": details["total_air_km"],
        "land_km": details["total_land_km"],
        "btb": details["back_to_back_transitions"],
        "hq_returns": details["hq_return_transitions"],
        "time_s": elapsed,
        "iterations": info.get("iterations", 0),
        "circuits": sorted(cal2.assigned_circuits),
    }


def compute_stats(values):
    """Compute mean, std, min, max, CI95 for a list of values."""
    n = len(values)
    if n == 0:
        return {}
    mean = sum(values) / n
    if n > 1:
        var = sum((v - mean) ** 2 for v in values) / (n - 1)
        std = math.sqrt(var)
        ci95 = 1.96 * std / math.sqrt(n)
    else:
        std = 0
        ci95 = 0
    return {
        "mean": mean,
        "std": std,
        "min": min(values),
        "max": max(values),
        "ci95_low": mean - ci95,
        "ci95_high": mean + ci95,
        "n": n,
    }


def main():
    # Parse arguments
    args = sys.argv[1:]
    if "--quick" in args:
        SA_REPS = 10
        TS_REPS = 5
        VNS_REPS = 5
    elif "--reps" in args:
        idx = args.index("--reps")
        SA_REPS = int(args[idx + 1])
        TS_REPS = max(SA_REPS // 5, 3)
        VNS_REPS = max(SA_REPS // 5, 3)
    else:
        SA_REPS = 100
        TS_REPS = 20
        VNS_REPS = 20

    print("=" * 70)
    print("F1 CALENDAR OPTIMIZER - FULL EXPERIMENT RUNNER")
    print("=" * 70)
    print(f"  SA repetitions:  {SA_REPS}")
    print(f"  TS repetitions:  {TS_REPS}")
    print(f"  VNS repetitions: {VNS_REPS}")
    print(f"  Alpha values:    11 (0.0 to 1.0)")
    total_runs = 11 * (3 + 3 * SA_REPS + 3 * TS_REPS + 3 * VNS_REPS)
    est_time = total_runs * 5 / 60  # rough estimate 5s per run
    print(f"  Total runs:      {total_runs}")
    print(f"  Estimated time:  {est_time:.0f} minutes")
    print(f"  Started at:      {datetime.now().strftime('%H:%M:%S')}")
    print("=" * 70)

    # Load data
    base_dir = os.path.dirname(os.path.abspath(__file__))
    config = json.load(open(os.path.join(base_dir, "config.json")))
    data = DataLoader(os.path.join(base_dir, "data")).load_all()
    print(f"  Loaded {len(data.circuits)} circuits and {len(data.teams)} teams\n")

    # Setup output directory
    results_dir = os.path.join(base_dir, "experiment_results")
    os.makedirs(results_dir, exist_ok=True)

    strategies = {
        "A": StrategyA,
        "B": StrategyB,
        "C": StrategyC,
    }
    methods = {
        "baseline": (None, 1),
        "SA": (SimulatedAnnealing, SA_REPS),
        "TS": (TabuSearch, TS_REPS),
        "VNS": (VNS, VNS_REPS),
    }
    alphas = [i / 10.0 for i in range(11)]

    # ============================================
    # RAW RESULTS: every single run
    # ============================================
    raw_file = os.path.join(results_dir, "raw_results.csv")
    raw_fields = [
        "config", "strategy", "method", "alpha", "rep",
        "objective", "carbon_kg", "benefit", "races",
        "air_km", "land_km", "btb", "hq_returns",
        "time_s", "iterations", "circuits",
    ]
    raw_writer = None
    raw_fh = open(raw_file, "w", newline="")
    raw_writer = csv.DictWriter(raw_fh, fieldnames=raw_fields)
    raw_writer.writeheader()

    run_count = 0
    start_time = time.time()

    for alpha in alphas:
        for strat_name, strat_cls in strategies.items():
            for method_name, (method_cls, reps) in methods.items():
                config_name = f"{strat_name}-{method_name}"

                for rep in range(reps):
                    run_count += 1
                    result = run_single_experiment(
                        data, config, strat_cls, method_cls, alpha
                    )

                    row = {
                        "config": config_name,
                        "strategy": strat_name,
                        "method": method_name,
                        "alpha": f"{alpha:.1f}",
                        "rep": rep,
                        "objective": f"{result['objective']:.6e}",
                        "carbon_kg": f"{result['carbon_kg']:.0f}",
                        "benefit": f"{result['benefit']:.0f}",
                        "races": result["races"],
                        "air_km": f"{result['air_km']:.0f}",
                        "land_km": f"{result['land_km']:.0f}",
                        "btb": result["btb"],
                        "hq_returns": result["hq_returns"],
                        "time_s": f"{result['time_s']:.2f}",
                        "iterations": result["iterations"],
                        "circuits": ";".join(result["circuits"]),
                    }
                    raw_writer.writerow(row)
                    raw_fh.flush()

                    # Progress
                    elapsed = time.time() - start_time
                    rate = run_count / elapsed if elapsed > 0 else 0
                    remaining = (total_runs - run_count) / rate if rate > 0 else 0
                    if run_count % 10 == 0 or reps == 1:
                        print(
                            f"  [{run_count:>5d}/{total_runs}]  "
                            f"{config_name:<12s} alpha={alpha:.1f} rep={rep:>3d}  "
                            f"obj={result['objective']:.4e}  "
                            f"ETA: {remaining/60:.0f}min"
                        )

    raw_fh.close()
    print(f"\n  Raw results saved to: {raw_file}")

    # ============================================
    # STATISTICAL SUMMARY
    # ============================================
    print("\n  Computing statistics...")

    # Read back raw results
    all_results = []
    with open(raw_file) as f:
        for row in csv.DictReader(f):
            all_results.append(row)

    stats_file = os.path.join(results_dir, "statistics.csv")
    stats_fields = [
        "config", "alpha",
        "obj_mean", "obj_std", "obj_min", "obj_max", "obj_ci95_low", "obj_ci95_high",
        "carbon_mean", "carbon_std", "carbon_min", "carbon_max", "carbon_ci95_low", "carbon_ci95_high",
        "benefit_mean", "benefit_std", "benefit_min", "benefit_max",
        "races_mean", "air_km_mean", "land_km_mean",
        "time_mean", "time_std",
        "n_reps",
    ]
    with open(stats_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=stats_fields)
        writer.writeheader()

        for alpha in alphas:
            for config_name in sorted(set(r["config"] for r in all_results)):
                subset = [
                    r for r in all_results
                    if r["config"] == config_name and r["alpha"] == f"{alpha:.1f}"
                ]
                if not subset:
                    continue

                obj_stats = compute_stats([float(r["objective"]) for r in subset])
                carbon_stats = compute_stats([float(r["carbon_kg"]) for r in subset])
                benefit_stats = compute_stats([float(r["benefit"]) for r in subset])
                races_stats = compute_stats([float(r["races"]) for r in subset])
                air_stats = compute_stats([float(r["air_km"]) for r in subset])
                land_stats = compute_stats([float(r["land_km"]) for r in subset])
                time_stats = compute_stats([float(r["time_s"]) for r in subset])

                writer.writerow({
                    "config": config_name,
                    "alpha": f"{alpha:.1f}",
                    "obj_mean": f"{obj_stats['mean']:.6e}",
                    "obj_std": f"{obj_stats['std']:.6e}",
                    "obj_min": f"{obj_stats['min']:.6e}",
                    "obj_max": f"{obj_stats['max']:.6e}",
                    "obj_ci95_low": f"{obj_stats['ci95_low']:.6e}",
                    "obj_ci95_high": f"{obj_stats['ci95_high']:.6e}",
                    "carbon_mean": f"{carbon_stats['mean']:.0f}",
                    "carbon_std": f"{carbon_stats['std']:.0f}",
                    "carbon_min": f"{carbon_stats['min']:.0f}",
                    "carbon_max": f"{carbon_stats['max']:.0f}",
                    "carbon_ci95_low": f"{carbon_stats['ci95_low']:.0f}",
                    "carbon_ci95_high": f"{carbon_stats['ci95_high']:.0f}",
                    "benefit_mean": f"{benefit_stats['mean']:.0f}",
                    "benefit_std": f"{benefit_stats['std']:.0f}",
                    "benefit_min": f"{benefit_stats['min']:.0f}",
                    "benefit_max": f"{benefit_stats['max']:.0f}",
                    "races_mean": f"{races_stats['mean']:.1f}",
                    "air_km_mean": f"{air_stats['mean']:.0f}",
                    "land_km_mean": f"{land_stats['mean']:.0f}",
                    "time_mean": f"{time_stats['mean']:.2f}",
                    "time_std": f"{time_stats['std']:.2f}",
                    "n_reps": obj_stats["n"],
                })

    print(f"  Statistics saved to: {stats_file}")

    # ============================================
    # BEST RESULTS (Pareto front data)
    # ============================================
    pareto_file = os.path.join(results_dir, "pareto_front.csv")
    pareto_fields = ["alpha", "best_config", "best_objective", "carbon_kg", "benefit", "races"]
    with open(pareto_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=pareto_fields)
        writer.writeheader()

        for alpha in alphas:
            subset = [r for r in all_results if r["alpha"] == f"{alpha:.1f}"]
            best = min(subset, key=lambda x: float(x["objective"]))
            writer.writerow({
                "alpha": f"{alpha:.1f}",
                "best_config": best["config"],
                "best_objective": best["objective"],
                "carbon_kg": best["carbon_kg"],
                "benefit": best["benefit"],
                "races": best["races"],
            })

    print(f"  Pareto front saved to: {pareto_file}")

    # ============================================
    # PRINT SUMMARY
    # ============================================
    total_time = time.time() - start_time
    print(f"\n{'=' * 70}")
    print(f"EXPERIMENT COMPLETE")
    print(f"{'=' * 70}")
    print(f"  Total runs:     {run_count}")
    print(f"  Total time:     {total_time/60:.1f} minutes")
    print(f"  Avg per run:    {total_time/run_count:.1f}s")
    print(f"  Finished at:    {datetime.now().strftime('%H:%M:%S')}")
    print(f"\nOutput files:")
    print(f"  {raw_file}")
    print(f"  {stats_file}")
    print(f"  {pareto_file}")
    print(f"{'=' * 70}")

    # Quick summary table
    print(f"\nPARETO FRONT (best result per alpha across all configs and reps):")
    print(f"{'Alpha':>5s}  {'Config':<12s}  {'Carbon (M kg)':>14s}  {'Benefit (B)':>12s}  {'Races':>5s}")
    print("-" * 55)
    with open(pareto_file) as f:
        for row in csv.DictReader(f):
            carbon_m = float(row["carbon_kg"]) / 1e6
            benefit_b = float(row["benefit"]) / 1e9
            print(f"{row['alpha']:>5s}  {row['best_config']:<12s}  {carbon_m:>14.1f}  {benefit_b:>12.3f}  {row['races']:>5s}")


if __name__ == "__main__":
    main()

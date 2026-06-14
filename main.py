"""F1 Calendar Optimizer - Main"""
import json, os, sys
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
from analysis.results import ResultsAnalyzer

def load_config(path):
    with open(path, "r") as f: return json.load(f)

def run_construction(strategy_name, data, config, objective, constraints, alpha):
    initializer = Initializer(data, config, objective)
    calendar = initializer.initialize()
    strategy = {"A": StrategyA, "B": StrategyB, "C": StrategyC}[strategy_name](data, config, objective, constraints)
    return strategy.construct(calendar, alpha)

def run_search(method_name, calendar, objective, neighbours, config, alpha):
    if method_name is None: return calendar, {"time_seconds": 0, "iterations": 0}
    searcher = {"SA": SimulatedAnnealing, "TS": TabuSearch, "VNS": VNS}[method_name](objective, neighbours, config)
    return searcher.search(calendar, alpha)

def run_single(data, config, strategy_name, method_name, alpha, output_dir=None):
    objective = ObjectiveFunction(data, config)
    constraints = ConstraintChecker(config)
    neighbours = NeighbourhoodOperators(data, config, objective, constraints)
    analyzer = ResultsAnalyzer(data, objective)
    config_name = f"{strategy_name}-{method_name}" if method_name else f"{strategy_name}-baseline"
    analyzer.print_fixed_events(config)
    print(f"\n>>> Running {config_name} with alpha={alpha:.1f}")
    print("  Building initial calendar...")
    calendar = run_construction(strategy_name, data, config, objective, constraints, alpha)
    feasible, violations = constraints.check_all(calendar, report=True)
    if not feasible: print(f"  WARNING: Initial calendar is infeasible: {violations}")
    if method_name:
        print(f"  Improving with {method_name}...")
        calendar, search_info = run_search(method_name, calendar, objective, neighbours, config, alpha)
    else:
        search_info = None
    report = analyzer.generate_report(calendar, alpha, config_name, search_info)
    analyzer.print_calendar(calendar)
    analyzer.print_summary(report)
    if output_dir:
        analyzer.export_report(report, output_dir)
        if search_info and "log" in search_info:
            analyzer.export_convergence_log(search_info["log"], config_name, alpha, output_dir)
    return calendar, report

def run_full_experiment(data, config, output_dir=None):
    alphas = [i / 10.0 for i in range(11)]
    all_reports = []
    for alpha in alphas:
        for strategy in ["A", "B", "C"]:
            for method in [None, "SA", "TS", "VNS"]:
                _, report = run_single(data, config, strategy, method, alpha, output_dir)
                all_reports.append(report)
    analyzer = ResultsAnalyzer(data, ObjectiveFunction(data, config))
    analyzer.compare_results(all_reports)
    return all_reports

def select_circuits(data, config):
    all_circuits = data.get_circuit_ids()

    # Truly fixed circuits (always included by constraints C9, C10, C11, C13)
    fixed_ids = set()
    fixed_ids.add(config["fixed_events"]["monaco"]["circuit_id"])
    fixed_ids.add(config["fixed_events"]["finale"]["circuit_id"])
    fixed_ids.update(config["fixed_events"]["post_summer"]["circuit_ids"])

    # Opener candidates are disjunctive (constraint C12): exactly ONE of them
    # is required to open the season, so they are NOT individually mandatory.
    opener_ids = set(config["fixed_events"]["opener"]["circuit_ids"])

    print("\n" + "=" * 70)
    print("CIRCUIT SELECTION")
    print("=" * 70)
    print("\nFIXED circuits (always included by constraints):")
    for cid in sorted(fixed_ids):
        if cid in data.circuits:
            c = data.circuits[cid]
            print(f"  {cid:4s}  {c['name'][:45]:<45s}  {c['country']}")

    print("\nOPENER CANDIDATES (constraint C12: exactly one must open the season):")
    for cid in sorted(opener_ids):
        if cid in data.circuits:
            c = data.circuits[cid]
            print(f"  {cid:4s}  {c['name'][:45]:<45s}  {c['country']}")
    print("  Note: the optimizer chooses which one opens; the other may be excluded.")

    # Both fixed and opener candidates are pre-included in the working set,
    # but only the fixed ones are guaranteed to remain in the final calendar.
    preincluded = fixed_ids | opener_ids

    print(f"\nSelect additional circuits from the list below.")
    print(f"You need at least {config['season']['min_races'] - len(preincluded)} additional (min {config['season']['min_races']} total, max {config['season']['max_races']} total).\n")
    optional = [cid for cid in all_circuits if cid not in preincluded]
    for i, cid in enumerate(optional):
        c = data.circuits[cid]
        print(f"  {i+1:2d}) {cid:4s}  {c['name'][:40]:<40s}  {c['country']:<15s}  Benefit: {c['benefit']/1e6:,.0f}M")
    print(f"\nEnter numbers separated by commas (e.g., 1,3,5,7) or 'all' for all circuits.")
    while True:
        choice = input("\n> ").strip().lower()
        if choice == "all":
            selected = set(all_circuits); break
        try:
            indices = [int(x.strip()) for x in choice.split(",")]
            selected = set(preincluded)
            for idx in indices:
                if 1 <= idx <= len(optional): selected.add(optional[idx-1])
                else: print(f"  Invalid: {idx}"); continue
            if len(selected) < config["season"]["min_races"]:
                print(f"  Need at least {config['season']['min_races']} circuits, got {len(selected)}."); continue
            break
        except ValueError:
            print("  Invalid input.")
    data.circuits = {cid: data.circuits[cid] for cid in selected if cid in data.circuits}
    print(f"\n  Selected {len(data.circuits)} circuits.")
    print("=" * 70)
    return data

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    config = load_config(os.path.join(base_dir, "config.json"))
    data_dir = os.path.join(base_dir, "data")
    output_dir = os.path.join(base_dir, "results")
    print("Loading data...")
    data = DataLoader(data_dir).load_all()
    print(f"  Loaded {len(data.circuits)} circuits and {len(data.teams)} teams")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    if "--no-select" not in flags:
        data = select_circuits(data, config)
    if "--full" in flags:
        run_full_experiment(data, config, output_dir)
    else:
        alpha = float(args[0]) if len(args) > 0 else 0.5
        strategy = args[1] if len(args) > 1 else "A"
        method = args[2] if len(args) > 2 else "SA"
        if method == "none": method = None
        run_single(data, config, strategy, method, alpha, output_dir)

if __name__ == "__main__":
    main()

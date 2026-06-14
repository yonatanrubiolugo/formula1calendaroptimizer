"""Results analysis module"""
import csv, json, os
from datetime import datetime, timedelta

REFERENCE_YEAR = 2026

def week_to_date(week_number):
    jan1 = datetime(REFERENCE_YEAR, 1, 1)
    jan1_wd = jan1.isocalendar()[2]
    monday_w1 = jan1 + timedelta(days=(1 - jan1_wd))
    return monday_w1 + timedelta(weeks=week_number - 1, days=6)

def format_date(week_number):
    return week_to_date(week_number).strftime("%d %b %Y")

class ResultsAnalyzer:
    def __init__(self, data, objective):
        self.data = data
        self.objective = objective

    def print_fixed_events(self, config):
        print("\n" + "=" * 70)
        print("FIXED EVENTS (pre-configured constraints)")
        print("=" * 70)
        mid = config["fixed_events"]["monaco"]["circuit_id"]
        mw = config["fixed_events"]["monaco"]["week"]
        print(f"  Monaco GP (C10):       Week {mw} ({format_date(mw)})")
        post_ids = config["fixed_events"]["post_summer"]["circuit_ids"]
        pw = config["fixed_events"]["post_summer"]["week"]
        names = " or ".join(self.data.circuits[c]["name"] for c in post_ids if c in self.data.circuits)
        print(f"  Post-summer (C11):     Week {pw} ({format_date(pw)}) - {names}")
        bw = config["summer_break"]["race_before_week"]
        print(f"  Pre-summer race (C9):  Week {bw} ({format_date(bw)})")
        opener_ids = config["fixed_events"]["opener"]["circuit_ids"]
        names = " or ".join(self.data.circuits[c]["name"] for c in opener_ids if c in self.data.circuits)
        print(f"  Season opener (C12):   {names}")
        fid = config["fixed_events"]["finale"]["circuit_id"]
        if fid in self.data.circuits:
            print(f"  Season finale (C13):   {self.data.circuits[fid]['name']}")
        sw = config["summer_break"]["weeks"]
        print(f"  Summer break (C8):     Weeks {sw[0]}-{sw[-1]} ({format_date(sw[0])} to {format_date(sw[-1])})")
        print("=" * 70)

    def _classify_headers(self, calendar):
        weeks = calendar.get_race_weeks()
        labels = {}
        i = 0
        while i < len(weeks):
            if i+2 < len(weeks) and weeks[i+1] == weeks[i]+1 and weeks[i+2] == weeks[i]+2:
                labels[weeks[i]] = "TRIPLE-HEADER (1/3)"
                labels[weeks[i+1]] = "TRIPLE-HEADER (2/3)"
                labels[weeks[i+2]] = "TRIPLE-HEADER (3/3)"
                i += 3
            elif i+1 < len(weeks) and weeks[i+1] == weeks[i]+1:
                labels[weeks[i]] = "DOUBLE-HEADER (1/2)"
                labels[weeks[i+1]] = "DOUBLE-HEADER (2/2)"
                i += 2
            else:
                labels[weeks[i]] = ""
                i += 1
        return labels

    def _get_transition_info(self, calendar, w_a, w_b):
        c_a, c_b = calendar.get_circuit(w_a), calendar.get_circuit(w_b)
        team_ids = self.data.get_team_ids()
        total = sum(self.objective.compute_transition_carbon(c_a, c_b, w_a, w_b, t) for t in team_ids)
        avg = total / len(team_ids)
        if w_b == w_a + 1:
            return "DIRECT", avg
        return f"VIA HQ ({w_b - w_a - 1}w free)", avg

    def print_calendar(self, calendar):
        print("\n" + "=" * 110)
        print("OPTIMIZED F1 CALENDAR - Season " + str(REFERENCE_YEAR))
        print("=" * 110)
        sequence = calendar.get_race_sequence()
        labels = self._classify_headers(calendar)
        print(f"  {'R#':>3s}  {'Date':>11s}  {'Wk':>3s}  {'Circuit':<40s}  {'Country':<15s}  {'Info'}")
        print("-" * 110)
        for idx, (w, cid) in enumerate(sequence):
            circuit = self.data.circuits[cid]
            info_parts = []
            if calendar.is_fixed(w): info_parts.append("[FIXED]")
            if labels.get(w, ""): info_parts.append(labels[w])
            print(f"  {idx+1:>3d}  {format_date(w):>11s}  W{w:<2d}  {circuit['name'][:40]:<40s}  {circuit['country']:<15s}  {'  '.join(info_parts)}")
            if idx < len(sequence) - 1:
                w_next = sequence[idx+1][0]
                trans_type, avg_carbon = self._get_transition_info(calendar, w, w_next)
                print(f"       {'':>11s}  {'':>3s}    {'└─►':>3s} {trans_type:<20s}  avg {avg_carbon:,.0f} kg CO₂e/team")
        triple_count = sum(1 for v in labels.values() if "TRIPLE-HEADER (1/3)" in v)
        double_count = sum(1 for v in labels.values() if "DOUBLE-HEADER (1/2)" in v)
        print("-" * 110)
        print(f"  Total races: {calendar.num_races()}  |  Triple-headers: {triple_count}  |  Double-headers: {double_count}")
        print("=" * 110)

    def _compute_convergence_speed(self, search_info):
        log = search_info.get("log", [])
        if len(log) < 2: return 0
        initial = log[0].get("best", log[0].get("objective", 0))
        final = log[-1].get("best", log[-1].get("objective", 0))
        improvement = initial - final
        if improvement <= 0: return 0
        threshold = initial - 0.95 * improvement
        for entry in log:
            if entry.get("best", entry.get("objective", initial)) <= threshold:
                return entry.get("iteration", 0)
        return search_info.get("iterations", 0)

    def generate_report(self, calendar, alpha, config_name, search_info=None):
        details = self.objective.evaluate_detailed(calendar, alpha)
        report = {
            "configuration": config_name, "alpha": alpha,
            "objective_value": details["objective"], "carbon_total_kg": details["carbon_total"],
            "benefit_total": details["benefit_total"], "num_races": details["num_races"],
            "back_to_back_transitions": details["back_to_back_transitions"],
            "hq_return_transitions": details["hq_return_transitions"],
            "total_air_km": details.get("total_air_km", 0),
            "total_land_km": details.get("total_land_km", 0),
            "carbon_per_team": {},
        }
        for tid, carbon in details["carbon_per_team"].items():
            report["carbon_per_team"][self.data.teams[tid]["name"]] = round(carbon, 2)
        if search_info:
            report["computation_time"] = search_info.get("time_seconds", 0)
            report["iterations"] = search_info.get("iterations", 0)
            report["convergence_speed"] = self._compute_convergence_speed(search_info)
        labels = self._classify_headers(calendar)
        sequence = calendar.get_race_sequence()
        report["calendar"] = []
        for idx, (w, cid) in enumerate(sequence):
            circuit = self.data.circuits[cid]
            entry = {"race_number": idx+1, "week": w, "date": format_date(w),
                     "circuit_id": cid, "circuit_name": circuit["name"],
                     "country": circuit["country"], "benefit": circuit["benefit"],
                     "fixed": calendar.is_fixed(w), "header_type": labels.get(w, "")}
            if idx < len(sequence) - 1:
                w_next = sequence[idx+1][0]
                tt, ac = self._get_transition_info(calendar, w, w_next)
                entry["transition_to_next"] = tt
                entry["transition_avg_carbon"] = round(ac, 2)
            report["calendar"].append(entry)
        return report

    def print_summary(self, report):
        print(f"\n{'─' * 60}")
        print(f"  RESULTS: {report['configuration']} (alpha={report['alpha']})")
        print(f"{'─' * 60}")
        print(f"  Objective value:    {report['objective_value']:.6e}")
        print(f"  Carbon total:       {report['carbon_total_kg']:,.0f} kg CO₂e")
        print(f"  Benefit total:      {report['benefit_total']:,.0f}")
        print(f"  Races:              {report['num_races']}")
        print(f"  Back-to-back:       {report['back_to_back_transitions']}")
        print(f"  HQ returns:         {report['hq_return_transitions']}")
        print(f"  Air distance:       {report.get('total_air_km', 0):,.0f} km")
        print(f"  Land distance:      {report.get('total_land_km', 0):,.0f} km")
        if "computation_time" in report:
            print(f"  Computation time:   {report['computation_time']:.2f}s")
            print(f"  Iterations:         {report.get('iterations', 0)}")
            conv = report.get('convergence_speed', 0)
            if conv > 0: print(f"  95% improvement at: iteration {conv}")
        print(f"{'─' * 60}\n")

    def export_report(self, report, output_dir):
        os.makedirs(output_dir, exist_ok=True)
        fp = os.path.join(output_dir, f"{report['configuration']}_alpha{report['alpha']:.1f}.json")
        with open(fp, "w") as f: json.dump(report, f, indent=2)
        return fp

    def export_convergence_log(self, log, config_name, alpha, output_dir):
        os.makedirs(output_dir, exist_ok=True)
        fp = os.path.join(output_dir, f"convergence_{config_name}_alpha{alpha:.1f}.csv")
        if not log: return fp
        keys = sorted(set().union(*(e.keys() for e in log)))
        with open(fp, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            w.writeheader(); w.writerows(log)
        return fp

    def compare_results(self, reports):
        print("\n" + "=" * 115)
        print("COMPARISON OF CONFIGURATIONS")
        print("=" * 115)
        print(f"  {'Config':<15s} {'Alpha':>6s} {'Objective':>14s} {'Carbon (kg)':>14s} {'Benefit':>14s} {'Air km':>12s} {'Land km':>12s} {'Races':>6s} {'Time':>7s}")
        print("-" * 115)
        for r in sorted(reports, key=lambda x: (x["alpha"], x["configuration"])):
            t = f"{r.get('computation_time',0):.1f}s" if "computation_time" in r else "N/A"
            print(f"  {r['configuration']:<15s} {r['alpha']:>6.1f} {r['objective_value']:>14.6e} {r['carbon_total_kg']:>14,.0f} {r['benefit_total']:>14,.0f} {r.get('total_air_km',0):>12,.0f} {r.get('total_land_km',0):>12,.0f} {r['num_races']:>6d} {t:>7s}")
        print("=" * 115)

"""
Strategy A: Global Best Insertion.
Evaluates all (circuit, weekend) combinations at each step
and selects the one with the best marginal objective contribution.
"""


class StrategyA:
    """Global Best Insertion constructive heuristic."""

    def __init__(self, data, config, objective, constraints):
        self.data = data
        self.config = config
        self.objective = objective
        self.constraints = constraints
        self.week_start = config["season"]["week_start"]
        self.week_end = config["season"]["week_end"]
        self.summer_weeks = set(config["summer_break"]["weeks"])
        self.target_races = config["season"]["max_races"]

    def construct(self, calendar, alpha):
        """
        Build the calendar by iteratively inserting the best (circuit, week) pair.
        Returns the completed calendar.
        """
        team_ids = self.data.get_team_ids()
        all_circuit_ids = self.data.get_circuit_ids()

        while calendar.num_races() < self.target_races:
            best_value = float("inf")
            best_pair = None

            remaining_circuits = calendar.get_unused_circuits(all_circuit_ids)
            available_weeks = calendar.get_free_weeks(
                self.week_start, self.week_end, self.summer_weeks
            )

            if not remaining_circuits or not available_weeks:
                break

            for cid in remaining_circuits:
                for w in available_weeks:
                    if not self.constraints.check_insertion_feasible(calendar, cid, w):
                        continue

                    # Compute normalized marginal objective delta
                    delta_carbon = self.objective.compute_marginal_carbon(
                        calendar, cid, w, team_ids
                    )
                    delta_benefit = self.data.get_benefit(cid)

                    # Normalized: carbon increase / range, benefit increase / range
                    marginal = (alpha * delta_carbon / self.objective.carbon_range +
                               (1 - alpha) * (-delta_benefit) / self.objective.benefit_range)

                    if marginal < best_value:
                        best_value = marginal
                        best_pair = (cid, w)

            if best_pair is None:
                break

            cid, w = best_pair
            calendar.assign(cid, w)

        return calendar

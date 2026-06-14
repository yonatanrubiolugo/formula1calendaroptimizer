"""
Strategy B: Sequential Slot Filling.
Iterates over weekends chronologically and assigns the best circuit to each slot.
"""


class StrategyB:
    """Sequential Slot Filling constructive heuristic."""

    def __init__(self, data, config, objective, constraints):
        self.data = data
        self.config = config
        self.objective = objective
        self.constraints = constraints
        self.week_start = config["season"]["week_start"]
        self.week_end = config["season"]["week_end"]
        self.summer_weeks = set(config["summer_break"]["weeks"])
        self.min_races = config["season"]["min_races"]
        self.max_races = config["season"]["max_races"]

    def construct(self, calendar, alpha):
        """
        Build the calendar by scanning weekends chronologically.
        Returns the completed calendar.
        """
        team_ids = self.data.get_team_ids()
        all_circuit_ids = self.data.get_circuit_ids()

        # First pass: greedy sequential filling
        for w in range(self.week_start, self.week_end + 1):
            if w in self.summer_weeks:
                continue
            if calendar.has_race(w):
                continue
            if calendar.num_races() >= self.max_races:
                break

            remaining = calendar.get_unused_circuits(all_circuit_ids)
            if not remaining:
                break

            best_value = float("inf")
            best_circuit = None

            for cid in remaining:
                if not self.constraints.check_insertion_feasible(calendar, cid, w):
                    continue

                delta_carbon = self.objective.compute_marginal_carbon(
                    calendar, cid, w, team_ids
                )
                delta_benefit = self.data.get_benefit(cid)

                marginal = (alpha * delta_carbon / self.objective.carbon_range +
                           (1 - alpha) * (-delta_benefit) / self.objective.benefit_range)

                if marginal < best_value:
                    best_value = marginal
                    best_circuit = cid

            # Always assign the best available circuit.
            # The metaheuristic phase will optimize further.
            if best_circuit is not None:
                calendar.assign(best_circuit, w)

        # Second pass: fill gaps if below minimum race count
        if calendar.num_races() < self.min_races:
            self._fill_gaps(calendar, alpha, team_ids, all_circuit_ids)

        return calendar

    def _inactivity_forces_race(self, calendar, week):
        """Check if NOT assigning a race at this week would create excessive inactivity."""
        max_gap = self.constraints.max_inactivity
        # Count consecutive free weekends before this one
        free_before = 0
        w = week - 1
        while w >= self.week_start and not calendar.has_race(w) and w not in self.summer_weeks:
            free_before += 1
            w -= 1

        # Count consecutive free weekends after this one
        free_after = 0
        w = week + 1
        while w <= self.week_end and not calendar.has_race(w) and w not in self.summer_weeks:
            free_after += 1
            w += 1

        # If skipping this week would create a gap > max_inactivity, force a race
        return (free_before + 1 + free_after) > max_gap

    def _fill_gaps(self, calendar, alpha, team_ids, all_circuit_ids):
        """Second pass to reach minimum race count."""
        available_weeks = calendar.get_free_weeks(
            self.week_start, self.week_end, self.summer_weeks
        )

        for w in sorted(available_weeks):
            if calendar.num_races() >= self.min_races:
                break

            remaining = calendar.get_unused_circuits(all_circuit_ids)
            if not remaining:
                break

            best_value = float("inf")
            best_circuit = None

            for cid in remaining:
                if not self.constraints.check_insertion_feasible(calendar, cid, w):
                    continue

                delta_carbon = self.objective.compute_marginal_carbon(
                    calendar, cid, w, team_ids
                )
                if delta_carbon < best_value:
                    best_value = delta_carbon
                    best_circuit = cid

            if best_circuit is not None:
                calendar.assign(best_circuit, w)

"""
Strategy C: Nearest-Neighbour Adapted.
Starting from the opener, iteratively selects the circuit with the lowest
transition cost from the last assigned circuit and places it in the next
available weekend.
"""


class StrategyC:
    """Nearest-Neighbour adapted constructive heuristic."""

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
        Build the calendar using a nearest-neighbour approach.
        From each assigned race, find the closest unassigned circuit
        and place it in the next available weekend.
        """
        team_ids = self.data.get_team_ids()
        all_circuit_ids = self.data.get_circuit_ids()

        # Find the last assigned race as starting point
        race_weeks = calendar.get_race_weeks()
        if not race_weeks:
            return calendar

        # Build forward from the earliest race
        current_week = race_weeks[0]
        skip_until = current_week  # avoid re-checking failed weeks

        while calendar.num_races() < self.max_races:
            current_circuit = calendar.get_circuit(current_week)
            remaining = calendar.get_unused_circuits(all_circuit_ids)

            if not remaining:
                break

            # Find next available weekend after current position
            next_week = self._find_next_available_week(calendar, max(current_week, skip_until))
            if next_week is None:
                break

            # Among remaining circuits, find the nearest to current_circuit
            best_circuit = None
            best_cost = float("inf")

            for cid in remaining:
                if not self.constraints.check_insertion_feasible(calendar, cid, next_week):
                    continue

                transition_cost = 0.0
                for tid in team_ids:
                    transition_cost += self.objective.compute_transition_carbon(
                        current_circuit, cid, current_week, next_week, tid
                    )

                benefit = self.data.get_benefit(cid)
                if benefit > 0:
                    weighted_cost = (alpha * transition_cost / self.objective.carbon_range +
                                   (1 - alpha) * (-benefit) / self.objective.benefit_range)
                else:
                    weighted_cost = float("inf")

                if weighted_cost < best_cost:
                    best_cost = weighted_cost
                    best_circuit = cid

            if best_circuit is None:
                # Skip this week and try the next one
                skip_until = next_week
                continue

            calendar.assign(best_circuit, next_week)
            current_week = next_week
            skip_until = next_week

        # Handle gaps: if races were placed with large gaps,
        # fill backwards from fixed events that were skipped
        self._fill_backwards(calendar, alpha, team_ids, all_circuit_ids)

        return calendar

    def _find_next_available_week(self, calendar, after_week):
        """Find the next available weekend after the given week."""
        for w in range(after_week + 1, self.week_end + 1):
            if w in self.summer_weeks:
                continue
            if calendar.has_race(w):
                continue
            return w
        return None

    def _fill_backwards(self, calendar, alpha, team_ids, all_circuit_ids):
        """
        If the forward scan left gaps before fixed events (e.g., before
        the finale), fill them by working backwards from the end.
        Also ensures minimum race count is met.
        """
        if calendar.num_races() >= self.min_races:
            return

        # Get available weeks in reverse order
        available = sorted(
            calendar.get_free_weeks(self.week_start, self.week_end, self.summer_weeks),
            reverse=True
        )

        for w in available:
            if calendar.num_races() >= self.min_races:
                break

            remaining = calendar.get_unused_circuits(all_circuit_ids)
            if not remaining:
                break

            # Find nearest circuit to the closest existing race
            w_next = calendar.get_next_race(w)
            w_prev = calendar.get_prev_race(w)
            reference_week = w_next if w_next is not None else w_prev
            if reference_week is None:
                continue

            ref_circuit = calendar.get_circuit(reference_week)
            best_circuit = None
            best_cost = float("inf")

            for cid in remaining:
                if not self.constraints.check_insertion_feasible(calendar, cid, w):
                    continue

                cost = 0.0
                for tid in team_ids:
                    cost += self.objective.compute_transition_carbon(
                        ref_circuit, cid, reference_week, w, tid
                    )

                if cost < best_cost:
                    best_cost = cost
                    best_circuit = cid

            if best_circuit is not None:
                calendar.assign(best_circuit, w)

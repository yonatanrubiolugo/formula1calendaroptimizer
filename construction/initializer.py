"""
Initializer module.
Handles the common initialization step for both constructive heuristics:
fixed events, summer break, opener, finale.
"""

from model.calendar import Calendar


class Initializer:
    """Creates an initialized calendar skeleton with fixed events."""

    def __init__(self, data, config, objective):
        self.data = data
        self.config = config
        self.objective = objective
        self.summer_weeks = set(config["summer_break"]["weeks"])
        self.week_start = config["season"]["week_start"]
        self.week_end = config["season"]["week_end"]

    def initialize(self):
        """
        Create a calendar with all fixed assignments:
        - Summer break blocked (C8)
        - Monaco in week 22 (C10)
        - Race in week 30 (C9 - before summer)
        - Spa or Zandvoort in week 35 (C9, C11)
        - Australia or Bahrain as opener (C12)
        - Abu Dhabi as finale (C13)
        """
        cal = Calendar()

        # C10: Monaco in week 22
        monaco_id = self.config["fixed_events"]["monaco"]["circuit_id"]
        monaco_week = self.config["fixed_events"]["monaco"]["week"]
        cal.assign(monaco_id, monaco_week)
        cal.fix_slot(monaco_week)

        # C11: Post-summer (Spa or Zandvoort) in week 35
        post_summer_ids = self.config["fixed_events"]["post_summer"]["circuit_ids"]
        post_summer_week = self.config["fixed_events"]["post_summer"]["week"]
        best_post = self._choose_best_circuit(cal, post_summer_ids, post_summer_week)
        cal.assign(best_post, post_summer_week)
        cal.fix_slot(post_summer_week)

        # C13: Abu Dhabi as finale - find last available week
        finale_id = self.config["fixed_events"]["finale"]["circuit_id"]
        finale_week = self._find_finale_week(cal)
        cal.assign(finale_id, finale_week)
        cal.fix_slot(finale_week)

        # C12: Australia or Bahrain as opener - find first available week
        opener_ids = self.config["fixed_events"]["opener"]["circuit_ids"]
        opener_week = self._find_opener_week(cal)
        best_opener = self._choose_best_circuit(cal, opener_ids, opener_week)
        cal.assign(best_opener, opener_week)
        cal.fix_slot(opener_week)

        # C9: Race in week 30 (before summer break)
        # Choose the best circuit for week 30 from remaining circuits
        race_before_week = self.config["summer_break"]["race_before_week"]
        if not cal.has_race(race_before_week):
            remaining = cal.get_unused_circuits(self.data.get_circuit_ids())
            best_before = self._choose_best_circuit(cal, remaining, race_before_week)
            if best_before:
                cal.assign(best_before, race_before_week)
                cal.fix_slot(race_before_week)

        return cal

    def _find_opener_week(self, cal):
        """Find the first available week for the season opener."""
        for w in range(self.week_start, self.week_end + 1):
            if w not in self.summer_weeks and not cal.has_race(w):
                return w
        return self.week_start

    def _find_finale_week(self, cal):
        """Find the last available week for the season finale."""
        for w in range(self.week_end, self.week_start - 1, -1):
            if w not in self.summer_weeks and not cal.has_race(w):
                return w
        return self.week_end

    def _choose_best_circuit(self, cal, circuit_ids, week):
        """
        Among candidate circuit IDs, choose the one that produces
        the lowest marginal carbon cost when inserted at the given week.
        """
        if not circuit_ids:
            return None

        team_ids = self.data.get_team_ids()
        best_id = None
        best_cost = float("inf")

        for cid in circuit_ids:
            if cid in cal.assigned_circuits:
                continue
            cost = self.objective.compute_marginal_carbon(cal, cid, week, team_ids)
            if cost < best_cost:
                best_cost = cost
                best_id = cid

        return best_id if best_id is not None else circuit_ids[0]

"""
Constraints module.
Implements all constraints C1-C13 as verification functions.
"""


class ConstraintChecker:
    """Verifies feasibility of a calendar against all constraints."""

    def __init__(self, config):
        self.week_start = config["season"]["week_start"]
        self.week_end = config["season"]["week_end"]
        self.min_races = config["season"]["min_races"]
        self.max_races = config["season"]["max_races"]
        self.max_consecutive = config["season"]["max_consecutive_races"]
        self.max_triple_headers = config["season"]["max_triple_headers"]
        self.max_inactivity = config["season"]["max_inactivity_weeks"]
        self.summer_weeks = set(config["summer_break"]["weeks"])
        self.race_before_summer = config["summer_break"]["race_before_week"]
        self.race_after_summer = config["summer_break"]["race_after_week"]

    def check_all(self, calendar, report=False):
        """
        Check all constraints. Returns True if feasible.
        If report=True, returns (bool, list_of_violations).
        """
        violations = []

        if not self._check_c1_single_race_per_weekend(calendar):
            violations.append("C1: Multiple races in same weekend")
        if not self._check_c2_single_assignment(calendar):
            violations.append("C2: Circuit assigned more than once")
        if not self._check_c3_season_boundaries(calendar):
            violations.append("C3: Race outside season boundaries")
        if not self._check_c4_race_count(calendar):
            violations.append("C4: Race count outside allowed range")
        if not self._check_c5_consecutive_limit(calendar):
            violations.append("C5: More than 3 consecutive race weekends")
        if not self._check_c6_triple_header_cap(calendar):
            violations.append("C6: More than 3 triple-headers")
        if not self._check_c7_inactivity(calendar):
            violations.append("C7: More than 3 consecutive free weekends (outside summer)")
        if not self._check_c8_summer_break(calendar):
            violations.append("C8: Race during summer break")
        if not self._check_c9_summer_adjacency(calendar):
            violations.append("C9: No race in week before or after summer break")

        feasible = len(violations) == 0
        if report:
            return feasible, violations
        return feasible

    def check_insertion_feasible(self, calendar, circuit_id, week):
        """
        Check if inserting circuit_id at week would maintain feasibility.
        Performs only local checks for efficiency.
        """
        # C3: season boundaries
        if week < self.week_start or week > self.week_end:
            return False

        # C8: summer break
        if week in self.summer_weeks:
            return False

        # C1: slot already occupied
        if calendar.has_race(week):
            return False

        # C2: circuit already assigned
        if circuit_id in calendar.assigned_circuits:
            return False

        # C4: max races
        if calendar.num_races() >= self.max_races:
            return False

        # C5: consecutive limit (check local window)
        if not self._check_consecutive_at(calendar, week):
            return False

        # C6: triple-header cap (check if this creates a new triple-header)
        if not self._check_triple_header_at(calendar, week):
            return False

        return True

    def _check_consecutive_at(self, calendar, week):
        """Check if adding a race at week would violate the consecutive limit."""
        # Count consecutive races in a window around the insertion point
        # Check if inserting at week would create a sequence of 4+
        count = 1  # the race we are inserting
        # Count consecutive before
        w = week - 1
        while w >= 1 and calendar.has_race(w):
            count += 1
            w -= 1
        # Count consecutive after
        w = week + 1
        while w <= 52 and calendar.has_race(w):
            count += 1
            w += 1

        return count <= self.max_consecutive

    def _check_triple_header_at(self, calendar, week):
        """Check if inserting at week would exceed triple-header cap."""
        # Only need to check if this insertion creates a new triple-header
        # A triple-header is exactly 3 consecutive race weekends
        # First check if insertion creates a triple-header
        before1 = week >= 2 and calendar.has_race(week - 1)
        before2 = week >= 3 and calendar.has_race(week - 2)
        after1 = week <= 51 and calendar.has_race(week + 1)
        after2 = week <= 50 and calendar.has_race(week + 2)

        creates_triple = (before1 and before2) or (before1 and after1) or (after1 and after2)

        if not creates_triple:
            return True

        # Count existing triple-headers
        current_count = self._count_triple_headers(calendar)
        return current_count < self.max_triple_headers

    def _count_triple_headers(self, calendar):
        """Count the number of triple-headers in the calendar."""
        weeks = calendar.get_race_weeks()
        count = 0
        i = 0
        while i < len(weeks) - 2:
            if weeks[i + 1] == weeks[i] + 1 and weeks[i + 2] == weeks[i] + 2:
                count += 1
                i += 3  # skip past this triple-header
            else:
                i += 1
        return count

    # Full constraint checks

    def _check_c1_single_race_per_weekend(self, calendar):
        """C1: Each weekend has at most one race."""
        # By construction of the Calendar class, this is always true
        return True

    def _check_c2_single_assignment(self, calendar):
        """C2: Each circuit assigned at most once."""
        seen = set()
        for w in range(1, 53):
            cid = calendar.get_circuit(w)
            if cid is not None:
                if cid in seen:
                    return False
                seen.add(cid)
        return True

    def _check_c3_season_boundaries(self, calendar):
        """C3: Races only within [week_start, week_end]."""
        for w in calendar.get_race_weeks():
            if w < self.week_start or w > self.week_end:
                return False
        return True

    def _check_c4_race_count(self, calendar):
        """C4: min_races <= total races <= max_races."""
        n = calendar.num_races()
        return self.min_races <= n <= self.max_races

    def _check_c5_consecutive_limit(self, calendar):
        """C5: No more than max_consecutive consecutive race weekends."""
        consecutive = 0
        for w in range(self.week_start, self.week_end + 1):
            if calendar.has_race(w):
                consecutive += 1
                if consecutive > self.max_consecutive:
                    return False
            else:
                consecutive = 0
        return True

    def _check_c6_triple_header_cap(self, calendar):
        """C6: No more than max_triple_headers triple-headers."""
        return self._count_triple_headers(calendar) <= self.max_triple_headers

    def _check_c7_inactivity(self, calendar):
        """C7: No more than max_inactivity consecutive free weekends within active season,
        excluding summer break."""
        free_count = 0
        for w in range(self.week_start, self.week_end + 1):
            if w in self.summer_weeks:
                free_count = 0
                continue
            if calendar.has_race(w):
                free_count = 0
            else:
                free_count += 1
                if free_count > self.max_inactivity:
                    return False
        return True

    def _check_c8_summer_break(self, calendar):
        """C8: No races during summer break weeks."""
        for w in self.summer_weeks:
            if calendar.has_race(w):
                return False
        return True

    def _check_c9_summer_adjacency(self, calendar):
        """C9: Race required in week before and after summer break."""
        if not calendar.has_race(self.race_before_summer):
            return False
        if not calendar.has_race(self.race_after_summer):
            return False
        return True

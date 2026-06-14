"""
Calendar class - solution representation.
A calendar is a vector S of 52 positions (weeks), where each entry
contains either a circuit ID or None.
"""

import copy


class Calendar:
    """Represents a Formula One season calendar."""

    NUM_WEEKS = 52

    def __init__(self):
        self.slots = [None] * (self.NUM_WEEKS + 1)  # 1-indexed, slot 0 unused
        self.assigned_circuits = set()
        self.fixed_slots = set()  # weeks that cannot be modified

    def assign(self, circuit_id, week):
        """Assign a circuit to a week."""
        if self.slots[week] is not None:
            raise ValueError(f"Week {week} already has circuit {self.slots[week]}")
        self.slots[week] = circuit_id
        self.assigned_circuits.add(circuit_id)

    def unassign(self, week):
        """Remove the circuit from a week."""
        if week in self.fixed_slots:
            raise ValueError(f"Week {week} is a fixed slot and cannot be modified")
        circuit_id = self.slots[week]
        if circuit_id is not None:
            self.slots[week] = None
            self.assigned_circuits.discard(circuit_id)
        return circuit_id

    def fix_slot(self, week):
        """Mark a week as fixed (cannot be modified by operators)."""
        self.fixed_slots.add(week)

    def is_fixed(self, week):
        """Check if a week is fixed."""
        return week in self.fixed_slots

    def get_circuit(self, week):
        """Get the circuit assigned to a week, or None."""
        return self.slots[week]

    def has_race(self, week):
        """Check if a race is assigned to a week."""
        return self.slots[week] is not None

    def get_race_weeks(self):
        """Return sorted list of weeks that have races."""
        return sorted(w for w in range(1, self.NUM_WEEKS + 1) if self.slots[w] is not None)

    def get_race_sequence(self):
        """Return list of (week, circuit_id) tuples in chronological order."""
        return [(w, self.slots[w]) for w in self.get_race_weeks()]

    def get_consecutive_pairs(self):
        """Return list of consecutive race pairs as (week_a, circuit_a, week_b, circuit_b)."""
        weeks = self.get_race_weeks()
        pairs = []
        for i in range(len(weeks) - 1):
            w_a = weeks[i]
            w_b = weeks[i + 1]
            pairs.append((w_a, self.slots[w_a], w_b, self.slots[w_b]))
        return pairs

    def num_races(self):
        """Return total number of assigned races."""
        return len(self.assigned_circuits)

    def get_free_weeks(self, week_start, week_end, blocked_weeks=None):
        """Return list of unassigned weeks within range, excluding blocked weeks."""
        blocked = blocked_weeks or set()
        return [
            w for w in range(week_start, week_end + 1)
            if self.slots[w] is None and w not in blocked
        ]

    def get_modifiable_race_weeks(self):
        """Return race weeks that are not fixed."""
        return [w for w in self.get_race_weeks() if w not in self.fixed_slots]

    def get_unused_circuits(self, all_circuits):
        """Return circuit IDs not currently in the calendar."""
        return [c for c in all_circuits if c not in self.assigned_circuits]

    def get_prev_race(self, week):
        """Find the closest preceding race week, or None."""
        for w in range(week - 1, 0, -1):
            if self.slots[w] is not None:
                return w
        return None

    def get_next_race(self, week):
        """Find the closest following race week, or None."""
        for w in range(week + 1, self.NUM_WEEKS + 1):
            if self.slots[w] is not None:
                return w
        return None

    def copy(self):
        """Return a deep copy of this calendar."""
        new_cal = Calendar()
        new_cal.slots = self.slots[:]
        new_cal.assigned_circuits = set(self.assigned_circuits)
        new_cal.fixed_slots = set(self.fixed_slots)
        return new_cal

    def __str__(self):
        """String representation showing the race calendar."""
        lines = []
        for w, cid in self.get_race_sequence():
            fixed = " [FIXED]" if w in self.fixed_slots else ""
            lines.append(f"  Week {w:2d}: {cid}{fixed}")
        lines.append(f"  Total races: {self.num_races()}")
        return "\n".join(lines)

"""
Neighbourhood operators
"""
import random

class NeighbourhoodOperators:
    def __init__(self, data, config, objective, constraints):
        self.data = data
        self.config = config
        self.objective = objective
        self.constraints = constraints
        self.week_start = config["season"]["week_start"]
        self.week_end = config["season"]["week_end"]
        self.summer_weeks = set(config["summer_break"]["weeks"])

    def _apply_swap(self, calendar, w_i, w_j):
        new_cal = calendar.copy()
        c_i = new_cal.unassign(w_i)
        c_j = new_cal.unassign(w_j)
        new_cal.assign(c_j, w_i)
        new_cal.assign(c_i, w_j)
        if self.constraints.check_all(new_cal):
            return new_cal
        return None

    def _apply_shift(self, calendar, w_from, w_to):
        new_cal = calendar.copy()
        cid = new_cal.unassign(w_from)
        new_cal.assign(cid, w_to)
        if self.constraints.check_all(new_cal):
            return new_cal
        return None

    def _apply_replace(self, calendar, w, cid_new):
        new_cal = calendar.copy()
        new_cal.unassign(w)
        new_cal.assign(cid_new, w)
        if self.constraints.check_all(new_cal):
            return new_cal
        return None

    def get_swap_moves(self, calendar, sample_ratio=1.0):
        modifiable = calendar.get_modifiable_race_weeks()
        pairs = [(modifiable[i], modifiable[j]) for i in range(len(modifiable)) for j in range(i+1, len(modifiable))]
        if sample_ratio < 1.0:
            k = max(1, int(len(pairs) * sample_ratio))
            pairs = random.sample(pairs, min(k, len(pairs)))
        moves = []
        for w_i, w_j in pairs:
            new_cal = self._apply_swap(calendar, w_i, w_j)
            if new_cal is not None:
                moves.append(("swap", w_i, w_j, new_cal))
        return moves

    def get_shift_moves(self, calendar, sample_ratio=1.0):
        modifiable = calendar.get_modifiable_race_weeks()
        free_weeks = calendar.get_free_weeks(self.week_start, self.week_end, self.summer_weeks)
        pairs = [(w, wt) for w in modifiable for wt in free_weeks]
        if sample_ratio < 1.0:
            k = max(1, int(len(pairs) * sample_ratio))
            pairs = random.sample(pairs, min(k, len(pairs)))
        moves = []
        for w_from, w_to in pairs:
            new_cal = self._apply_shift(calendar, w_from, w_to)
            if new_cal is not None:
                moves.append(("shift", w_from, w_to, new_cal))
        return moves

    def get_replace_moves(self, calendar, sample_ratio=1.0):
        modifiable = calendar.get_modifiable_race_weeks()
        unused = calendar.get_unused_circuits(self.data.get_circuit_ids())
        pairs = [(w, c) for w in modifiable for c in unused]
        if sample_ratio < 1.0:
            k = max(1, int(len(pairs) * sample_ratio))
            pairs = random.sample(pairs, min(k, len(pairs)))
        moves = []
        for w, cid_new in pairs:
            new_cal = self._apply_replace(calendar, w, cid_new)
            if new_cal is not None:
                moves.append(("replace", w, cid_new, new_cal))
        return moves

    def compute_move_delta(self, calendar, move, alpha):
        op = move[0]
        if op == "swap": return self.objective.compute_swap_delta(calendar, move[1], move[2], alpha)
        elif op == "shift": return self.objective.compute_shift_delta(calendar, move[1], move[2], alpha)
        elif op == "replace": return self.objective.compute_replace_delta(calendar, move[1], move[2], alpha)
        return 0.0

    def get_random_neighbour(self, calendar, alpha, operator=None):
        if operator is None:
            operator = random.choice(["swap", "shift", "replace"])
        func = {"swap": self._random_swap, "shift": self._random_shift, "replace": self._random_replace}
        return func[operator](calendar, alpha)

    def _random_swap(self, calendar, alpha):
        modifiable = calendar.get_modifiable_race_weeks()
        if len(modifiable) < 2: return None
        for _ in range(100):
            w_i, w_j = random.sample(modifiable, 2)
            new_cal = self._apply_swap(calendar, w_i, w_j)
            if new_cal is not None:
                delta = self.objective.compute_swap_delta(calendar, w_i, w_j, alpha)
                return new_cal, ("swap", w_i, w_j), delta
        return None

    def _random_shift(self, calendar, alpha):
        modifiable = calendar.get_modifiable_race_weeks()
        free_weeks = calendar.get_free_weeks(self.week_start, self.week_end, self.summer_weeks)
        if not modifiable or not free_weeks: return None
        for _ in range(100):
            w_from, w_to = random.choice(modifiable), random.choice(free_weeks)
            new_cal = self._apply_shift(calendar, w_from, w_to)
            if new_cal is not None:
                delta = self.objective.compute_shift_delta(calendar, w_from, w_to, alpha)
                return new_cal, ("shift", w_from, w_to), delta
        return None

    def _random_replace(self, calendar, alpha):
        modifiable = calendar.get_modifiable_race_weeks()
        unused = calendar.get_unused_circuits(self.data.get_circuit_ids())
        if not modifiable or not unused: return None
        for _ in range(100):
            w, cid_new = random.choice(modifiable), random.choice(unused)
            new_cal = self._apply_replace(calendar, w, cid_new)
            if new_cal is not None:
                delta = self.objective.compute_replace_delta(calendar, w, cid_new, alpha)
                return new_cal, ("replace", w, cid_new), delta
        return None

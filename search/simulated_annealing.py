"""Simulated Annealing with adaptive operator weighting."""
import math, random, time

class SimulatedAnnealing:
    OPERATORS = ["swap", "shift", "replace"]

    def __init__(self, objective, neighbours, config):
        self.objective = objective
        self.neighbours = neighbours
        sa = config["metaheuristics"]["simulated_annealing"]
        self.acceptance_rate = sa["initial_acceptance_rate"]
        self.cooling_rate = sa["cooling_rate"]
        self.iterations_per_temp = sa["iterations_per_temperature"]
        self.min_temp = sa["min_temperature"]
        self.max_reheats = sa["max_reheats"]
        self.stagnation_limit = sa["stagnation_limit"]

    def search(self, calendar, alpha):
        start_time = time.time()
        current = calendar.copy()
        current_obj = self.objective.evaluate(current, alpha)
        best, best_obj = current.copy(), current_obj
        op_success = {op: 1 for op in self.OPERATORS}
        op_attempts = {op: 1 for op in self.OPERATORS}
        t0 = self._calibrate_temperature(current, alpha)
        temp = t0
        log = [{"iteration": 0, "objective": current_obj, "best": best_obj, "temperature": temp}]
        reheats, stagnation, iteration = 0, 0, 0
        while temp > self.min_temp:
            improved_at_temp = False
            for _ in range(self.iterations_per_temp):
                iteration += 1
                operator = self._select_operator(op_success, op_attempts, 0.1)
                result = self.neighbours.get_random_neighbour(current, alpha, operator)
                if result is None:
                    op_attempts[operator] += 1
                    continue
                candidate, move, delta = result
                op_attempts[operator] += 1
                if delta <= 0 or random.random() < math.exp(-delta / temp):
                    current, current_obj = candidate, current_obj + delta
                    if delta < 0: op_success[operator] += 1
                    if current_obj < best_obj:
                        best, best_obj = current.copy(), current_obj
                        improved_at_temp = True
                        stagnation = 0
                if iteration % 50 == 0:
                    log.append({"iteration": iteration, "objective": current_obj, "best": best_obj, "temperature": temp})
            if not improved_at_temp: stagnation += 1
            if stagnation >= self.stagnation_limit and reheats < self.max_reheats:
                temp, reheats, stagnation = t0 / 2, reheats + 1, 0
            else:
                temp *= self.cooling_rate
        return best, {"log": log, "iterations": iteration, "time_seconds": time.time() - start_time, "reheats": reheats}

    def _select_operator(self, success, attempts, min_prob):
        rates = {op: success[op] / max(attempts[op], 1) for op in self.OPERATORS}
        total = sum(rates.values())
        if total == 0: return random.choice(self.OPERATORS)
        probs = {op: max(rates[op] / total, min_prob) for op in self.OPERATORS}
        tp = sum(probs.values())
        probs = {op: p / tp for op, p in probs.items()}
        r, cum = random.random(), 0.0
        for op in self.OPERATORS:
            cum += probs[op]
            if r <= cum: return op
        return self.OPERATORS[-1]

    def _calibrate_temperature(self, calendar, alpha, sample_size=50):
        deltas = []
        for _ in range(sample_size):
            result = self.neighbours.get_random_neighbour(calendar, alpha)
            if result and result[2] > 0: deltas.append(result[2])
        if not deltas: return 1.0
        return max(-sum(deltas) / len(deltas) / math.log(self.acceptance_rate), 0.01)

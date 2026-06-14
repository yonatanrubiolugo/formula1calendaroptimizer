"""Variable Neighbourhood Search."""
import random, time

class VNS:
    NEIGHBOURHOOD_ORDER = ["swap", "shift", "replace"]

    def __init__(self, objective, neighbours, config):
        self.objective = objective
        self.neighbours = neighbours
        vns = config["metaheuristics"]["vns"]
        self.max_iterations = vns["max_iterations"]
        self.max_restarts = vns["max_restarts"]
        self.perturbation_moves = vns["perturbation_moves"]

    def search(self, calendar, alpha):
        start_time = time.time()
        current = calendar.copy()
        current_obj = self.objective.evaluate(current, alpha)
        best, best_obj = current.copy(), current_obj
        log = [{"iteration": 0, "objective": current_obj, "best": best_obj}]
        iteration, restarts = 0, 0
        while restarts <= self.max_restarts and iteration < self.max_iterations:
            k = 0
            while k < 3 and iteration < self.max_iterations:
                iteration += 1
                op = self.NEIGHBOURHOOD_ORDER[k]
                shaken = self.neighbours.get_random_neighbour(current, alpha, op)
                if shaken is None: k += 1; continue
                local_best, local_obj = self._local_search(shaken[0], alpha, k)
                log.append({"iteration": iteration, "objective": local_obj, "best": best_obj, "neighbourhood": k+1})
                if local_obj < current_obj:
                    current, current_obj, k = local_best, local_obj, 0
                    if current_obj < best_obj: best, best_obj = current.copy(), current_obj
                else: k += 1
            restarts += 1
            if restarts <= self.max_restarts:
                current = self._perturb(best, alpha)
                current_obj = self.objective.evaluate(current, alpha)
        return best, {"log": log, "iterations": iteration, "time_seconds": time.time() - start_time, "restarts": restarts}

    def _local_search(self, calendar, alpha, k):
        current, current_obj = calendar.copy(), self.objective.evaluate(calendar, alpha)
        improved = True
        while improved:
            improved = False
            op = self.NEIGHBOURHOOD_ORDER[k]
            ratio = {0: 0.5, 1: 0.3, 2: 0.3}[k]
            moves = {"swap": self.neighbours.get_swap_moves, "shift": self.neighbours.get_shift_moves, "replace": self.neighbours.get_replace_moves}[op](current, ratio)
            best_cal, best_delta = None, 0.0
            for mt, p1, p2, nc in moves:
                delta = self.neighbours.compute_move_delta(current, (mt, p1, p2), alpha)
                if delta < best_delta: best_cal, best_delta = nc, delta
            if best_cal is not None:
                current, current_obj, improved = best_cal, current_obj + best_delta, True
        return current, current_obj

    def _perturb(self, calendar, alpha):
        p = calendar.copy()
        for _ in range(self.perturbation_moves):
            r = self.neighbours.get_random_neighbour(p, alpha)
            if r: p = r[0]
        return p

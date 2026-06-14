"""Tabu Search"""
import random, time
from collections import deque

class TabuSearch:
    def __init__(self, objective, neighbours, config):
        self.objective = objective
        self.neighbours = neighbours
        ts = config["metaheuristics"]["tabu_search"]
        self.tabu_tenure = ts["tabu_tenure"]
        self.max_iterations = ts["max_iterations"]
        self.base_sample_ratio = ts["neighbourhood_sample_ratio"]
        self.stagnation_limit = ts["stagnation_limit"]

    def search(self, calendar, alpha):
        start_time = time.time()
        current = calendar.copy()
        current_obj = self.objective.evaluate(current, alpha)
        best, best_obj = current.copy(), current_obj
        tabu_list = deque(maxlen=self.tabu_tenure)
        frequency = {}
        stagnation, sample_ratio = 0, self.base_sample_ratio
        log = [{"iteration": 0, "objective": current_obj, "best": best_obj}]
        for iteration in range(1, self.max_iterations + 1):
            candidates = (self.neighbours.get_swap_moves(current, sample_ratio)
                        + self.neighbours.get_shift_moves(current, sample_ratio)
                        + self.neighbours.get_replace_moves(current, sample_ratio))
            if not candidates: break
            best_cand, best_delta, best_move = None, float("inf"), None
            for move_type, p1, p2, new_cal in candidates:
                move_desc = (move_type, p1, p2)
                is_tabu = move_desc in tabu_list
                delta = self.neighbours.compute_move_delta(current, move_desc, alpha)
                if stagnation > self.stagnation_limit // 2:
                    delta += frequency.get(move_desc, 0) * 0.001
                if is_tabu and (current_obj + delta) >= best_obj: continue
                if delta < best_delta:
                    best_cand, best_delta, best_move = new_cal, delta, move_desc
            if best_cand is None:
                stagnation += 1
                if stagnation >= self.stagnation_limit: break
                continue
            current, current_obj = best_cand, current_obj + best_delta
            tabu_list.append(best_move)
            frequency[best_move] = frequency.get(best_move, 0) + 1
            if current_obj < best_obj:
                best, best_obj, stagnation = current.copy(), current_obj, 0
                sample_ratio = min(self.base_sample_ratio * 1.5, 1.0)
            else:
                stagnation += 1
                sample_ratio = self.base_sample_ratio
            log.append({"iteration": iteration, "objective": current_obj, "best": best_obj})
            if stagnation >= self.stagnation_limit: break
        return best, {"log": log, "iterations": iteration, "time_seconds": time.time() - start_time}

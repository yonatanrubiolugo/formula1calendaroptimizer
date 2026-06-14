"""
Objective function module.
Computes carbon footprint and economic benefit for a calendar.
Supports full evaluation and incremental delta computation for operators.
"""


class ObjectiveFunction:
    """Evaluates the objective function for a given calendar."""

    def __init__(self, data, config):
        self.data = data
        self.factor_air = config["emission_factors"]["air_kg_co2_per_km"]
        self.factor_land = config["emission_factors"]["land_kg_co2_per_km"]
        # Normalization bounds
        norm = config["normalization"]
        self.carbon_min = norm["carbon_min"]
        self.carbon_max = norm["carbon_max"]
        self.benefit_min = norm["benefit_min"]
        self.benefit_max = norm["benefit_max"]
        self.carbon_range = self.carbon_max - self.carbon_min
        self.benefit_range = self.benefit_max - self.benefit_min
        self._build_name_mappings()

    def _build_name_mappings(self):
        # Explicit overrides: circuit name in CIRCUITS.csv -> name in distance matrices
        CC_OVERRIDES = {
            "Autodromo Hermanos Rodriguez": "Autódromo Hermanos Rodríguez",
            "Autodromo Jose Carlos Pace": "Interlagos",
            "Circuit of the Americas": "COTA",
            "Korean International Circuit": "Korean Int'l Circuit",
        }
        HQ_CIRCUIT_OVERRIDES = {
            "Autodromo Hermanos Rodriguez": "Hermanos Rodriguez",
            "Autodromo Jose Carlos Pace": "Interlagos",
            "Circuit of the Americas": "COTA",
            "Korean International Circuit": "Korean Int'l Circuit",
        }
        TEAM_OVERRIDES = {
            "Visa Cash App Racing Bulls Formula One Team": "RB (VCARB)",
            "Audi Revolut F1 Team": "Audi (Sauber)",
            "Formula One Group": "F1 Group",
        }

        self.circuit_id_to_cc_name = {}   # for circuit-to-circuit matrices
        self.circuit_id_to_hq_name = {}   # for HQ-to-circuit matrices
        self.team_id_to_matrix_name = {}

        # Collect matrix names
        cc_names = set()
        for (origin, dest) in self.data.air_distances:
            cc_names.add(origin)
            cc_names.add(dest)

        hq_circuit_names = set()
        hq_team_names = set()
        for (team, circuit) in self.data.hq_air_distances:
            hq_team_names.add(team)
            hq_circuit_names.add(circuit)

        # Map circuits
        for cid, cinfo in self.data.circuits.items():
            name = cinfo["name"]
            city = cinfo["city"]

            # Circuit-to-circuit mapping
            if name in CC_OVERRIDES and CC_OVERRIDES[name] in cc_names:
                self.circuit_id_to_cc_name[cid] = CC_OVERRIDES[name]
            else:
                for mname in cc_names:
                    if mname.lower() in name.lower() or name.lower() in mname.lower():
                        self.circuit_id_to_cc_name[cid] = mname
                        break
                    if mname.lower() in city.lower() or city.lower() in mname.lower():
                        self.circuit_id_to_cc_name[cid] = mname
                        break

            # HQ-to-circuit mapping
            if name in HQ_CIRCUIT_OVERRIDES and HQ_CIRCUIT_OVERRIDES[name] in hq_circuit_names:
                self.circuit_id_to_hq_name[cid] = HQ_CIRCUIT_OVERRIDES[name]
            else:
                for mname in hq_circuit_names:
                    if mname.lower() in name.lower() or name.lower() in mname.lower():
                        self.circuit_id_to_hq_name[cid] = mname
                        break
                    if mname.lower() in city.lower() or city.lower() in mname.lower():
                        self.circuit_id_to_hq_name[cid] = mname
                        break

        # Map teams
        for tid, tinfo in self.data.teams.items():
            tname = tinfo["name"]
            if tname in TEAM_OVERRIDES and TEAM_OVERRIDES[tname] in hq_team_names:
                self.team_id_to_matrix_name[tid] = TEAM_OVERRIDES[tname]
            else:
                for mname in hq_team_names:
                    if mname.lower() in tname.lower() or tname.lower() in mname.lower():
                        self.team_id_to_matrix_name[tid] = mname
                        break

        # Warn about unmapped entities
        for cid in self.data.circuits:
            if cid not in self.circuit_id_to_cc_name:
                print(f"  WARNING: {cid} ({self.data.circuits[cid]['name']}) unmapped in circuit-to-circuit matrix!")
            if cid not in self.circuit_id_to_hq_name:
                print(f"  WARNING: {cid} ({self.data.circuits[cid]['name']}) unmapped in HQ matrix!")
        for tid in self.data.teams:
            if tid not in self.team_id_to_matrix_name:
                print(f"  WARNING: {tid} ({self.data.teams[tid]['name']}) unmapped in HQ matrix!")

    def _get_circuit_pair_carbon(self, circuit_id_a, circuit_id_b):
        name_a = self.circuit_id_to_cc_name.get(circuit_id_a)
        name_b = self.circuit_id_to_cc_name.get(circuit_id_b)
        if name_a is None or name_b is None:
            return 0.0
        air = self.data.air_distances.get((name_a, name_b), 0.0)
        land = self.data.land_distances.get((name_a, name_b), 0.0)
        return air * self.factor_air + land * self.factor_land

    def _get_circuit_pair_distances(self, circuit_id_a, circuit_id_b):
        name_a = self.circuit_id_to_cc_name.get(circuit_id_a)
        name_b = self.circuit_id_to_cc_name.get(circuit_id_b)
        if name_a is None or name_b is None:
            return 0.0, 0.0
        return (self.data.air_distances.get((name_a, name_b), 0.0),
                self.data.land_distances.get((name_a, name_b), 0.0))

    def _get_hq_circuit_carbon(self, team_id, circuit_id):
        team_name = self.team_id_to_matrix_name.get(team_id)
        circuit_name = self.circuit_id_to_hq_name.get(circuit_id)
        if team_name is None or circuit_name is None:
            return 0.0
        air = self.data.hq_air_distances.get((team_name, circuit_name), 0.0)
        land = self.data.hq_land_distances.get((team_name, circuit_name), 0.0)
        return air * self.factor_air + land * self.factor_land

    def _get_hq_circuit_distances(self, team_id, circuit_id):
        team_name = self.team_id_to_matrix_name.get(team_id)
        circuit_name = self.circuit_id_to_hq_name.get(circuit_id)
        if team_name is None or circuit_name is None:
            return 0.0, 0.0
        return (self.data.hq_air_distances.get((team_name, circuit_name), 0.0),
                self.data.hq_land_distances.get((team_name, circuit_name), 0.0))

    def compute_transition_carbon(self, circuit_a, circuit_b, week_a, week_b, team_id):
        if week_b == week_a + 1:
            return self._get_circuit_pair_carbon(circuit_a, circuit_b)
        else:
            return (self._get_hq_circuit_carbon(team_id, circuit_a) +
                    self._get_hq_circuit_carbon(team_id, circuit_b))

    def compute_total_carbon(self, calendar):
        pairs = calendar.get_consecutive_pairs()
        team_ids = self.data.get_team_ids()
        total = 0.0
        for w_a, c_a, w_b, c_b in pairs:
            for tid in team_ids:
                total += self.compute_transition_carbon(c_a, c_b, w_a, w_b, tid)
        return total

    def compute_total_benefit(self, calendar):
        total = 0.0
        for w, cid in calendar.get_race_sequence():
            total += self.data.get_benefit(cid)
        return total

    def evaluate(self, calendar, alpha):
        """
        Normalized objective function.
        Minimize: alpha * carbon_norm + (1-alpha) * (1 - benefit_norm)
        Both terms in [0, 1], so alpha controls the trade-off meaningfully.
        """
        carbon = self.compute_total_carbon(calendar)
        benefit = self.compute_total_benefit(calendar)
        if benefit == 0:
            return float("inf")
        carbon_norm = (carbon - self.carbon_min) / self.carbon_range
        benefit_norm = (benefit - self.benefit_min) / self.benefit_range
        return alpha * carbon_norm + (1 - alpha) * (1 - benefit_norm)

    def compute_marginal_carbon(self, calendar, circuit_id, week, team_ids):
        w_prev = calendar.get_prev_race(week)
        w_next = calendar.get_next_race(week)
        delta = 0.0
        for tid in team_ids:
            if w_prev is not None and w_next is not None:
                delta -= self.compute_transition_carbon(
                    calendar.get_circuit(w_prev), calendar.get_circuit(w_next), w_prev, w_next, tid)
            if w_prev is not None:
                delta += self.compute_transition_carbon(
                    calendar.get_circuit(w_prev), circuit_id, w_prev, week, tid)
            if w_next is not None:
                delta += self.compute_transition_carbon(
                    circuit_id, calendar.get_circuit(w_next), week, w_next, tid)
        return delta

    # ---- Incremental delta evaluation for operators ----

    def compute_swap_delta(self, calendar, w_i, w_j, alpha):
        team_ids = self.data.get_team_ids()
        c_i = calendar.get_circuit(w_i)
        c_j = calendar.get_circuit(w_j)
        old_carbon = 0.0
        new_carbon = 0.0
        for tid in team_ids:
            w_prev_i = calendar.get_prev_race(w_i)
            w_next_i = calendar.get_next_race(w_i)
            w_prev_j = calendar.get_prev_race(w_j)
            w_next_j = calendar.get_next_race(w_j)
            if w_prev_i is not None and w_prev_i != w_j:
                old_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev_i), c_i, w_prev_i, w_i, tid)
                new_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev_i), c_j, w_prev_i, w_i, tid)
            if w_next_i is not None and w_next_i != w_j:
                old_carbon += self.compute_transition_carbon(c_i, calendar.get_circuit(w_next_i), w_i, w_next_i, tid)
                new_carbon += self.compute_transition_carbon(c_j, calendar.get_circuit(w_next_i), w_i, w_next_i, tid)
            if w_prev_j is not None and w_prev_j != w_i:
                old_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev_j), c_j, w_prev_j, w_j, tid)
                new_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev_j), c_i, w_prev_j, w_j, tid)
            if w_next_j is not None and w_next_j != w_i:
                old_carbon += self.compute_transition_carbon(c_j, calendar.get_circuit(w_next_j), w_j, w_next_j, tid)
                new_carbon += self.compute_transition_carbon(c_i, calendar.get_circuit(w_next_j), w_j, w_next_j, tid)
            if w_next_i == w_j:
                old_carbon += self.compute_transition_carbon(c_i, c_j, w_i, w_j, tid)
                new_carbon += self.compute_transition_carbon(c_j, c_i, w_i, w_j, tid)
            elif w_prev_i == w_j:
                old_carbon += self.compute_transition_carbon(c_j, c_i, w_j, w_i, tid)
                new_carbon += self.compute_transition_carbon(c_i, c_j, w_j, w_i, tid)
        # Swap doesn't change benefit (same circuits), only carbon
        return alpha * (new_carbon - old_carbon) / self.carbon_range

    def compute_shift_delta(self, calendar, w_from, w_to, alpha):
        team_ids = self.data.get_team_ids()
        cid = calendar.get_circuit(w_from)
        old_carbon = 0.0
        new_carbon = 0.0
        w_prev = calendar.get_prev_race(w_from)
        w_next = calendar.get_next_race(w_from)
        for tid in team_ids:
            if w_prev is not None:
                old_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev), cid, w_prev, w_from, tid)
            if w_next is not None:
                old_carbon += self.compute_transition_carbon(cid, calendar.get_circuit(w_next), w_from, w_next, tid)
            if w_prev is not None and w_next is not None:
                new_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev), calendar.get_circuit(w_next), w_prev, w_next, tid)
            w_prev2 = calendar.get_prev_race(w_to)
            w_next2 = calendar.get_next_race(w_to)
            if w_prev2 == w_from: w_prev2 = w_prev
            if w_next2 == w_from: w_next2 = w_next
            if w_prev2 is not None and w_next2 is not None:
                old_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev2), calendar.get_circuit(w_next2), w_prev2, w_next2, tid)
            if w_prev2 is not None:
                new_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev2), cid, w_prev2, w_to, tid)
            if w_next2 is not None:
                new_carbon += self.compute_transition_carbon(cid, calendar.get_circuit(w_next2), w_to, w_next2, tid)
        # Shift doesn't change benefit (same circuits), only carbon
        return alpha * (new_carbon - old_carbon) / self.carbon_range

    def compute_replace_delta(self, calendar, week, new_circuit_id, alpha):
        team_ids = self.data.get_team_ids()
        old_cid = calendar.get_circuit(week)
        old_carbon = 0.0
        new_carbon = 0.0
        w_prev = calendar.get_prev_race(week)
        w_next = calendar.get_next_race(week)
        for tid in team_ids:
            if w_prev is not None:
                old_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev), old_cid, w_prev, week, tid)
                new_carbon += self.compute_transition_carbon(calendar.get_circuit(w_prev), new_circuit_id, w_prev, week, tid)
            if w_next is not None:
                old_carbon += self.compute_transition_carbon(old_cid, calendar.get_circuit(w_next), week, w_next, tid)
                new_carbon += self.compute_transition_carbon(new_circuit_id, calendar.get_circuit(w_next), week, w_next, tid)
        delta_carbon = new_carbon - old_carbon
        old_benefit = self.compute_total_benefit(calendar)
        new_benefit = old_benefit - self.data.get_benefit(old_cid) + self.data.get_benefit(new_circuit_id)
        if new_benefit == 0: return float("inf")
        delta_benefit = new_benefit - old_benefit  # positive = benefit increased
        # Normalized: carbon increase is bad, benefit increase is good
        return alpha * delta_carbon / self.carbon_range + (1 - alpha) * (-delta_benefit) / self.benefit_range

    def evaluate_detailed(self, calendar, alpha):
        carbon = self.compute_total_carbon(calendar)
        benefit = self.compute_total_benefit(calendar)
        obj = self.evaluate(calendar, alpha)
        pairs = calendar.get_consecutive_pairs()
        team_ids = self.data.get_team_ids()
        team_carbon = {}
        for tid in team_ids:
            tc = 0.0
            for w_a, c_a, w_b, c_b in pairs:
                tc += self.compute_transition_carbon(c_a, c_b, w_a, w_b, tid)
            team_carbon[tid] = tc
        total_air_km = 0.0
        total_land_km = 0.0
        for w_a, c_a, w_b, c_b in pairs:
            if w_b == w_a + 1:
                air, land = self._get_circuit_pair_distances(c_a, c_b)
                total_air_km += air * len(team_ids)
                total_land_km += land * len(team_ids)
            else:
                for tid in team_ids:
                    air_a, land_a = self._get_hq_circuit_distances(tid, c_a)
                    air_b, land_b = self._get_hq_circuit_distances(tid, c_b)
                    total_air_km += air_a + air_b
                    total_land_km += land_a + land_b
        btb_count = sum(1 for w_a, _, w_b, _ in pairs if w_b == w_a + 1)
        hq_count = sum(1 for w_a, _, w_b, _ in pairs if w_b > w_a + 1)
        return {
            "objective": obj, "alpha": alpha, "carbon_total": carbon,
            "benefit_total": benefit, "carbon_per_team": team_carbon,
            "total_air_km": total_air_km, "total_land_km": total_land_km,
            "back_to_back_transitions": btb_count, "hq_return_transitions": hq_count,
            "num_races": calendar.num_races(),
        }

"""
Data loading module.
Loads circuits, teams, and distance matrices from CSV files.
"""

import csv
import os


class DataLoader:
    """Loads and stores all input data for the F1 calendar optimizer."""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.circuits = {}
        self.teams = {}
        self.air_distances = {}
        self.land_distances = {}
        self.hq_air_distances = {}
        self.hq_land_distances = {}
        self.circuit_names = {}
        self.team_names = {}

    def load_all(self):
        """Load all datasets."""
        self._load_circuits()
        self._load_teams()
        self._load_distance_matrix("air_distance_matrix.csv", self.air_distances)
        self._load_distance_matrix("land_distance_matrix.csv", self.land_distances)
        self._load_hq_matrix("hq_air_distance_matrix.csv", self.hq_air_distances)
        self._load_hq_matrix("hq_land_distance_matrix.csv", self.hq_land_distances)
        return self

    def _load_circuits(self):
        """Load circuits with economic benefit."""
        filepath = os.path.join(self.data_dir, "CIRCUITS.csv")
        with open(filepath, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                cid = row["circuit_id"].strip()
                canon = float(row["circuit_canon"])
                capacity = float(row["circuit_capacity"])
                tv = float(row["tv_estimate"])
                sponsor = float(row["sponsor_estimate"])
                benefit = canon + tv + sponsor

                self.circuits[cid] = {
                    "id": cid,
                    "name": row["circuit_name"].strip(),
                    "city": row["circuit_city"].strip(),
                    "country": row["circuit_country"].strip(),
                    "airport_code": row["circuit_airport_code"].strip(),
                    "distance_to_airport": float(row["distance_a_t_c"]),
                    "capacity": capacity,
                    "canon": canon,
                    "tv_estimate": tv,
                    "sponsor_estimate": sponsor,
                    "benefit": benefit,
                }
                self.circuit_names[cid] = row["circuit_name"].strip()

    def _load_teams(self):
        """Load teams with HQ information."""
        filepath = os.path.join(self.data_dir, "TEAMS.csv")
        with open(filepath, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                tid = row["team_id"].strip()
                self.teams[tid] = {
                    "id": tid,
                    "name": row["team_name"].strip(),
                    "hq": row["team_hq"].strip(),
                    "country": row["team_country"].strip(),
                    "airport_code": row["team_airport_code"].strip(),
                    "distance_to_airport": float(row["distance_a_t_hq"]),
                }
                self.team_names[tid] = row["team_name"].strip()

    def _load_distance_matrix(self, filename, target_dict):
        """Load a circuit-to-circuit distance matrix."""
        filepath = os.path.join(self.data_dir, filename)
        with open(filepath, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)
            col_names = [c.strip() for c in header[1:]]

            for row in reader:
                origin = row[0].strip()
                for j, dest in enumerate(col_names):
                    val = float(row[j + 1])
                    target_dict[(origin, dest)] = val

    def _load_hq_matrix(self, filename, target_dict):
        """Load a HQ-to-circuit distance matrix."""
        filepath = os.path.join(self.data_dir, filename)
        with open(filepath, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)
            col_names = [c.strip() for c in header[1:]]

            for row in reader:
                team = row[0].strip()
                for j, circuit in enumerate(col_names):
                    val = float(row[j + 1])
                    target_dict[(team, circuit)] = val

    def get_circuit_display_name(self, circuit_id):
        """Get the short display name for a circuit from distance matrices."""
        return self.circuit_names.get(circuit_id, circuit_id)

    def get_circuit_ids(self):
        """Return list of all circuit IDs."""
        return list(self.circuits.keys())

    def get_team_ids(self):
        """Return list of all team IDs."""
        return list(self.teams.keys())

    def get_benefit(self, circuit_id):
        """Return economic benefit for a circuit."""
        return self.circuits[circuit_id]["benefit"]

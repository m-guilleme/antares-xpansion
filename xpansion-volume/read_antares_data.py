from configparser import ConfigParser
from pathlib import Path
import numpy as np
from typing import List
import os


class Reservoir:
    """Describes reservoir parameters"""

    weeks_in_year = 52
    hours_in_week = 168
    hours_in_day = 24
    days_in_week = hours_in_week // hours_in_day
    days_in_year = weeks_in_year * days_in_week

    def __init__(
        self,
        dir_study: Path,
        name_area: str,
        tol_fixed_level,
        capa_min,
        capa_max,
        cost_capa,
        scenarios: List[int],
    ) -> None:
        """
        Create a new reservoir.

        Parameters
        ----------
        dir_study:str :
            Path to the Antares study
        name_area:str :
            Name of the area where is located the reservoir

        Returns
        -------
        None
        """

        self.area = name_area
        self.tol_fixed_level = tol_fixed_level
        self.capa_min = capa_min
        self.capa_max = capa_max
        self.cost_capa = cost_capa

        assert tol_fixed_level is not None
        assert capa_min is not None
        assert capa_max is not None
        assert cost_capa is not None

        assert tol_fixed_level >= 0, "tol_fixed_level must be non-negative"
        assert capa_min >= 0, "capa_min must be non-negative"
        assert capa_max >= 0, "capa_max must be non-negative"
        assert capa_max >= capa_min, "capa_max must be greater than or equal to capa_min"
        assert cost_capa >= 0, "cost_capa must be non-negative"

        hydro_ini_file = self.get_hydro_ini_file(dir_study=dir_study)

        self.check_hydro_management(dir_study, hydro_ini_file)

        self.read_capacity(hydro_ini_file=hydro_ini_file)
        self.read_initial_level(dir_study)
        self.read_inflow(dir_study)
        self.read_max_power(dir_study)
        self.read_fixed_traj(dir_study, scenarios)

    def read_max_power(self, dir_study: Path) -> None:
        max_power_data = np.loadtxt(
            dir_study
            / "input"
            / "hydro"
            / "common"
            / "capacity"
            / f"maxpower_{self.area}.txt"
        )
        weekly_energy = max_power_data[: self.days_in_year] * self.hours_in_day
        weekly_energy = weekly_energy.reshape(
            (self.weeks_in_year, self.days_in_week, 4)
        ).sum(axis=1)
        self.weekly_generating = weekly_energy[:, 0]
        self.weekly_pumping = weekly_energy[:, 2]

    def read_inflow(self, dir_study: Path) -> None:
        filename = dir_study / "input" / "hydro" / "series" / f"{self.area}" / "mod.txt"
        if os.path.getsize(filename) > 0:
            daily_inflow = np.loadtxt(
                dir_study / "input" / "hydro" / "series" / f"{self.area}" / "mod.txt"
            )
            daily_inflow = daily_inflow[: self.days_in_year]
            if len(daily_inflow.shape) >= 2:
                n_scenario = daily_inflow.shape[1]
                weekly_inflow = daily_inflow.reshape(
                    (self.weeks_in_year, self.days_in_week, n_scenario)
                ).sum(axis=1)
            else:
                weekly_inflow = np.broadcast_to(
                    np.reshape(daily_inflow, (self.weeks_in_year, self.days_in_week, 1)),
                    (self.weeks_in_year, self.days_in_week, 1000),
                ).sum(axis=1)
        else:
            weekly_inflow = np.zeros((self.weeks_in_year, 1000))        
        self.weekly_inflow = weekly_inflow

    def read_initial_level(self, dir_study: Path) -> None:
        rule_curves = np.loadtxt(
            dir_study
            / "input"
            / "hydro"
            / "common"
            / "capacity"
            / f"reservoir_{self.area}.txt"
        )[:, [0, 2]]
        assert (
            rule_curves[0, 0] == rule_curves[0, 1]
        ), "Initial level is not correctly defined by bottom and upper rule curves"
        initial_level = rule_curves[0, 0]
        with open(dir_study / "settings" / "scenariobuilder.dat", "r") as sb:  # save
            sb_lines = sb.readlines()
            dict_initial_level = {"rand": initial_level}
            for l in sb_lines:
                line = l.split(",")
                if line[0] == "hl":
                    if line[1] == self.area:
                        value = line[2].strip().split(" = ")
                        dict_initial_level[value[0]] = float(value[1])
        self.dict_initial_level = dict_initial_level

    def get_initial_level_scenario(self, scenario: int) -> float:
        if str(scenario) in self.dict_initial_level.keys():
            return self.dict_initial_level[str(scenario)]
        else:
            return self.dict_initial_level["rand"]

    def get_hydro_ini_file(self, dir_study: Path) -> ConfigParser:
        hydro_ini_file = ConfigParser()
        hydro_ini_file.read(dir_study / "input" / "hydro" / "hydro.ini")

        return hydro_ini_file

    def read_capacity(self, hydro_ini_file: ConfigParser) -> None:

        capacity = hydro_ini_file.getfloat("reservoir capacity", self.area)

        self.capacity = capacity

        eff = hydro_ini_file.getfloat("pumping efficiency", self.area)

        self.efficiency = eff

    def read_fixed_traj(self, dir_study: Path, scenarios: List[int]) -> None:
        if self.tol_fixed_level >= 100:
            self.fixed_traj = []
            return

        self.fixed_traj = np.loadtxt(
            dir_study / "user" / "storage_xpansion" / f"ref_traj_{self.area}.txt"
        )
        assert np.all((self.fixed_traj >= 0) & (self.fixed_traj <= 1)), (
            f"fixed_traj for area {self.area} must have values between 0 and 1"
        )
        assert self.fixed_traj.shape[0] == self.weeks_in_year + 1, (
            f"ref_traj for area {self.area} must have {self.weeks_in_year + 1} lines "
            f"(1 initial level + {self.weeks_in_year} weekly levels), "
            f"got {self.fixed_traj.shape[0]}"
        )
        assert self.fixed_traj.shape[1] > max(scenarios), (
            f"ref_traj for area {self.area} must have at least {max(scenarios) + 1} "
            f"columns (one per Monte Carlo year), matching the scenarios used"
        )

    def check_hydro_management(
        self, dir_study: Path, hydro_ini_file: ConfigParser
    ) -> None:
        assert hydro_ini_file["reservoir"].getboolean(self.area)
        if "use water" in hydro_ini_file:
            if self.area in hydro_ini_file["use water"]:
                assert hydro_ini_file["use water"].getboolean(self.area) == False, "Hydro management should be heuristic"
        if "use heuristic" in hydro_ini_file:
            if self.area in hydro_ini_file["use heuristic"]:
                assert hydro_ini_file["use heuristic"].getboolean(self.area) == True, "Hydro management should be heuristic"

        with open(
            dir_study / "input" / "hydro" / "hydro.ini", "w"
        ) as configfile:  # save
            hydro_ini_file.write(configfile)


def get_reservoir(study_path: Path, scenarios: List[int]) -> List[Reservoir]:
    config = ConfigParser()
    config.read(study_path / "user" / "storage_xpansion" / "storage.ini")

    list_reservoir = []
    for name_area in config.sections():
        storage = config[name_area]
        tol_fixed_level = storage.getfloat("tol_fixed_level")
        capa_min = storage.getint("capa_min")
        capa_max = storage.getint("capa_max")
        cost_capa = storage.getint("cost_capa")

        list_reservoir.append(
            Reservoir(
                study_path,
                name_area,
                tol_fixed_level,
                capa_min,
                capa_max,
                cost_capa,
                scenarios,
            )
        )

    return list_reservoir

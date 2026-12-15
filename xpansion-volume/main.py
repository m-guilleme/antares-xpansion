from modify_mps import modify_master, modify_all_subproblems
from read_antares_data import get_reservoir
import argparse
from pathlib import Path
import os
from multiprocessing import freeze_support
import yaml


parser = argparse.ArgumentParser(prog="StorageXpansionAntares")

parser.add_argument("--study_path", required=True, help="Antares study path")
parser.add_argument("--n", help="number of cores", type=int, default=8)

args = parser.parse_args()

study_path = Path(args.study_path)
nb_core = args.n


def last_modified_study(root_dir: Path) -> Path:
    list_dir = os.listdir(root_dir)
    list_of_studies = filter(
        lambda x: os.path.isdir(root_dir / x) and x != "maps", list_dir
    )
    # Sort list of files based on last modification time in ascending order
    sort_studies = sorted(
        list_of_studies,
        key=lambda x: os.path.getmtime(os.path.join(root_dir, x)),
    )
    assert len(sort_studies) > 0, "No problem generation output available"

    last_study = Path(root_dir) / sort_studies[-1]
    return last_study


if __name__ == "__main__":
    freeze_support()

    with open(study_path / "user" / "unsp_xpansion" / "unsp_mean_limit.yml", 'r') as f:
        unsp_mean_limit = yaml.safe_load(f)

    with open(study_path / "user" / "expansion" / "settings.ini", "r") as settings:
        mps_format = True
        lines = settings.readlines()
        for line in lines:
            key = line.split("=")[0].strip()
            val = line.split("=")[1].strip()
            if key == "solver":
                if val == "Xpress":
                    mps_format = False

    simu_path = last_modified_study(study_path / "output")

    output_path = simu_path / "lp"

    scenarios = [
        int(n.split("-")[1]) - 1
        for n in os.listdir(output_path)
        if "-1--optim-nb-1" in n
    ]

    weeks = [
        int(n.split("-")[2])
        for n in os.listdir(output_path)
        if f"problem-{scenarios[0]+1}-" in n
    ]

    list_reservoir = get_reservoir(study_path, scenarios)

    modify_master(
        output_path.as_posix(),
        len(weeks),
        scenarios,
        list_reservoir,
        mps_format,
        unsp_mean_limit,
    )
    modify_all_subproblems(
        list_reservoir, mps_format, output_path, scenarios, weeks, nb_core, unsp_mean_limit
    )

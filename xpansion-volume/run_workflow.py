"""Run the full storage-xpansion workflow (steps 1 to 3 of README.md) on an Antares study
and rename the resulting output directory.

Usage:
    python run_workflow.py <output_name> <study_path> [--xpansion_path PATH] [--n NB_CORE]
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

LAUNCHER_ENV_VAR = "XPANSION_PATH"
DEFAULT_LAUNCHER = "antares-xpansion-launcher"
MODIFY_SCRIPT = Path(__file__).resolve().parent / "main.py"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the storage-xpansion workflow")
    parser.add_argument("output_name", help="name given to the output directory of this run")
    parser.add_argument("study_path", type=Path, help="Antares study path")
    parser.add_argument(
        "--xpansion_path",
        default=os.environ.get(LAUNCHER_ENV_VAR, DEFAULT_LAUNCHER),
        help=f"antares-xpansion launcher (default: ${LAUNCHER_ENV_VAR} if set, "
        f"else {DEFAULT_LAUNCHER} from the PATH)",
    )
    parser.add_argument("--n", type=int, default=8, help="number of cores (default: 8)")
    return parser.parse_args()


def launcher_command(xpansion_path: str) -> list[str]:
    """Accept either the packaged executable or launch.py from the sources."""
    if xpansion_path.endswith(".py") and Path(xpansion_path).is_file():
        return [sys.executable, str(Path(xpansion_path).resolve())]
    executable = shutil.which(xpansion_path)
    if executable is None:
        sys.exit(
            f"Error: launcher '{xpansion_path}' not found, "
            f"use --xpansion_path or set {LAUNCHER_ENV_VAR}"
        )
    return [str(Path(executable).resolve())]


def list_output_dirs(output_root: Path) -> set[Path]:
    if not output_root.is_dir():
        return set()
    return {d for d in output_root.iterdir() if d.is_dir() and d.name != "maps"}


def run_step(title: str, command: list[str]) -> None:
    print(f"--- {title}: {' '.join(command)}", flush=True)
    return_code = subprocess.run(command).returncode
    if return_code != 0:
        sys.exit(f"Error: {title} failed with exit code {return_code}")


def main() -> None:
    args = parse_args()

    study_path = args.study_path.resolve()
    if not study_path.is_dir():
        sys.exit(f"Error: study '{study_path}' not found")
    if args.output_name in ("", ".", "..") or any(c in args.output_name for c in "/\\"):
        sys.exit(f"Error: '{args.output_name}' is not a valid directory name")

    output_root = study_path / "output"
    target = output_root / args.output_name
    if target.exists():
        sys.exit(f"Error: '{target}' already exists")

    launcher = launcher_command(args.xpansion_path)
    study, nb_core = str(study_path), str(args.n)

    dirs_before = list_output_dirs(output_root)
    run_step(
        "Step 1 - problem generation",
        [*launcher, "-i", study, "--step", "problem_generation", "--memory",
         "--antares-n-cpu", nb_core],
    )
    new_dirs = list_output_dirs(output_root) - dirs_before
    if len(new_dirs) != 1:
        sys.exit(
            f"Error: expected exactly one new directory in '{output_root}' after step 1, "
            f"found {sorted(d.name for d in new_dirs)}"
        )
    simulation_dir = new_dirs.pop()

    run_step(
        "Step 2 - storage modification",
        [sys.executable, str(MODIFY_SCRIPT), "--study_path", study, "--n", nb_core],
    )
    run_step(
        "Step 3 - benders",
        [*launcher, "-i", study, "--step", "benders", "-n", nb_core],
    )

    simulation_dir.rename(target)


if __name__ == "__main__":
    main()

# Storage-xpansion Guide

This package enables investment studies using Antares-Xpansion, while modifying the way storage units are handled within the optimization workflow.

It introduces additional constraints and variables to control storage capacity and storage level trajectories during the optimization.

## Storage Configuration

Before running the workflow, you must provide storage configuration files inside your Antares study.

All storage-related files must be placed in the following folder: `user/storage_xpansion`


### 1. `storage.ini`

This file defines the parameters of the storage units to be modified.

Example structure:

```ini
[area]
tol_fixed_level = 2.5
capa_min = 1000
capa_max = 100000000
cost_capa = 0
```
Where:

* `area`: name of the zone containing the storage
* `tol_fixed_level`: allowed deviation from the reference trajectory (in percentage points)
* `capa_min`: minimum storage capacity (in MWh)
* `capa_max`: maximum storage capacity (in MWh)
* `cost_capa`: annual investment cost for storage capacity (in €/MWh)

In practice, the capacity investment variable is mainly used as a degree of freedom to optimize the storage trajectory.
Therefore, setting `cost_capa = 0` is usually more appropriate.

You may add several sections if multiple storage units must be modified.

### 2. `ref_traj_<area>.txt` (one file per storage)

This file defines the reference storage level trajectory used during the optimization for a given storage area.
Each storage declared in `storage.ini` must have a matching reference trajectory file.

File format:
* Values between 0 and 1
* 53 lines:
    * 1 initial storage level
    * 52 weekly storage levels (end of each week)
* Number of columns = number of Monte Carlo years in the Antares study

## Unsupplied Energy Configuration

All configuration files related to unsupplied energy must be placed in the directory: `user/unsp_xpansion`.

### 1. `unsp_mean_limit.yml`

This file defines the maximum allowed *average* unsupplied energy for each area.

Example:

```yaml
area:
  unsp_mean_limit: 4000
```
Where:

* `area`: name of the zone 
* `unsp_mean_limit`: averaged annual limit on unsupplied energy (in MWh), computed over all Monte Carlo years. 

At the end of the optimization, Antares-Xpansion produces a file `PositiveUnsuppliedEnergy.txt` containing the total unsupplied energy (in MWh) aggregated over all Monte Carlo years for each area. The value of `unsp_mean_limit` for `area` corresponds to:
$ \frac{\texttt{PositiveUnsuppliedEnergy.txt(area)}}{\text{number of Monte Carlo years}}$

## Launching the full workflow 
### Required Variables

- **`xpansion_path`**: full path to the `antares-xpansion-launcher.exe` executable  
- **`study_path`**: path to the Antares study  
- **`nb_core`**: number of CPU cores to use  

### Step 1: Problem Generation

```bash
xpansion_path -i study_path --step problem_generation --memory --antares-n-cpu nb_core
```

### Step 2: Modifying storage optimization

```bash
python main.py --study_path study_path --n nb_core
```

### Step 3: Benders Resolution

```bash
xpansion_path -i study_path --step benders -n nb_core
```

## How the Optimization Problems are Modified

The optimization problems are modified using the **Python `xpress` library** to add storage-related variables and constraints.
The modifications affect both the **master problem** and the **sub-problems**, and the `structure.txt` file is updated to include the new variables.

* **Capacity variables** : 
For each zone, a storage capacity variable is added to the master problem and to each sub-problem.
The cost of each capacity variable in the objective function comes from the values provided by the user in `storage.ini`.

* **Storage level variables**:
For each week and scenario, a storage level at the end of the week is added to the master problem.
Each sub-problem receives the corresponding final storage level variable for the start and end of the week.
The final storage level of the last week is fixed to be equal to the initial storage level.

* **Weekly unsupplied energy**  
For each area, week and scenario, a weekly unsupplied energy variable is added to the master problem and to the corresponding sub-problem.  
In each sub-problem, an additional hourly **controlled unsupplied energy** variable is introduced. This controlled variable is constrained to be less than or equal to the original hourly unsupplied energy variable.  
The controlled unsupplied energy keeps the original unsupplied energy cost in the objective function, while the difference between the original and the controlled unsupplied energy is penalized with a cost equal to 10 times the original unsupplied cost.  
The weekly unsupplied energy variable is defined as the sum, over all hours of the week, of the controlled unsupplied energy. Introducing this controlled variable ensures sub-problem feasibility while strongly penalizing violations of the unsupplied energy limit.

* **Constraints in the master problem**:

    * The final storage level of each week must be between the previous week's final level plus inflows minus the maximum generating and the previous week's final level plus inflows plus the maximum pumping.

    * The final storage level cannot exceed the storage capacity.

    * The final storage level must remain within the tolerance of the reference trajectory defined in `storage.ini`.

    * The sum of the weekly unsupplied energy variables over all weeks and scenarios must be less than or equal to the `unsp_mean_limit` for each area multiplied by the number of Monte Carlo years (scenarios).

These changes enable the master problem to optimize storage units’ operation and investment. Unlike standard Antares operation, this optimization is anticipative and can produce an over-optimized solution.
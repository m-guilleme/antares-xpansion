# Balancing Computation

This document explains what balancing is and how to compute it for Antares studies using `balancing`. It covers both the business perspective and practical usage. This document is intended for users familiar with Antares studies.

---

## Business Overview: Understanding Balancing

Balancing consists in adapting the installed thermal capacity of Antares areas so that its **supply matches a target reliability standard**. In practice, it answers the question: *how much capacity should be added, kept, or removed in each area so that the system is neither under-equipped (too much loss of load) nor over-equipped (costly capacity that is not needed)?*

In Antares, balancing acts as a pre-processing step on the study: it adjusts the installed capacities of selected thermal clusters (investment and decommissioning candidates) before the study is used for further analyses. The resulting capacities are written as outputs and can then be applied to the Antares study.

The balance of the system is measured by a reliability indicator, averaged over all Monte Carlo years: **LOLE** (hours/year with unsupplied energy)
, **UNSP_ENERG** (MWh/year of unsupplied energy)
 or **NPCAP_HOURS** (hours/year with a price within 5 of the unsupplied energy cost). Each area of the system has a target **reliability standard** and a tolerance band around it. An indicator above the band signals a lack of capacity, which can be added. An indicator below the band signals excess capacity, which can be removed. An indicator within the band means the area doesn't need to be changed.

## How to use `balancing`

`balancing` is a command-line program that requires the following inputs:

- an **Antares study**
- a mandatory input file **input_balancing.yml** holding parameters of the simulation
- an optional input file **settings.yml** with global technical settings
These files are expected at `<study_root>/user/balancing/`.

## Inputs 

### Inputs balancing

File location: `<study_root>/user/balancing/input_balancing.yml`.

Inputs must at least define one area with one candidate. If an area present in the study is not configured then no action will be taken on it during the process.

| Option | Type | Default | Possible values | Description |
|---|---|---|---|---|
| `reliability_standard_indicator` | string | none (must be set) | `LOLE`, `UNSP_ENERG`, `NPCAP_HOURS` | Reliability indicator used for every area: `LOLE` (hours/year with unsupplied energy), `UNSP_ENERG` (MWh/year of unsupplied energy) or `NPCAP_HOURS` (hours/year with a price within 5 of the unsupplied energy cost). Any other value is rejected. |
| `reliability_standard_dead_band_up` | float | `0.0` | ≥ 0 | Default tolerance above `reliability_standard`, applied to every area that does not define its own. Upper threshold = `reliability_standard + dead_band_up`. |
| `reliability_standard_dead_band_down` | float | `0.0` | ≥ 0 | Default tolerance below `reliability_standard`, applied to every area that does not define its own. Lower threshold = `reliability_standard − dead_band_down`. |
| `areas` | map | — (required) | `<area_name>: {...}` | Areas to balance, one entry per area. Areas of the study that are not listed are ignored. |
| `areas.<area>.reliability_standard` | float | — (required) | ≥ 0 | Target value of the indicator for the area, in the indicator unit (hours/year or MWh/year). |
| `areas.<area>.reliability_standard_dead_band_up` | float | global value | ≥ 0 | Upper tolerance for this area, overrides the global value. |
| `areas.<area>.reliability_standard_dead_band_down` | float | global value | ≥ 0 | Lower tolerance for this area, overrides the global value. |
| `areas.<area>.investment_increment` | float (MW) | — (required) | > 0 | Initial step of INVESTMENT / DISINVESTMENT actions. Reduced by 10% of its initial value each time the area state switches between HIGHER and LOWER, down to 10% of its initial value. |
| `areas.<area>.decommissioning_increment` | float (MW) | — (required) | > 0 | Initial step of DECOMMISSIONING / RECOMMISSIONING actions. Reduced in the same way as `investment_increment`. |
| `areas.<area>.max_oscillation` | integer | `5` | ≥ 1 | Number of changes of direction allowed on a candidate once the increment has reached its minimum. When reached, the area stops acting. |
| `areas.<area>.investment_candidates_to_type` | map | — (required, may be empty `{}`) | `<cluster_name>: <investment_type>` | Thermal clusters of the area that can be invested in, with their type. The type must be defined in `investment_candidates_types`. |
| `areas.<area>.decommissioning_candidates_to_type` | map | — (required, may be empty `{}`) | `<cluster_name>: <decommissioning_type>` | Thermal clusters of the area that can be decommissioned, with their type. The type must be defined in `decommissioning_candidates_types`. |
| `investment_candidates_types` | map | empty | `<type_name>: {...}` | Investment candidate types. |
| `investment_candidates_types.<type>.expansion_potential` | float (MW) | — (required) | ≥ 0 | Maximum installed capacity of the candidate (absolute value, not added to the initial capacity). |
| `investment_candidates_types.<type>.investment_cost` | float (€/MW) | — (required) | ≥ 0 | Investment cost per MW, used in the rentability that selects the candidate. |
| `investment_candidates_types.<type>.fixed_om_costs` | float (€/MW) | — (required) | ≥ 0 | Fixed O&M cost per MW, used in the rentability. |
| `investment_candidates_types.<type>.derating` | float | — (required) | any | Read but not used in the computation yet. |
| `decommissioning_candidates_types` | map | empty | `<type_name>: {...}` | Decommissioning candidate types. |
| `decommissioning_candidates_types.<type>.decommissioning_potential` | float (MW) | — (required) | ≥ 0 (negative is rejected) | Minimum installed capacity of the candidate (absolute value, not subtracted from the initial capacity); rounding to whole units may go up to one unit below it. |
| `decommissioning_candidates_types.<type>.units` | integer | — (required) | > 0 | Number of units of the cluster. Unit capacity = initial capacity / `units`; capacity changes are made in whole units. |
| `decommissioning_candidates_types.<type>.fixed_om_costs` | float (€/MW) | — (required) | ≥ 0 | Fixed O&M cost per MW, used in the rentability. |
| `decommissioning_candidates_types.<type>.decommissioning_cost` | float (€/MW) | `0.0` | ≥ 0 | Decommissioning cost per MW, used in the rentability. |

Here is an example where inputs of `area1` are set:  

```yaml
# value used to compute the upper bound of the balancing criteria
reliability_standard_dead_band_up: 0.5
# value used to compute the lower bound of the balancing criteria
reliability_standard_dead_band_down: 0.5
# which reliability standard indicator to use
reliability_standard_indicator: LOLE # Or NPCAP_HOURS Or UNSP_ENERG

# Parameters dedicated to each area
areas:
  # name of the area
  area1:
    # reliability standard for the area
    reliability_standard: 3.5
    # decrement value of reference used for decommissioning/recommissioning action
    decommissioning_increment: 1000
    # increment value of reference used for investment/disinvestment action
    investment_increment: 500
    # maximum number of oscillation between different action per candidate
    max_oscillation: 10
    # type of cluster for decommissioning cluster candidate
    decommissioning_candidates_to_type:
      # name of cluster: type of candidate to apply
      unprofitable_peak: decom_type
    # type of cluster for investment cluster candidate
    investment_candidates_to_type:
      # name of cluster: type of candidate to apply
      invest_semibase1: semibase_type
      invest_peak: peak_type

# Definition of the cluster candidates type

# decommissioning cluster candidate types
decommissioning_candidates_types:
  # name of the decommissioning type
  decom_type:
    # decommissioning potential that sets the limit of decommissioned capacity
    decommissioning_potential: 0.0
    # initial cost of decommissioning/recommissioning action
    decommissioning_cost: 10000
    # number of units in the cluster
    units: 4
    # fixed O&M cost
    fixed_om_costs: 1000
# investment cluster candidate types
investment_candidates_types:
  # name of the investment type
  semibase_type:
    derating: 0.0
    # expansion potential that sets the limit of invested capacity
    expansion_potential: 4000
    # cost of investment/disinvestment action
    investment_cost: 126000
    # fixed O&M cost
    fixed_om_costs: 0
  peak_type:
    derating: 0.0
    expansion_potential: 3000
    investment_cost: 60000
    fixed_om_costs: 0
```

### Global settings

File location: `<study_root>/user/balancing/settings.yml` (optional).

If the file is absent, all options take their default value. An option left empty or set to `~` also takes its default value. Any key not listed below is rejected with an `Unknown key in the input file` error.

| Option | Type | Default | Possible values | Description |
|---|---|---|---|---|
| `max_iterations` | integer | `30` | ≥ 0 | Maximum number of balancing iterations. Iteration 0 only solves the initial problems, so `max_iterations: 30` allows up to 30 modifications of the system. Computation time grows linearly with this value. |
| `solver` | string | `xpress` | `xpress`, `cbc` (case-insensitive) | Solver used to solve the weekly problems. Any other value is rejected. |
| `problem_format` | string | `OPTIMIZED` | `OPTIMIZED`, `MPS` (case-insensitive) | Storage format of the generated problems. `OPTIMIZED` uses the solver's own format (`.svf` compressed binary with Xpress; falls back to MPS with CBC). `MPS` uses the standard MPS format. |
| `keep_mps` | boolean | `false` | `true`, `false` | If `true`, the initial problems are written to disk in `<study>/output/<run>/initial_problems`, in the format given by `problem_format`. |
| `cache_problems` | boolean | `false` | `true`, `false` | If `true`, problems are written to and read from disk instead of being kept in memory: less memory used, longer computation time. |
| `verbosity` | string | `INFO` | `NONE`, `TRACE`, `DEBUG`, `INFO`, `WARNING`, `ERR`, `FATAL` | Minimum level of the log messages displayed in the console. For example, `WARNING` hides `TRACE`, `DEBUG` and `INFO` messages and shows `WARNING`, `ERR` and `FATAL` ones. |

An example:

```yaml
# All parameters related to general settings when computing balancing.
# Use ~ to fall back on default values (as implemented in C++ code)
# default values are subject to change

max_iterations: 40
# Set the maximum number of iterations authorized for the balancing resolution

solver: xpress
# default: xpress
# possible values are: xpress, cbc

keep_mps: false
# If true, a file (.mps or .svf, see below) for initial problems will be written to disk (location is `<study>/output/<run>/initial_problems`)
# default: false

problem_format: MPS
# Selects the storage format of the generated mathematical problems:
# - OPTIMIZED (default): use underlying solver to write problems in an optimized format to reduce disk space usage and I/O time. The underlying format depends on the solver used.
#   - XPRESS: svf format: compressed binary format.
#   - CBC : Falls back to MPS.
# - MPS: write the problems in MPS format, which is a standard format for mathematical programming problems.
# default: OPTIMIZED
# possible values are: MPS, OPTIMIZED

verbosity: INFO
# Sets the desired level of verbosity of log messages displayed in the console. 
# Setting the verbosity to a given level will allow messages to appear if their level is higher in the list or equal to the level specified.
# For example setting the verbosity to `WARNING` will filter out all messages at the `TRACE`, `DEBUG` or `INFO` level,
# and will pass along all messages at the `WARNING`, `ERR` or `FATAL` level.
# default: INFO
# possible values are: NONE, TRACE, DEBUG, INFO, WARNING, ERR, FATAL

cache_problems: true
# Sets whether to write and read problems from disk to reduce memory use (will increase computation time) 
# default: false
```
### Impact of the inputs: examples

The following examples use the values of the `input_balancing.yml` and `settings.yml` example given in [Inputs](#inputs), with the `LOLE` indicator.

#### `reliability_standard` and dead bands

`reliability_standard: 3.5` with dead bands of 0.5 gives a target band of **[3.0, 4.0]**:

- with an average criteria LOLE of 6.2, the area is HIGHER and capacity is added;
- with an average criteria LOLE of 3.4, the area is VALID and nothing is done;
- with both dead bands set to 0, the area is VALID only at exactly 3.5, so the area likely ends blocked by reaching `max_oscillation`;
- with wider dead bands (for example ±1), the process ends sooner but less precisely.

#### `investment_increment`

With `investment_increment: 500`, an area starting with average criteria at 6.2 after the first iteration could evolve as follows:

| Iteration | Avg criteria | Criteria | Action | Capacity change |
|---|---|---|---|---|
| 0 | 6.2 | HIGHER | none because first iteration | — |
| 1 | 6.2 | HIGHER | INVESTMENT on the most profitable of `invest_semibase1` and `invest_peak` | +500 MW |
| 2 | 4.6 | HIGHER (no switch) | INVESTMENT | +500 MW |
| 3 | 2.4 | LOWER (switch): increment 500 → 450 | DISINVESTMENT | −450 MW |
| 4 | 3.7 | VALID | none for this area | — |

- A **large** increment moves fast but overshoots the target, so the state switches more often.
- A **small** increment (for example 50) needs many iterations to cover a gap of 1,000 MW: at least 20 here, close to the default limit of 30 iterations.

#### `decommissioning_increment` and `units`

Consider `unprofitable_peak` with an initial capacity of 800 MW and `units: 4`, i.e. 200 MW per unit:

- with `decommissioning_increment: 1000`, DECOMMISSIONING targets −200 MW. It is limited to `decommissioning_potential` (0 MW): the 4 units are removed in one step;
- with `decommissioning_increment: 250`, the target is 550 MW, rounded down to 400 MW: 2 units are removed;
- RECOMMISSIONING from 400 MW with an increment of 250 targets 650 MW, rounded up to 800 MW.

#### `expansion_potential`

`expansion_potential` is used as the **maximum installed capacity** of the candidate. With `peak_type` and `expansion_potential: 3000` if the `invest_peak` candidate starts at 0 MW, it can grow up to 3000 MW (six steps of 500 MW).

#### `investment_cost`, `fixed_om_costs` and `decommissioning_cost`

These costs are used when a candidate rentability is computed. If `invest_semibase1` and `invest_peak` earn the same margin, `invest_peak` (`peak_type`, invest cost of 60,000 per MW) has a higher rentability than `invest_semibase1` (`semibase_type`, invest cost of 126,000 per MW) and is selected.

#### `max_oscillation`

Oscillations are only counted once an increment (investment or decommissioning) has reached its minimum (10% of its initial value, i.e. 50 MW for `investment_increment: 500`). 

With `max_oscillation: 10`, an area with a candidate that keeps bouncing between 2.9 h and 4.1 h stops after 10 changes of direction and cannot be further modified;

#### `max_iterations`

Iteration 0 only solves the problems, so `max_iterations: 30` allows up to 30 capacity modifications. Each iteration solves all weekly problems: the computation time grows linearly with this value. The use of `--threads` option can reduce the duration of each iteration.

#### `reliability_standard_indicator`

It changes how the criterion is computed, and therefore the unit of `reliability_standard` and of the dead bands:
- **LOLE**: hours/year with unsupplied energy;
- **UNSP_ENERG**: MWh/year of unsupplied energy;
- **NPCAP_HOURS**: hours/year with a price within 5 of the unsupplied energy cost.

## Outputs

The outputs are several files: **main_balancing_log.txt** **x_balancing_log.txt**, **final_capacities.csv**, **iterations_values_log.csv**, and **final_criteria.csv**.

Outputted files consist of: 

- main log files of the balancing run `main_balancing_log.txt`;
- thread specific log files of the balancing run `x_balancing_log.txt`;
    - ex: `1_balancing_log.txt` contains the log from the 2nd thread;
- a comma-separated values file named `final_capacities.csv`;
    - contains for each candidate cluster of each area their final balanced invested capacity and the capacity change from initial invested capacity;
- a comma-separated values file named `iterations_values_log.csv`;
    - contains the criteria, action and capacity change of selected cluster candidates at each iteration;
- a comma-separated values file named `final_criteria.csv`;
    - contains for each area the criterion target, criterion lower bound, criterion upper bound, final criterion value, their status (OK or not) and the total capacity change.

These files will be created in a timecoded folder located at `<study_root>/output/<YYYYMMDD-hhmm>eco/balancing_logs`. This folder will hold all output files produced by the program.

## Command line usage

### Quick start

1. Open a command line prompt in your Antares-Xpansion install directory (by default it is named `antaresXpansion-x.y.z-<platform>` where `x.y.z` is the version number).
    On Windows, you can launch a command line prompt by typing `cmd` in the path.

2. Run `balancing<.exe>` and specify the path to the Antares study with the `--study` parameter:

    ```cmd
    balancing --study data_test/one_node_base
    ```

### Command line parameters

Other command line parameters can be added to the previous line.

#### `-h, --help`

Show a help message and exit.

#### `--study <path>`

Path to the Antares study.

#### `--threads <number>`

Default value: `1`.

Number of threads that will be used to solve the balancing.

## From economic concept to numerical computation

The executable `balancing` adjusts capacities iteratively for all configured areas of a given Antares study, using a greedy heuristic driven by the rentability of each candidate cluster.

### Initialization

1. Read the study path and the number of threads from the command line (see [Command line usage](#command-line-usage)). Several tasks are performed in parallel on the requested number of threads.
2. Read the inputs from settings.yml and input_balancing.yml (see [Inputs](#inputs)).
3. Using Antares, generate one linear problem per week per Monte-Carlo year.
4. For each candidate cluster `C` of area `A`:
    - in the first problem, collect the indices of the dispatchable production of `C` for each hour. Variable name has the following form: `DispatchableProduction::area<A>::thermalcluster<C>::hour<h>`;
    - in the first problem at hour 0, read the **marginal cost** of `C`, i.e. the coefficient of dispatchable production of `C` in the objective function (it's the same for every hour in every problem);
    - read the upper and lower bounds of the dispatchable production of `C` for each hour in all the problems, then set the **initial installed capacity** of cluster `C` with the largest upper bound found. Finally, store each **upper hourly bound** as the ratio of the upper bound value to the initial installed capacity (1 if installed capacity is null) and each **lower hourly bound** as the ratio of the lower bound value to the respective upper bound. Here is an example for an hour N for a cluster candidate.
    ![Candidate initial state](../../assets/media/balancing/c_initial_state.png)

### Iterative process

#### Summary

```
iteration 0: 
  - solve all problems as they are and compute criteria for each area
iteration k: 
  while some area is not VALID and k ≤ max_iterations:
    - update areas whose criteria has switched
    for each area:
      - choose one action if allowed
      if action picked:
      - choose the best candidate for this action (rentability)
      - modify the installed capacity of the selected candidate
      - update its bounds in every problem
    if no action is found in all areas -> stop
    else
    - solve all problems and compute criteria
```

#### Solving problems and computing criteria

Antares problems are solved by the solver defined in the settings (cbc or xpress). When it's done, the `reliability_standard_indicator` is computed for each area. The indicator of an area is summed over all weekly problems and divided by the number of Monte-Carlo years, which gives a yearly average:

  - **LOLE**: hours/year with unsupplied energy;
  - **UNSP_ENERG**: MWh/year of unsupplied energy;
  - **NPCAP_HOURS**: hours/year with a price within 5 of the unsupplied energy cost.

These averages are compared with the target band defined in the balancing input files to assign a criteria to each area:

```
lower threshold = reliability_standard − reliability_standard_dead_band_down
upper threshold = reliability_standard + reliability_standard_dead_band_up

average < lower threshold → LOWER  (too much capacity)
average > upper threshold → HIGHER (not enough capacity)
otherwise                 → VALID
```
#### Update switching areas

To allow the balancing to converge, each time the criteria of an area switches between HIGHER and LOWER (a VALID state is skipped: the last non-VALID criterion is used), both of its current increments (`investment_increment` and `decommissioning_increment`) are reduced by 10% of their initial value. They never go below 10% of their initial value.
Once this limit is reached, every change of direction on a candidate counts as one oscillation. An area stops acting when one of its candidates reaches `max_oscillation`.

#### Choosing the action

Three factors are used to determine the action to choose:   

  - current cycle;
  - current criteria;
  - feasibility of the action.
  
An area stays in the same **cycle** as its last action (investment or decommissioning). The combination of current cycle and criteria restrain the choice to an ordered list of two possible actions according to the following table.

| Cycle | Criteria HIGHER (add capacity) | Criteria LOWER (remove capacity) |
|---|---|---|
| Investment (last action INVESTMENT/DISINVESTMENT, or no action yet and state HIGHER) | INVESTMENT, RECOMMISSIONING | DISINVESTMENT, DECOMMISSIONING |
| Decommissioning (last action DECOMMISSIONING/RECOMMISSIONING, or no action yet and state LOWER) | RECOMMISSIONING, INVESTMENT | DECOMMISSIONING, DISINVESTMENT |

Then the actions are tested according to their feasibility in the order of the list.
 
| Action | Possible if at least one candidate verifies |
|---|---|
| INVESTMENT | investment candidate with initial installed capacity ≤ installed capacity < `expansion_potential` |
| DISINVESTMENT | investment candidate with installed capacity > initial installed capacity |
| DECOMMISSIONING | decommissioning candidate with `decommissioning_potential` < installed capacity ≤ initial installed capacity |
| RECOMMISSIONING | decommissioning candidate with installed capacity < initial installed capacity |

The first feasible action is picked, if not, a warning is logged and the area is left unchanged.

#### Choosing the candidate

For the candidates of an area concerned by an action the rentability is:

```
rentability = Σ weeks Σ hours (area price_h − marginal cost) × production_h
              − installed capacity × ((investment_cost or decommissioning_cost) + fixed_om_costs)
```
INVESTMENT and DISINVESTMENT consider only investment candidates; DECOMMISSIONING and RECOMMISSIONING consider only decommissioning candidates.
INVESTMENT and RECOMMISSIONING select the candidate with the **highest** rentability. DISINVESTMENT and DECOMMISSIONING select the candidate with the **lowest** rentability.

#### Modifying the capacity

Each selected candidate for an area has its installed capacity modified according to the action to apply.

| Action | New installed capacity |
|---|---|
| INVESTMENT | `min(capacity + current investment increment, expansion_potential)` |
| DISINVESTMENT | `max(capacity − current investment increment, initial capacity)` |
| DECOMMISSIONING | `max(capacity − current decommissioning increment, decommissioning_potential)`, rounded **down** to a whole number of units of `initial capacity / units` |
| RECOMMISSIONING | `min(capacity + current decommissioning increment, initial capacity)`, rounded **up** to a whole number of units |

Rounding by unit allows the new capacity to go below the decommissioning potential.

#### Updating problems bounds

For each selected candidate, their hourly upper bounds and hourly lower bounds of the dispatchable production in the problems are updated by applying the saved ratio on the newly installed capacity.
Example of updating dispatchable production bound of a specific hour in a problem after a decommissioning.
![Updating problems bounds](../../assets/media/balancing/decommissioning.png)

### Stopping

The process stops when all areas have a criteria VALID, when no action is possible in any area, or when `max_iterations` is reached. The system is considered balanced only in the first case.

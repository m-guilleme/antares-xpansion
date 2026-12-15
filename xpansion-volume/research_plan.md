# Investment planning with post-CSR adequacy targets: research plan

## 0. Purpose and ground rules

**Goal.** Make Antares Xpansion find investments where each country of the adequacy patch meets
its adequacy target (EENS, LOLE or NPCAP), **measured after the Curtailment Sharing Rule (CSR)**
and the local matching rule, with price-taking order = DENS.

At present the criteria are computed on the LP solution of the subproblems. That is not what the
business needs: CSR redistributes unsupplied energy between patch countries after the
optimisation, so the LP's per-country ENS is not the quantity being regulated.

**Approach.** Add a *proxy* of the post-CSR criterion as a constraint in the Benders master,
evaluate the true criterion after the run, and refine the proxy step by step. Add an outer
feedback loop only if one-shot calibration proves insufficient.

**Ground rules**

| Rule | Meaning |
|---|---|
| Python first | All method work goes into one Python toolchain (§3). Xpansion's Benders C++ is used as a black box. |
| No Benders development unless justified | §9 lists the only reasons to touch the C++. Each one needs evidence from an experiment. |
| Outer loop last | Use it only when §5.4 shows that one-shot calibration fails. |
| Fast feedback | Every step says which feedback tier answers it (§4). Prefer the cheapest tier that settles the question. |
| Simple proxies first | Each proxy is refined only when a diagnostic shows a measured shortfall. |

---

## 1. Background

### 1.1 Xpansion's Benders

- **Master:** investment variables x (one per candidate, in MW), investment cost Σ I_k x_k, and one
  α variable per subproblem (cost under-approximation). It is an LP, or a MILP when some
  candidates are integer.
- **Subproblems:** one Antares weekly LP per (MC year y, week w), 168 hours, with x fixed.
- **Cuts:** optimality cuts only. Today no feasibility cuts exist: every subproblem is assumed
  feasible, which holds because ENS and spillage make the LPs always feasible.
- **Candidates** are capacities of Antares links. A generation candidate is typically a link
  from a *virtual node* that holds the generation, to the physical area.
- **Existing LP-based outer loop:** on develop it adjusts a single scalar (the minimum investment)
  to meet LP-based LOLE targets. It is useful as a **benchmark** (§5.3), not as a building block.

### 1.2 Adequacy patch and CSR in Antares Simulator

Source: Antares_Simulator, `src/solver/optimisation/post_process_commands.cpp` and
`src/solver/optimisation/adequacy_patch_csr/`.

**DENS (domestic unsupplied energy)**

- It is computed per patch area and hour from the main solve
  (`calculateAreaFlowBalance`, `calculateDensNewAndTotalLmrViolation`):

  ```
  DENS_a,h = max(0, ENS_a,h + net imports from patch areas + gross imports from outside the patch)
  ```

- If the option that zeroes NTCs from outside the patch to inside is set, the last term is
  dropped.
- Virtual areas count in neither term, so generation in a virtual node feeding area a counts as
  **domestic** to a.
- A code comment mentions subtracting the dispatchable generation margin (DTG.MRG), but the code
  doesn't. **Verify this (§10).**

**When CSR runs**

- CSR runs in hour h only if Σ_{patch} ENS_h > `threshold-run`.

**The CSR problem (one QP per triggered hour)**

- Variables: ENS, spillage and flows of patch areas. **Generation is fixed** to the main solve.
- Bounds: 0 ≤ ENS_a,h ≤ DENS_a,h. This is the local matching rule: an area is never curtailed
  beyond its domestic deficit.
- Objective with PTO = DENS: min Σ_a ENS_a² / DENS_a (plus small terms).

### 1.3 Why LP-based criteria are wrong, and when the LP cost is still right

- **The LP's split is arbitrary.** With a uniform VOLL across the patch, the LP is indifferent to
  which area carries ENS. The per-country LP ENS is a solver artefact, and CSR overwrites it.
- **The investment decision is unaffected.** CSR keeps generation and (approximately, see §10)
  total patch ENS, so the LP cost of a solution doesn't change. The cost-optimal investment is
  therefore unaffected by CSR, **provided VOLL is uniform in the patch**. This is a precondition
  (§3.2).

### 1.4 The key identity

For an uncongested patch where the cap ENS ≤ DENS doesn't bind, the optimality conditions of the
CSR QP give a common curtailment ratio:

```
ENS^CSR_a,h = r_h · DENS_a,h,        r_h = ENS_patch,h / DENS_patch,h ∈ [0, 1]
```

With congestion, r_h is constant only within each uncongested region.

**Consequences: what each country controls**

| Criterion (post-CSR) | Expression | Controlled by country a through |
|---|---|---|
| EENS_a | E[Σ_h r_h · DENS_a,h] | the **volume** of its domestic deficit in scarcity hours |
| LOLE_a | #{h : ENS_patch,h > threshold **and** DENS_a,h > 0}, averaged over years | **whether** it has any domestic deficit in each scarcity hour; depth is irrelevant |
| NPCAP_a | to be established (§7) | price-cap hours may also come from coupling with curtailed neighbours |

CSR allocates curtailment in proportion to DENS. That is why the master proxy must be built on
domestic deficit, not on the LP's ENS.

---

## 2. Notation

| Symbol | Meaning |
|---|---|
| a ∈ 𝒜 | patch areas (countries) |
| k ∈ 𝒦_a | domestic candidates of a (generation, storage, demand response) |
| y ∈ 𝒴, p_y | MC years and their weights (default 1/\|𝒴\|) |
| h | hour (within a year) |
| x_k | installed capacity of candidate k (MW); x⁰ is the reference investment |
| c_k,y,h | availability factor of candidate k (MW available per MW installed) |
| N_a,y,h | **net domestic deficit without investment**: load − available domestic non-candidate generation (§3.3) |
| S_y | **scarcity mask**: hours where ENS_patch > `threshold-run` in a reference evaluation, widened by ±k h |
| Φ_a(x) | proxy of the post-CSR criterion (several versions below) |
| T_a | target (EENS in MWh/year, or LOLE / NPCAP in h/year) |
| B_a | right-hand side used in the master. Equal to T_a, or calibrated from it. |
| C_a(x) | post-CSR criterion measured by the Simulator at x |
| ρ_a | calibration ratio C_a / Φ_a |

---

## 3. Toolchain: the "master injection" workflow

### 3.1 Pipeline

No Benders code is modified. The adequacy constraint is written **exactly** into `master.mps`
before Benders runs:

```
xpansion --step problem_generation      # writes lp/master.mps, lp/structure.txt, subproblem MPS
python  proxy.py build                  # adds proxy columns/rows to lp/master.mps
xpansion --step benders                 # unchanged Benders
xpansion --step study_update            # writes x* into the study
antares-solver <copy with adequacy patch ON>   # post-CSR evaluation
python  proxy.py evaluate               # reads outputs, computes C_a, diagnostics, next mask/data
```

**Why it works without C++ changes**

- Because the constraint is exact, every master solution satisfies it. The rule that updates the
  best upper bound needs no change.
- `WorkerMaster` treats master columns that are not coupling variables as master-only variables
  (see `src/cpp/benders/benders_core/WorkerMaster.cpp`, `_set_master_only_var_ids`), and appends
  the α columns after them. Appending new columns after the candidates should therefore be
  accepted. **Verify this on the first run (§10).**

**Suggested script layout**

| Module | Role |
|---|---|
| `io_outputs.py` | read the Simulator's hourly per-year area outputs (and link outputs from §5.5 P2 on) |
| `io_study.py` | read candidates, link profiles, patch modes and VOLLs from the study |
| `proxies.py` | build N, S, Φ_a and its master rows, one function per proxy version |
| `master_writer.py` | read and write `master.mps` through a solver API (highspy or Xpress Python), keeping names and column order |
| `evaluate.py` | post-CSR criteria and all diagnostics in §4.3 |
| `driver.py` | chain the steps; manual scans; later the outer loop (§8) |
| `runs.csv` | experiment log (appendix A) |

### 3.2 Preconditions (check once)

1. **Uniform VOLL** in all patch areas (see §1.3).
2. **Patch modes**: physical areas inside or outside the patch as intended. **Candidate virtual
   nodes in mode *virtual***, so their output counts as domestic.
3. **Same time series** in Xpansion's Antares step and in the evaluation run: ready-made series,
   or identical seeds and playlist.
4. **Evaluation run settings**: the adequacy patch enabled (`include-adq-patch = true`,
   price-taking order DENS) **on a copy of the study**. Xpansion's own Antares step disables it
   on purpose. Hourly year-by-year area outputs must be enabled.
5. **Memory mode off** in Xpansion, so the MPS files are on disk between steps.

### 3.3 Data for N and the mask

All data comes from the evaluation run's outputs at the reference x⁰. **Check the exact column
names in the outputs.**

- **N_a,y,h** = LOAD − (run-of-river + wind + solar + misc. non-dispatchable) − AVL DTG
  (available dispatchable generation) − storage/hydro injection.
  - Storage and hydro are **frozen at their reference dispatch** at level P0 (§5.5).
  - Candidate generation sits in virtual nodes, so it isn't in the area's columns. N is therefore
    the deficit without investment, and investment enters only through c·x.
- **c_k,y,h** comes from the candidate's link profile in the study.
- **S_y** is the set of hours where Σ_patch ENS > `threshold-run` at x⁰, widened by ±k hours. The
  reference x⁰ is the unconstrained Xpansion optimum.

---

## 4. Test case and fast feedback

### 4.1 Test case

- 3–4 patch countries. One is clearly short on capacity, one has surplus, and the network is
  mostly uncongested at first.
- Domestic generation candidates in each country, plus one interconnection candidate.
- 10–20 MC years.
- **Restrict both Xpansion and the Simulator to the winter weeks** where scarcity happens. Keep
  the restriction identical in both tools; annual values then refer to the simulated period.
- Little storage at first, so the frozen-storage approximation doesn't dominate. Add realistic
  storage and hydro in §5.5 P3.

### 4.2 Feedback tiers

| Tier | What runs | Target time | Answers |
|---|---|---|---|
| 0 | Python on existing outputs | seconds | proxy algebra, closed-form CSR check, masks, statistics |
| 1 | One Simulator run at a chosen x (no Benders) | minutes | proxy quality as a function of x, finite-difference gradients |
| 2 | Master injection + Benders + Simulator | about 10–30 min | effect of the proxy on the optimal investment |

**Always try to answer a question at Tier 0 or 1 before running Tier 2.** Most questions about
proxy quality need no optimisation at all: evaluate the proxy and the true criterion on the same
x.

### 4.3 Standard diagnostics, computed in `evaluate.py` on every run

| Diagnostic | Definition | Tells you |
|---|---|---|
| Calibration ratio | ρ_a = C_a / Φ_a(x) | bias of the proxy; its stability decides whether an outer loop is needed |
| Gradient fidelity | ΔC_a / ΔΦ_a between two nearby x (Tier 1) | whether the proxy ranks investments correctly |
| Closed-form CSR gap | Σ_h \|ENS^CSR_a,h − r_h · DENS_a,h\| / EENS_a | congestion or LMR effects, which call for regional ratios |
| Uncovered volume | post-CSR ENS outside the mask S | the mask is too narrow |
| False volume | Σ DENS over masked hours where CSR didn't trigger | the mask is too wide (conservatism) |
| Hour confusion matrix (LOLE) | predicted deficit hours vs hours with ENS^CSR > 0 | quality of the hour-count proxies |
| Cross effects | change in C_b for b ≠ a when only a's constraint changes | coupling through CSR sharing |
| Benders effort | iterations and time vs the baseline | numerical impact of the proxy |

---

## 5. Step 1: EENS targets

### 5.1 Proxy P0: masked capacity deficit

```
d_a,y,h ≥ N_a,y,h − Σ_{k∈𝒦_a} c_k,y,h · x_k        ∀ a, y, h ∈ S_y with N_a,y,h > 0
d_a,y,h ≥ 0
Σ_y p_y Σ_h d_a,y,h ≤ B_a                           (row "adequacy_budget_<a>")
```

- This is an exact LP representation of Φ⁰_a(x) = E[Σ_{h∈S} max(0, N − c·x)], which is convex
  and piecewise linear.
- Hours with N ≤ 0 are skipped, because the max is 0 for any x ≥ 0.
- The size is small: for the test case, about the number of masked hours with a positive deficit.

### 5.2 Offline validation (Tier 0–1), before any optimisation

1. **Tier 0:** at x⁰, compute Φ⁰_a, EENS^CSR_a, ρ_a and the closed-form CSR gap.
2. **Tier 1:** for each country, run the Simulator at x⁰ + Δ·e_k for a domestic candidate k, with
   Δ of a few hundred MW and two or three values.
   - Plot C_a against Φ⁰_a. Look at the slope and its stability.
   - Check the cross effects on the other countries.

**Gate 1**

- **Pass:** ρ_a is stable within ±20 % along these perturbations, and the C_a(Φ_a) curves are
  monotone. Go to §5.3.
- **Fail:** go to the refinement ladder in §5.5, choosing the level from the failing diagnostic.

### 5.3 Optimisation runs (Tier 2)

1. **Single-country scan:** B_a = f · Φ⁰_a(x⁰) for f ∈ {1, 0.7, 0.5, 0.3}, with the other
   countries unconstrained (B = +∞, or the rows omitted).
2. **All countries** constrained at once.
3. **Benchmark:** the existing LP-based criterion outer loop, evaluated after CSR the same way.

**What to record:** investment per candidate (domestic vs interconnection), C_a, ρ_a, total cost,
Benders effort.

**Expected:** domestic investment in a grows as f decreases, C_a decreases monotonically, and
Benders effort is close to the baseline.

### 5.4 One-shot calibration: deciding whether an outer loop is needed

1. Set B_a = T_a / ρ_a, using ρ_a from the previous run.
2. Rerun and measure C_a.
3. Repeat **at most twice by hand**.

**Gate 2**

- **Pass:** |C_a − T_a| ≤ tolerance for all a within two manual corrections. **No outer loop is
  needed for EENS.** The method is then: reference run → calibrate ρ → final run.
- **Fail:** ρ_a drifts between runs, or the cross effects are large. Refine the proxy first
  (§5.5). Go to the outer loop (§8) only if a refined proxy still fails.

### 5.5 Proxy refinement ladder

Climb **only** when a diagnostic shows a shortfall. Each level is a change to `proxies.py` alone.

| Level | Change | Trigger diagnostic | Cost and caveats |
|---|---|---|---|
| **P0** | masked capacity deficit, storage frozen at the reference dispatch | — | baseline |
| **P1: patch ratio** | weight each hour in the budget row by r̂_h = ENS_patch,h / DENS_patch,h from the last evaluation: Σ_y p_y Σ_h r̂_h · d_a,y,h ≤ B_a | ρ_a far below 1 (P0 too conservative) but stable | Only the row coefficients change, so it stays linear and convex. It becomes an estimator rather than a bound. r̂ comes from a previous evaluation. |
| **P2: per-area observed ratio** | r̂_a,h = ENS^CSR_a,h / DENS_a,h observed at the last evaluation (r̂_h for hours with DENS = 0) | large closed-form CSR gap, i.e. congestion | captures congestion regions without modelling the network |
| **P3: storage- and hydro-aware** | replace frozen storage by the per-area storage dynamics inside the master, for masked weeks: discharge, charge and state-of-charge variables with power and energy limits, weekly hydro energy as in the subproblem | ρ_a varies with event length; storage candidates get credit that the evaluation doesn't confirm | the master grows by about (#masked weeks × 168 × #storages); fine for the test case. Gives correct credit to power vs energy. It is the area optimising its own storage, so still a lower bound on DENS. |
| **P4: mask refinement** | union of the scarcity hours across evaluations; widening by events (merge gaps < g h, widen by ±k h) | uncovered volume > 1 % of EENS, or large false volume | choose the smallest k with ≥ 99 % volume coverage across the evaluated x |
| **P5: interconnection credit** | make r̂ depend on interconnection candidates, e.g. a first-order term r̂_h − β_h · x_link, with β from a finite difference at Tier 1 | the benchmark or common sense shows the mix is wrongly skewed towards domestic capacity | heuristic; only valid near the linearisation point |

**Proxy quality tests to run at each level**, on the same set of x (x⁰, its perturbations, and the
last optima):

- ρ_a mean and spread;
- gradient fidelity;
- uncovered and false volume.

Keep the evaluation x fixed across levels so the comparison is like for like.

---

## 6. Step 2: LOLE targets

### 6.1 Why the EENS proxy is weak for LOLE

- Under CSR, an hour counts towards LOLE_a as soon as DENS_a,h > 0 during a scarcity hour,
  however small the deficit.
- A volume budget reduces LOLE only incidentally, and fully only as the volume approaches 0.
- **Tier 0 check:** plot LOLE^CSR_a against #{h ∈ S : N_a,h − c·x > 0} at x⁰ and its
  perturbations. The expected outcome is a close match, up to the CSR thresholds (§10).

### 6.2 Proxy ladder for LOLE

| Level | Formulation | Notes |
|---|---|---|
| **L0: firm-capacity row** | Σ_{k∈𝒦_a} c̄_k · x_k ≥ q_a(T_a), where q_a(T_a) is the (T_a · \|𝒴\| + 1)-th largest N_a,y,h over S (weighted by p_y if weights are not uniform), and c̄_k is the candidate's availability in those hours | One linear row per country, no new variables. Exact for flat-profile candidates. Start here. |
| **L1: allowed-hours set** | N_a,y,h − Σ c_k,y,h x_k ≤ 0 for all h ∈ S \ E_a, where E_a is the set of the T_a · \|𝒴\| deepest hours at the last evaluation | Handles profiled candidates (solar, wind) but relies on the ranking of hours, so recompute E_a from the last solution and repeat by hand (a fixed point). |
| **L2: MILP count** | binary z_a,y,h for h ∈ S with N > 0: N − Σ c x ≤ M_a,y,h · z_a,y,h, with M = N_a,y,h, and Σ_y p_y Σ_h z_a,y,h ≤ T_a | An exact count of the proxy's deficit hours. Xpansion's master already supports integer variables. The number of binaries equals the masked hours with N > 0, so check master solve time (Benders effort diagnostic). |

The storage, mask and ratio refinements of §5.5 apply to the hour sets in the same way. P3
(storage) matters a lot for LOLE, because storage removes short deficits entirely.

### 6.3 Validation and gates

- **Main diagnostic:** the hour confusion matrix (predicted deficit hours vs hours with
  ENS^CSR > 0), together with LOLE^CSR against T_a.
- **Gate 3 (L0 enough?):** after at most two manual corrections of q_a, |LOLE^CSR_a − T_a| is
  within tolerance. The tolerance can't be smaller than 1/|𝒴| h.
- **If not:** move to L1, then to L2. Use the confusion matrix to tell the cases apart:
  - false negatives (hours with ENS^CSR > 0 that the proxy missed) point to the mask or to
    storage;
  - false positives point to CSR thresholds or to the frozen storage dispatch.

---

## 7. Step 3: NPCAP targets

The NPCAP definition after CSR must be **established first**: this is a Tier 0 investigation.

1. Find in the Simulator how NPCAP is computed and whether prices are recomputed after CSR (see
   §10).
2. Over all evaluated runs, scatter NPCAP_a against LOLE^CSR_a per country.

**Hypotheses to test**

| Hypothesis | Consequence |
|---|---|
| H1: NPCAP_a ≈ LOLE^CSR_a | reuse the LOLE proxies L0–L2 unchanged |
| H2: NPCAP_a = LOLE^CSR_a + hours where a is price-coupled to a curtailed area while DENS_a = 0 | a's domestic capacity can't remove the extra hours. The proxy needs the coupled hours, e.g. through a mask per uncongested region built from the link outputs; interconnection capacity becomes the lever. |
| H3: something else (prices not recomputed after CSR, or a different rule) | document it, then decide |

**Gate 4:** if H1 holds, NPCAP is solved together with LOLE. If H2 holds, start with the LOLE
proxy plus a calibrated offset (Tier 0), and treat price-coupling hours as a separate research
item.

---

## 8. Step 4: outer feedback loop (only if Gates 2, 3 or 4 fail after refinement)

**Implement it in `driver.py`, in Python.** Each outer iteration is one full Tier 2 run.

```
B⁰ = T / ρ(x⁰)                                   # or q_a(T) for L0
repeat n = 0, 1, ...
    write master rows with Bⁿ (and the current mask/r̂/E_a)
    benders → study_update → Simulator → C_a(xⁿ)
    if |C_a − T_a| ≤ tol_a ∀a: stop
    Bⁿ⁺¹_a = Bⁿ_a + ω · s_a · (T_a − C_a)          # damped secant
```

**Update rule**

- s_a is the secant slope (Bⁿ − Bⁿ⁻¹) / (Cⁿ − Cⁿ⁻¹), clipped to [s₀/κ, κ·s₀].
- The fallback s₀ is ≈ 1 for EENS, and EENS_a / LOLE_a from the reference run for LOLE.
- Damping ω ≈ 0.5–0.7, because countries are coupled through CSR.
- Keep a bracket [B_lo, B_hi] per country and fall back to bisection if the secant leaves it.
- Clamp B_a ≥ Φ_a(x̄_max) so the master stays feasible.

**Notes**

- Benders restarts from scratch at each outer iteration: no cut reuse. This is acceptable for
  the test case. Measure the total time before asking for cut reuse (§9).
- Proxy refreshes (mask union, r̂, E_a) can be done at the same time as the B update. Keep a
  per-iteration log to separate the effect of each.

---

## 9. When (and only when) to ask for Benders development

| Evidence from experiments | Development it justifies |
|---|---|
| The exact proxy (P3, L2) makes the master too large or slow on realistic cases | lazy adequacy cuts through a new Benders plugin hook (separation after the subproblems, with the master-cut and upper-bound interfaces) instead of exact embedding |
| The outer loop is needed and restarting from scratch dominates run time | cut reuse across outer iterations (an outer loop with a vector of B in C++) |
| The Simulator's dispatch differs materially from Xpansion's at the same x (compare LP-level ENS and DENS totals), making ρ_a noisy | CSR evaluation on Xpansion's own dispatch (a CSR-based criterion in Benders' per-subproblem post-solve hook) |
| Simulator runs dominate time | the same CSR-on-Xpansion-dispatch criterion, which removes the Simulator from the loop |

Each request should come with the experiment and diagnostic that motivate it.

---

## 10. Open points to verify

| Point | Where | How |
|---|---|---|
| Benders accepts appended master-only columns | `WorkerMaster.cpp` | first Tier 2 run with a trivial extra column and row |
| Simulator output column names (AVL DTG, DENS, UNSP. ENRG, LOLD, prices) and availability per year | Simulator outputs | Tier 0 on the reference run |
| DENS formula: the DTG.MRG comment vs the code | `post_process_commands.cpp` | read the code; compare a hand computation with the DENS output |
| CSR keeps total patch ENS (with generation fixed) | CSR outputs | Tier 0: Σ ENS before and after CSR per hour, if both are available, or from the balance |
| CSR thresholds that set small ENS to zero and their effect on LOLE counts | `adequacy_patch_csr/`, adequacy patch parameters | Tier 0 on the confusion matrix |
| NPCAP definition after CSR | Simulator variables | §7 |
| Same time series in Xpansion and the evaluation run | study settings | compare load and availability in a subproblem MPS with the outputs for one year |

---

## Appendix A: experiment log (`runs.csv`)

| Field | Content |
|---|---|
| run_id, date | |
| tier | 0 / 1 / 2 |
| proxy | P0…P5, L0…L2, plus parameters (k, g, source of r̂, E_a) |
| B or q per country | |
| x per candidate | |
| C_a per country | EENS, LOLE, NPCAP after CSR |
| Φ_a, ρ_a | |
| diagnostics | uncovered/false volume, closed-form CSR gap, confusion matrix summary |
| cost | investment + operation |
| Benders | iterations, time |
| notes | |

## Appendix B: order of work at a glance

1. Preconditions and test case (§3.2, §4.1). Reference run: Tier 0 diagnostics.
2. EENS with P0: offline validation (Gate 1), then scans (§5.3) and one-shot calibration
   (Gate 2).
3. Refine the EENS proxy only as the diagnostics demand (§5.5).
4. LOLE with L0 (Gate 3), then L1 and L2 if needed.
5. NPCAP investigation (Gate 4).
6. Outer loop in Python, only if a gate still fails after refinement (§8).
7. Benders development requests, backed by evidence (§9).

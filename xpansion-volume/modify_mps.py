import xpress as xp
from read_antares_data import Reservoir
from typing import List
from multiprocessing import Pool
from functools import partial
from itertools import product

xp.setOutputEnabled(False)

margin = 0.9999
ratio_cost_unsp = 10

def modify_structure(output_path, mps_name, id, name_var):
    line = (
        " " * (50 - len(mps_name))
        + mps_name
        + " " * (50 - len(name_var))
        + name_var
        + " " * (10 - len(id))
        + id
        + "\n"
    )
    with open(output_path + "/structure.txt", "a") as f:
        f.write(line)


def modify_master(
    output_path,
    n_week,
    scenarios,
    list_reservoir: List[Reservoir],
    mps_format,
    unsp_mean_limit
):
    master = xp.problem()
    if mps_format:
        master.readProb(output_path + f"/master.mps")
    else:
        master.restore(output_path + f"/master.svf")

    for reservoir in list_reservoir:
        # rajouter variable capa de stock
        var_capa_name = f"capa_stock_{reservoir.area}"
        if xp.__version__ <= "9.2.5":
            var_capa = xp.var(var_capa_name, reservoir.capa_min, reservoir.capa_max)
            master.addVariable(var_capa)
        else:
            var_capa = master.addVariable(
                var_capa_name, reservoir.capa_min, reservoir.capa_max
            )
        master.chgObj([var_capa], [reservoir.cost_capa])
        modify_structure(
            output_path,
            "master",
            f"{master.getIndex(2,var_capa_name)}",
            var_capa_name,
        )

        master.addRows(
            rowtype=["G"],
            rhs=[-1],
            start=[0, 1],
            colind=[master.getIndex(2, var_capa_name)],
            rowcoef=[2],
        )

        for week in range(n_week):
            for scenario in scenarios:
                # rajouter variable niveau fin de semaine
                name_var = f"level_stock_{reservoir.area}_{week}_{scenario}"
                if xp.__version__ <= "9.2.5":
                    var_level = xp.var(name_var, 0)
                    master.addVariable(var_level)
                else:
                    var_level = master.addVariable(name_var, 0)
                master.addRows(
                    rowtype=["L"],
                    rhs=[0],
                    start=[0, 2],
                    colind=[var_level, var_capa],
                    rowcoef=[1, -1],
                )
                modify_structure(
                    output_path,
                    "master",
                    f"{master.getIndex(2,name_var)}",
                    name_var,
                )
                if reservoir.tol_fixed_level < 100:
                    if week < n_week - 1:
                        master.addRows(
                            rowtype=["L"],
                            rhs=[0],
                            start=[0, 2],
                            colind=[
                                var_level,
                                var_capa,
                            ],
                            rowcoef=[
                                1,
                                -(
                                    reservoir.fixed_traj[week+1, scenario]
                                    + reservoir.tol_fixed_level / 100
                                ),
                            ],
                        )
                        master.addRows(
                            rowtype=["G"],
                            rhs=[0],
                            start=[0, 2],
                            colind=[
                                var_level,
                                var_capa,
                            ],
                            rowcoef=[
                                1,
                                -(
                                    reservoir.fixed_traj[week+1, scenario]
                                    - reservoir.tol_fixed_level / 100
                                ),
                            ],
                        )
        for week in range(n_week):
            for scenario in scenarios:
                min_control = -reservoir.weekly_pumping[week] * reservoir.efficiency * margin
                max_control = reservoir.weekly_generating[week] * margin
                name_var = f"control_{reservoir.area}_{week}_{scenario}" # control between week-1 and week
                if xp.__version__ <= "9.2.5":
                    var_control = xp.var(name_var, lb=min_control, ub=max_control)
                    master.addVariable(var_control)
                else:
                    var_control = master.addVariable(name_var, lb=min_control, ub=max_control)
                modify_structure(
                    output_path,
                    "master",
                    f"{master.getIndex(2,name_var)}",
                    name_var,
                )
                var_level = master.getIndex(
                    2,
                    f"level_stock_{reservoir.area}_{week}_{scenario}",
                )
                if week > 0:
                    var_previous_level = master.getIndex(
                        2,
                        f"level_stock_{reservoir.area}_{week-1}_{scenario}",
                    )
                else:
                    var_previous_level = master.getIndex(
                        2,
                        f"level_stock_{reservoir.area}_{n_week-1}_{scenario}",
                    )
                master.addRows(
                    rowtype=["E"],
                    rhs=[reservoir.weekly_inflow[week, scenario]],
                    start=[0, 3],
                    colind=[var_previous_level, var_level, var_control],
                    rowcoef=[-1, 1, 1],
                )

    for area, area_limit in unsp_mean_limit.items():
        area_variables = []
        for week in range(n_week):
            for scenario in scenarios:
                name_var = f"weekly_end_{area}_{week}_{scenario}"
                if xp.__version__ <= "9.2.5":
                    var_end = xp.var(name_var, 0)
                    master.addVariable(var_end)
                else:
                    var_end = master.addVariable(name_var, 0)
                area_variables.append(var_end)
                modify_structure(
                    output_path,
                    "master",
                    f"{master.getIndex(2,name_var)}",
                    name_var,
                )
        master.addRows(
            rowtype=["L"],
            rhs=[area_limit['unsp_mean_limit']*len(scenarios)],
            start=[0, n_week*len(scenarios)],
            colind=area_variables,
            rowcoef=[1]*n_week*len(scenarios),
        )

    if mps_format:
        master.writeProb(output_path + f"/master.mps")
    else:
        master.saveAs(output_path + f"/master.svf")


def modify_subproblem(
    year, week, output_path, list_reservoir: List[Reservoir], n_week, mps_format, unsp_mean_limit
):
    vars_to_add_to_structure = []
    if mps_format:
        mps_name = f"problem-{year+1}-{week+1}--optim-nb-{1}.mps"
    else:
        mps_name = f"problem-{year+1}-{week+1}--optim-nb-{1}.svf"
    m = xp.problem()
    if mps_format:
        m.readProb(output_path + "/" + mps_name)
    else:
        m.restore(output_path + "/" + mps_name)

    for reservoir in list_reservoir:
        # rajouter variable capa de stock
        var_capa_name = f"capa_stock_{reservoir.area}"
        if xp.__version__ <= "9.2.5":
            var_capa = xp.var(var_capa_name)
            m.addVariable(var_capa)
        else:
            var_capa = m.addVariable(var_capa_name)
        vars_to_add_to_structure.append(
            (
                output_path,
                mps_name,
                f"{m.getIndex(2,var_capa_name)}",
                var_capa_name,
            )
        )

        # changer contrainte niveau initial
        c = m.getIndex(
            1,
            "AreaHydroLevel::area<"
            + reservoir.area
            + f">::hour<{168*week+1}>                                             ",
        )
        inflow = m.getRHS(c, c)
        inflow = inflow[0]
        cons_initial_level = m.getIndex(
            1,
            "AreaHydroLevel::area<"
            + reservoir.area
            + f">::hour<{168*week}>                                             ",
        )

        if week == 0:
            name_var = f"level_stock_{reservoir.area}_{n_week-1}_{year}"
        else:
            name_var = f"level_stock_{reservoir.area}_{week-1}_{year}"
        if xp.__version__ <= "9.2.5":
            var_initial_level = xp.var(name_var)
            m.addVariable(var_initial_level)
        else:
            var_initial_level = m.addVariable(name_var)
        vars_to_add_to_structure.append(
            (
                output_path,
                mps_name,
                f"{m.getIndex(2,name_var)}",
                name_var,
            )
        )
        m.chgCoef(cons_initial_level, var_initial_level, -1)
        m.chgRHS([cons_initial_level], [inflow])

        # changer contrainte niveau final
        name_var = f"control_{reservoir.area}_{week}_{year}"
        if xp.__version__ <= "9.2.5":
            var_control = xp.var(name_var)
            m.addVariable(var_control)
        else:
            var_control = m.addVariable(name_var)
        vars_to_add_to_structure.append(
            (
                output_path,
                mps_name,
                f"{m.getIndex(2,name_var)}",
                name_var,
            )
        )
        c = m.getIndex(
            1, "HydroPower::area<" + reservoir.area + f">::week<{week}>"
        )
        m.chgCoef(c, var_control, -1)
        m.chgRHS([c], [0])

        # changer borne level
        for i in range(168):
            level = m.getIndex(
                2, f"HydroLevel::area<{reservoir.area}>::hour<{168*week+i}>"
            )
            m.chgBounds([level], ["U"], [xp.infinity])
            m.addRows(
                rowtype=["L"],
                rhs=[0],
                start=[0, 2],
                colind=[
                    level,
                    var_capa,
                ],
                rowcoef=[1, -1],
            )

        for i in range(168):
            unsp_constraint = m.getIndex(
                1,
                f"MaxUnsupEnergy::area<{reservoir.area}>::hour<{168*week+i}>",
            )
            m.chgRHS([unsp_constraint], [xp.infinity])

    for area in unsp_mean_limit.keys():
        name_var = f"weekly_end_{area}_{week}_{year}"
        if xp.__version__ <= "9.2.5":
            var_weekly_end = xp.var(name_var, 0)
            m.addVariable(var_weekly_end)
        else:
            var_weekly_end = m.addVariable(name_var, 0)
        vars_to_add_to_structure.append((
                output_path,
                mps_name,
                f"{m.getIndex(2,name_var)}",
                name_var,
            ))

        controlled_unsp_var = []
        for hour in range(168):
            unsp_var = m.getIndex(2, f"UnsuppliedEnergy::area<{area}>::hour<{168*week+hour}>")
            objcoef = m.getObj(unsp_var, unsp_var)

            name_var = f"ControlledPositiveUnsuppliedEnergy::area<{area}>::hour<{168*week+hour}>"
            if xp.__version__ <= "9.2.5":
                var_hourly_end = xp.var(name_var, 0)
                m.addVariable(var_hourly_end)
            else:
                var_hourly_end = m.addVariable(name_var, 0)
            controlled_unsp_var.append(var_hourly_end)

            m.chgObj([unsp_var, var_hourly_end], [objcoef[0]*ratio_cost_unsp, (-ratio_cost_unsp+1)*objcoef[0]])

            m.addRows(
                rowtype=["L"],
                rhs=[0],
                start=[0, 2],
                colind=[unsp_var, var_hourly_end],
                rowcoef=[-1, 1],
            )
        m.addRows(
            rowtype=["E"],
            rhs=[0],
            start=[0, 169],
            colind=[var_weekly_end]+controlled_unsp_var,
            rowcoef=[-1]+[1]*168,
        )

    if mps_format:
        m.writeProb(output_path + "/" + mps_name)
    else:
        m.saveAs(output_path + "/" + mps_name)

    return vars_to_add_to_structure


def modify_all_subproblems(
    list_reservoir: List[Reservoir], mps_format, output_path, scenarios, weeks, nb_core, unsp_mean_limit
):
    with Pool(processes=nb_core) as pool:
        vars_to_add_to_structure = pool.starmap(
            (
                partial(
                    modify_subproblem,
                    output_path=output_path.as_posix(),
                    list_reservoir=list_reservoir,
                    n_week=len(weeks),
                    mps_format=mps_format,
                    unsp_mean_limit=unsp_mean_limit
                )
            ),
            product(scenarios, range(len(weeks))),
        )
        for v in vars_to_add_to_structure:
            for w in v:
                modify_structure(*w)

    # for s in scenarios:
    #     for w in range(len(weeks)):
    #         modify_subproblem(s,w,
    #             output_path=output_path.as_posix(),
    #             list_reservoir=list_reservoir,
    #             n_week=len(weeks),
    #             mps_format=mps_format)

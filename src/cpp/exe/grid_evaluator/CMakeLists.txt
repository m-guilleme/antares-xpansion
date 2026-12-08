# ===========================================================================
# CMake configuration
# ===========================================================================

# ===========================================================================
# Targets
# ===========================================================================

# ---------------------------------------------------------------------------
# Problem Generation Exe
# ---------------------------------------------------------------------------

add_executable (grid_evaluator
	${CMAKE_CURRENT_SOURCE_DIR}/main.cpp
)

target_link_libraries (grid_evaluator
		PRIVATE
		${PROJECT_NAME}::lp_namer_input_reader
		${PROJECT_NAME}::lp_namer_problem_modifier
		${PROJECT_NAME}::problem_generation_main
		${PROJECT_NAME}::lp_namer_helper
		${PROJECT_NAME}::evaluator_lib
		${PROJECT_NAME}::bellman_values_lib
		${PROJECT_NAME}::water_values_lib
		${PROJECT_NAME}::exe_options_lib
		${PROJECT_NAME}::factories
		${PROJECT_NAME}::exe_options_lib
		
)

install(TARGETS grid_evaluator DESTINATION bin)

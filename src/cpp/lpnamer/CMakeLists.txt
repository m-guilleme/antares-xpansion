# ===========================================================================
# CMake configuration
# ===========================================================================

# ===========================================================================
# Targets
# ===========================================================================
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/model")
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/input_reader")
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/problem_modifier")
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/helper")
add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/main")

# ---------------------------------------------------------------------------
# Problem manager lib
# ---------------------------------------------------------------------------

add_library(lp_namer_problem_manager)
target_sources(lp_namer_problem_manager PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/ProblemManager.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/include/antares-xpansion/lpnamer/ProblemManager.h
)

target_include_directories(lp_namer_problem_manager
        PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
)

target_link_libraries(lp_namer_problem_manager
        PUBLIC
        antaresXpansion::lp_namer_model
        antaresXpansion::core
        antaresXpansion::helpers
        antaresXpansion::solvers
        Antares::lps
)

add_library(${PROJECT_NAME}::lp_namer_problem_manager ALIAS lp_namer_problem_manager)

install(DIRECTORY include/antares-xpansion
        DESTINATION "include"
)

# ===========================================================================
# CMake configuration
# ===========================================================================

# ===========================================================================
# Targets
# ===========================================================================

add_library(water_values_lib STATIC)

target_sources(water_values_lib PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/WaterValueCalculation.cpp
        ${CMAKE_CURRENT_SOURCE_DIR}/include/antares-xpansion/water_values/WaterValueCalculation.h
)

target_link_libraries(water_values_lib
        PUBLIC
        ${PROJECT_NAME}::problem_generation_main
        ${PROJECT_NAME}::lp_namer_problem_manager
        ${PROJECT_NAME}::evaluator_lib
        PRIVATE
        TBB::tbb
)

target_include_directories(water_values_lib
        PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
)

add_library(${PROJECT_NAME}::water_values_lib ALIAS water_values_lib)
install(DIRECTORY include/antares-xpansion
        DESTINATION "include"
)

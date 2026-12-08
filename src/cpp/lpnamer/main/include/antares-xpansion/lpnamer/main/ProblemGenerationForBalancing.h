#pragma once

#include <map>
#include <memory>
#include <string>

#include <antares/solver/lps/LpsFromAntares.h>

#include "antares-xpansion/balancing/Area.h"
#include "antares-xpansion/lpnamer/main/ProblemGenerationOptimSimu.h"

/// @brief Generate the problems for the balancing and fill the candidates data of the areas from
/// them, while each problem is still in memory
class ProblemGenerationForBalancing: public ProblemGenerationOptimSimu
{
public:
    /// @brief Build the generation, without generating anything yet (see generate())
    /// @param directories The directories to use for the problems generation
    /// @param areas The areas whose candidates data are filled by generate() (modified in place,
    /// must outlive the generation)
    /// @param logger The logger to use
    /// @param problemManager The manager that will hold the problems
    ProblemGenerationForBalancing(ConfigurationManager::ConfigDirectories directories,
                                  std::map<std::string, Area>& areas,
                                  Logger logger,
                                  std::shared_ptr<ProblemManager> problemManager);
    ~ProblemGenerationForBalancing() override = default;

protected:
    /// @brief Build the problems and fill the candidates data of the areas from them
    /// @param lps The problems data from Antares
    void lpsToProblems(const Antares::Solver::LpsFromAntares& lps) override;

private:
    /// @brief Find the DispatchableProduction variable indices and compute the marginal cost of
    /// every candidate from a problem
    /// @param problem The problem to read the variables and objective from
    /// @param areas The areas whose candidates are filled
    static void fillDispProdVarIndicesAndMarginalCosts(const std::shared_ptr<Problem>& problem,
                                                       std::map<std::string, Area>& areas);

    std::map<std::string, Area>& areas; /// Areas of the caller, filled by generate()
};

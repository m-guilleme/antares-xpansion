#pragma once

#include <map>
#include <memory>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

#include <antares/solver/lps/LpsFromAntares.h>

#include "antares-xpansion/balancing/Area.h"
#include "antares-xpansion/lpnamer/main/ProblemGenerationOptimSimu.h"

/// @brief Generate the problems for the balancing and fill the candidates data of the areas from
/// them, while each problem is still in memory
class ProblemGenerationForBalancing: public ProblemGenerationOptimSimu
{
public:
    /// @brief Generate the problems and fill the candidates data of the areas
    /// @param directories The directories to use for the problems generation
    /// @param areas The areas whose candidates data are filled (modified in place)
    /// @param logger The logger to use
    /// @param problemManager The manager that will hold the problems
    /// @return The problem manager holding the generated problems
    static std::shared_ptr<ProblemManager> generate(
      ConfigurationManager::ConfigDirectories directories,
      std::map<std::string, Area>& areas,
      Logger logger,
      std::shared_ptr<ProblemManager> problemManager);

    ~ProblemGenerationForBalancing() override = default;

protected:
    /// @brief Called by loadProblemsFromAntares(): forwards to the version with areas
    void lpsToProblems(const Antares::Solver::LpsFromAntares& lps) override;

    /// @brief Build the problems and fill the candidates data of the areas from them
    /// @param lps The problems data from Antares
    /// @param areas The areas whose candidates data are filled
    void lpsToProblems(const Antares::Solver::LpsFromAntares& lps,
                       std::map<std::string, Area>& areas);

private:
    ProblemGenerationForBalancing(ConfigurationManager::ConfigDirectories directories,
                                  std::map<std::string, Area>& areas,
                                  Logger logger,
                                  std::shared_ptr<ProblemManager> problemManager);

    /// @brief Find the DispatchableProduction variable indices and compute the marginal cost of
    /// every candidate from a problem
    /// @param problem The problem to read the variables and objective from
    /// @param areas The areas whose candidates are filled
    static void fillDispProdVarIndicesAndMarginalCosts(const std::shared_ptr<Problem>& problem,
                                                       std::map<std::string, Area>& areas);

    std::map<std::string, Area>& areas; /// Areas of the caller, only used during generate()
};

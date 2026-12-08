#pragma once

#include <memory>

#include <antares/solver/lps/LpsFromAntares.h>

#include "ConfigurationManager.h"
#include "antares-xpansion/bellman_values/ProblemManager.h"

namespace Antares::Solver
{
class SingleProblemGetter;
}

class XpansionProblemsFromAntaresProvider;

constexpr char PROBLEM_GENERATION_LOGGER_CONTEXT[] = "ProblemGeneration";

/// @brief Generate the problems in memory, from an Antares simulation (or from the optimized
/// generation when weeks are independent), and hand them to a ProblemManager.
///
/// Usage, common to every derived class: build the generation, then call generate().
/// Derived classes customize the generation by overriding lpsToProblems().
class ProblemGenerationOptimSimu
{
public:
    /// @brief Build the generation, without generating anything yet (see generate())
    /// @param directories The directories to use for the problems generation
    /// @param logger The logger to use
    /// @param problemManager The manager that will hold the problems
    /// @param startWeek First week of the problems to take into account
    /// @param endWeek Last week of the problems to take into account
    ProblemGenerationOptimSimu(ConfigurationManager::ConfigDirectories directories,
                               Logger logger,
                               std::shared_ptr<ProblemManager> problemManager,
                               unsigned int startWeek = 1,
                               unsigned int endWeek = 52);
    virtual ~ProblemGenerationOptimSimu() = default;

    /// @brief Generate the problems and store them in the problem manager. startWeek and endWeek
    /// are then restricted to the generated problems
    /// @return The problem manager holding the generated problems
    std::shared_ptr<ProblemManager> generate();

    [[nodiscard]] const std::shared_ptr<ProblemManager>& getProblemManager() const
    {
        return problemManager;
    }

    [[nodiscard]] unsigned int getStartWeek() const
    {
        return startWeek;
    }

    [[nodiscard]] unsigned int getEndWeek() const
    {
        return endWeek;
    }

protected:
    /// @brief Build the problems from the Antares data and store them in the problem manager.
    /// Overrides must call restrictWeeksToGeneratedProblems() once the problems are stored
    /// @param lps The problems data from Antares
    virtual void lpsToProblems(const Antares::Solver::LpsFromAntares& lps);

    /// @brief Build one problem from the Antares data, with the solver of the problem manager
    std::shared_ptr<Problem> provideProblem(const XpansionProblemsFromAntaresProvider& adapter,
                                            const Antares::Solver::WeeklyProblemId& pbId) const;

    /// @brief Restrict startWeek and endWeek to the weeks of the problems held by the manager
    void restrictWeeksToGeneratedProblems();

    ConfigurationManager::ConfigDirectories directories; /// Directories of the study
    unsigned int startWeek;                              /// First week of the problems
    unsigned int endWeek;                                /// Last week of the problems
    std::shared_ptr<ProblemManager> problemManager;      /// The manager holding the problems
    Logger logger;                                       /// Logger used

private:
    void generateAntaresProblems(Antares::Solver::SingleProblemGetter& spg);
    void performAntaresSimulation();
};

#include "antares-xpansion/lpnamer/main/ProblemGenerationForBalancing.h"

#include <algorithm>
#include <cctype>
#include <iterator>
#include <mutex>
#include <ranges>
#include <stdexcept>
#include <string_view>
#include <tbb/parallel_for_each.h>
#include <utility>

#include "antares-xpansion/lpnamer/main/BalancingCandidatesUtils.h"
#include "antares-xpansion/lpnamer/problem_modifier/XpansionProblemsFromAntaresProvider.h"

namespace
{
constexpr const char* WHITESPACES = " \t\n\r\f\v";

std::string toLower(std::string_view text)
{
    std::string lower(text);
    std::ranges::transform(lower,
                           lower.begin(),
                           [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return lower;
}

void trimTrailingWhitespaces(std::string& text)
{
    text.erase(text.find_last_not_of(WHITESPACES) + 1);
}

std::unordered_map<std::string, size_t> buildVarToIndex(const std::vector<std::string>& vars)
{
    std::unordered_map<std::string, size_t> varToIndex;
    varToIndex.reserve(vars.size());
    for (size_t i = 0; i < vars.size(); ++i)
    {
        varToIndex.emplace(toLower(vars[i]), i);
    }
    return varToIndex;
}

std::string dispatchableProductionVarName(const std::string& areaName,
                                          const std::string& candidateName,
                                          size_t hour)
{
    return "dispatchableproduction::area<" + areaName + ">::thermalcluster<" + candidateName
           + ">::hour<" + std::to_string(hour) + ">";
}

template<typename T>
void setDispProdVarIndicesAndMarginalCost(const std::string& areaName,
                                          const std::string& candidateName,
                                          Candidate<T>& candidate,
                                          const std::unordered_map<std::string, size_t>& varToIndex,
                                          const std::vector<double>& objCoeffs)
{
    for (size_t hour = 0; hour < NUMBER_OF_HOURS_PER_WEEK; ++hour)
    {
        const auto it = varToIndex.find(
          dispatchableProductionVarName(areaName, candidateName, hour));
        if (it == varToIndex.end())
        {
            throw std::runtime_error("Failed to find for candidate " + candidateName + " of area "
                                     + areaName + " the dispProdVarIndices of hour "
                                     + std::to_string(hour));
        }
        candidate.dispProdVarIndices[hour] = it->second;
        if (hour == 0)
        {
            candidate.marginalCost = objCoeffs[it->second];
        }
    }
}
} // namespace

void ProblemGenerationForBalancing::fillDispProdVarIndicesAndMarginalCosts(
  const std::shared_ptr<Problem>& problem,
  std::map<std::string, Area>& areas)
{
    auto vars = problem->get_col_names();
    for (auto& var: vars)
    {
        trimTrailingWhitespaces(var);
    }

    std::vector<double> objCoeffs(vars.size());
    problem->get_obj(objCoeffs.data(), 0, static_cast<int>(vars.size()) - 1);

    const auto varToIndex = buildVarToIndex(vars);
    forEachCandidate(areas,
                     [&](const std::string& areaName,
                         const std::string& candidateName,
                         auto& candidate)
                     {
                         setDispProdVarIndicesAndMarginalCost(areaName,
                                                              candidateName,
                                                              candidate,
                                                              varToIndex,
                                                              objCoeffs);
                     });
}

void ProblemGenerationForBalancing::lpsToProblems(const Antares::Solver::LpsFromAntares& lps,
                                                  std::map<std::string, Area>& areas)
{
    std::set<Antares::Solver::WeeklyProblemId> pbIds;
    for (const auto& [pbId, _]: lps.weeklyProblems)
    {
        pbIds.insert(pbId);
    }
    forEachCandidate(areas,
                     [&](const std::string&, const std::string&, CandidateBase& c)
                     { c.prepareBoundsData(pbIds); });

    XpansionProblemsFromAntaresProvider adapter(lps);
    const std::string solverName = problemManager->solverName() == SolverConfig("xpress") ? "xpress"
                                                                                          : "CBC";
    const std::vector<Antares::Solver::WeeklyProblemId> orderedPbIds(pbIds.begin(), pbIds.end());
    std::mutex problemManagerMutex; // ProblemManager::setProblem is not thread safe

    // Compute the candidates bounds data from a problem, then hand it to the problem manager
    auto computeBoundsAndStore =
      [&](const Antares::Solver::WeeklyProblemId& pbId, const std::shared_ptr<Problem>& problem)
    {
        // Each thread only writes the boundsData entry of its own pbId (created beforehand)
        forEachCandidate(areas,
                         [&](const std::string&, const std::string&, CandidateBase& c)
                         { c.computeAndSetOneWeekCapacityData(pbId, problem); });
        std::lock_guard lock(problemManagerMutex);
        problemManager->setProblem(pbId, problem);
    };

    if (!orderedPbIds.empty())
    {
        // Variable indices and marginal costs are read from the first problem only, and must be
        // known before any bounds data is computed: this problem is handled alone
        const auto& firstPbId = orderedPbIds.front();
        auto firstProblem = adapter.provideProblem(solverName,
                                                   problemManager->solverLogManager(),
                                                   firstPbId);

        logger->display_message("Get candidates indices and marginal cost",
                                LogUtils::LOGLEVEL::INFO,
                                PROBLEM_GENERATION_LOGGER_CONTEXT);
        fillDispProdVarIndicesAndMarginalCosts(firstProblem, areas);
        computeBoundsAndStore(firstPbId, firstProblem);

        tbb::parallel_for_each(
          std::next(orderedPbIds.begin()),
          orderedPbIds.end(),
          [&](const Antares::Solver::WeeklyProblemId& pbId)
          {
              auto problem = adapter.provideProblem(solverName,
                                                    problemManager->solverLogManager(),
                                                    pbId);
              logger->display_message("Get candidate bounds data for "
                                        + problemManager->getPbNameFromId(pbId),
                                      LogUtils::LOGLEVEL::INFO,
                                      PROBLEM_GENERATION_LOGGER_CONTEXT);
              computeBoundsAndStore(pbId, problem);
          });
    }

    forEachCandidate(areas,
                     [](const std::string&, const std::string&, CandidateBase& c)
                     { c.updateCapacitiesFromBounds(); });

    logger->display_message("Check inputs against candidate capacity",
                            LogUtils::LOGLEVEL::INFO,
                            PROBLEM_GENERATION_LOGGER_CONTEXT);
    for (const auto& area: areas | std::views::values)
    {
        area.checkDecomCandidatesTypeAgainstDecomCandidateCapacities();
    }

    if (!problemManager->getProblemIds().empty())
    {
        startWeek = std::max(startWeek, problemManager->getFirstProblem()->week);
        std::shared_ptr<Problem> lastProblem = problemManager->getProblemFromId(
          *(problemManager->getProblemIds().rbegin()));
        endWeek = std::min(endWeek, lastProblem->week);
    }
}

void ProblemGenerationForBalancing::lpsToProblems(const Antares::Solver::LpsFromAntares& lps)
{
    lpsToProblems(lps, areas);
}

ProblemGenerationForBalancing::ProblemGenerationForBalancing(
  ConfigurationManager::ConfigDirectories directories,
  std::map<std::string, Area>& areas,
  Logger logger,
  std::shared_ptr<ProblemManager> problemManager):
    ProblemGenerationOptimSimu(std::move(directories),
                               std::move(logger),
                               std::move(problemManager),
                               DeferLoading{}),
    areas(areas)
{
    loadProblemsFromAntares(); // dispatches to our override, areas is initialized
}

std::shared_ptr<ProblemManager> ProblemGenerationForBalancing::generate(
  ConfigurationManager::ConfigDirectories directories,
  std::map<std::string, Area>& areas,
  Logger logger,
  std::shared_ptr<ProblemManager> problemManager)
{
    // The constructor loads the problems (loadProblemsFromAntares -> lpsToProblems)
    ProblemGenerationForBalancing generation(std::move(directories),
                                             areas,
                                             std::move(logger),
                                             std::move(problemManager));
    return generation.problemManager;
}

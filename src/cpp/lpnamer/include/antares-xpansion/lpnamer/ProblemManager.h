#pragma once

#include <filesystem>
#include <map>
#include <mutex>
#include <optional>
#include <string>

#include <antares/solver/lps/LpsFromAntares.h>

#include "antares-xpansion/core/ProblemFormat.h"
#include "antares-xpansion/lpnamer/model/Problem.h"

class ProblemManager
{
public:
    // TODO: add a logger
    ProblemManager(Logger logger,
                   const std::string& solverName = "xpress",
                   const std::string& problemFormat = "OPTIMIZED",
                   bool writePbFiles = false,
                   bool cacheProblems = false,
                   std::optional<std::filesystem::path> problemsPath = std::nullopt);

    ProblemManager(const ProblemManager& problemManagerToCopy);

    ~ProblemManager();

    /**
     * @brief Get the first problem of the set, either read from disk or as stored in memory.
     *
     * @return std::shared_ptr<Problem>
     */
    std::shared_ptr<Problem> getFirstProblem() const
    {
        return getProblemFromId(*problemIds_.begin());
    }

    std::set<Antares::Solver::WeeklyProblemId> getProblemIds() const
    {
        return problemIds_;
    }

    /**
     * @brief Set the Problems object
     *
     * @param problems a map of problems, moved from their origin
     */
    void setProblems(
      std::map<Antares::Solver::WeeklyProblemId, std::shared_ptr<Problem>>& problems);

    bool writePbFiles() const
    {
        return writePbFiles_;
    }

    ProblemFormat problemFormat() const
    {
        return problemFormat_;
    }

    std::string solverName() const
    {
        return solverName_;
    }

    SolverLogManager& solverLogManager()
    {
        return solverLogManager_;
    }

    std::string getPbNameFromId(const Antares::Solver::WeeklyProblemId& pbId) const
    {
        return "problem-" + std::to_string(pbId.year) + "-" + std::to_string(pbId.week)
               + "--optim-nb-1";
    }

    std::shared_ptr<Problem> getProblemFromId(const Antares::Solver::WeeklyProblemId& pbId) const
    {
        if (cacheProblems_)
        {
            return readProblemFromDisk(getPbNameFromId(pbId));
        }
        else
        {
            return problems_.at(pbId);
        }
    }

    std::shared_ptr<Problem> getProblemCloneFromId(
      const Antares::Solver::WeeklyProblemId& pbId) const
    {
        if (cacheProblems_)
        {
            return readProblemFromDisk(getPbNameFromId(pbId));
        }
        else
        {
            return std::shared_ptr<Problem>(problems_.at(pbId)->clone());
        }
    }

    /// @brief Store a problem (on disk and/or in memory). Thread safe: can be called
    /// concurrently for different problems
    void setProblem(const Antares::Solver::WeeklyProblemId& pbId, std::shared_ptr<Problem> pb)
    {
        if (cacheProblems_ || writePbFiles_)
        {
            // problems are written to disk, each in its own file: no lock needed
            saveProblemToFile(pbId, pb, problemsPath_.value());
        }
        std::lock_guard lock(setProblemMutex_);
        problemIds_.emplace(pbId);
        if (!cacheProblems_)
        {
            // problems are stored in memory
            problems_[pbId] = std::move(pb);
        }
    }

    void setProblemSolution(const Antares::Solver::WeeklyProblemId& pbId,
                            const std::vector<double>& solution)
    {
        solutions_[pbId] = solution;
    }

    void storeProblemSolution(std::shared_ptr<Problem> problem)
    {
        std::vector<double> solution(problem->get_ncols());
        problem->get_lp_sol(solution.data(), NULL, NULL);
        setProblemSolution({problem->mc_year, problem->week}, solution);
    }

    /// @brief returns the solution to a problem either from the local solution map (if
    /// cacheProblems), or from the problem itself
    /// @param pbId
    /// @return std::vector<double> Solution of the problem
    std::vector<double> getProblemSolution(const Antares::Solver::WeeklyProblemId& pbId) const;

    void setProblemsPath(const std::filesystem::path& problemsPath)
    {
        problemsPath_ = problemsPath;
    }

    const std::filesystem::path getProblemsPath() const
    {
        return problemsPath_.value_or("");
    }

    void saveProblemToFile(const Antares::Solver::WeeklyProblemId& pbId,
                           std::shared_ptr<Problem> problem,
                           std::filesystem::path& folder) const;

private:
    std::shared_ptr<Problem> readProblemFromDisk(const std::string& problemName) const;

    void setProblemFormat(const ProblemFormat& problemFormat)
    {
        if (solverName_ != SolverConfig("xpress") && problemFormat == ProblemFormat::OPTIMIZED)
        {
            logger_->display_message("The optimized problem format is only compatible with Xpress "
                                     "solver. MPS format will be used.");
            problemFormat_ = ProblemFormat::MPS_FILE;
        }
        else
        {
            problemFormat_ = problemFormat;
        }
    }

    Logger logger_;
    bool cacheProblems_ = false; // for optimization purposes, problems can be read
                                 // from/saved on disk instead of in memory
    bool writePbFiles_ = false;  // save problem files to disk, for analysis purposes for example
    std::string solverName_ = "xpress";
    ProblemFormat problemFormat_ = ProblemFormat::OPTIMIZED; // can be MPS_FILE or OPTIMIZED (SVF)
    std::map<Antares::Solver::WeeklyProblemId, std::shared_ptr<Problem>>
      problems_;                                            // a map storing all problems
    std::set<Antares::Solver::WeeklyProblemId> problemIds_; // a set holding all problem Ids
    std::map<Antares::Solver::WeeklyProblemId, std::vector<double>>
      solutions_; // a map of solutions for all problems
    std::optional<std::filesystem::path>
      problemsPath_ = std::nullopt;     // needed only when reading problems from disk
    SolverFactory solverFactory_;       // needed to construct problems from disk
    SolverLogManager solverLogManager_; // needed to construct problems from disk
    std::mutex setProblemMutex_;        // guards problemIds_ and problems_ in setProblem
};

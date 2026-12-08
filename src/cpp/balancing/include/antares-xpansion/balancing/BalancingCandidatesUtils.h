#pragma once

#include <string>

/// Calls f(candidateName, candidate) on every investment and decommissioning candidate of an area
template<typename AreaT, typename Func>
void forEachCandidateOnArea(AreaT& area, Func&& f)
{
    for (auto& [candidateName, candidate]: area.investmentCandidates)
    {
        f(candidateName, candidate);
    }
    for (auto& [candidateName, candidate]: area.decommissioningCandidates)
    {
        f(candidateName, candidate);
    }
}

/// Calls f(areaName, candidateName, candidate) on every candidate of every area
template<typename AreasT, typename Func>
void forEachCandidate(AreasT& areas, Func&& f)
{
    for (auto& [areaName, area]: areas)
    {
        forEachCandidateOnArea(area,
                               [&](const std::string& candidateName, auto& candidate)
                               { f(areaName, candidateName, candidate); });
    }
}

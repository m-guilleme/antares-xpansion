//
// Created by marechaljas on 27/10/23.
//

#pragma once

#include "antares-xpansion/lpnamer/main/ProblemGenerationOptimSimu.h"

/// @brief Generate in memory the problems used for the water values calculation (see
/// WaterValueCalculation for their modification). Build it, then call generate(): the whole
/// generation is inherited from ProblemGenerationOptimSimu, without any override
class ProblemGenerationForWaterValueCalculation: public ProblemGenerationOptimSimu
{
public:
    using ProblemGenerationOptimSimu::ProblemGenerationOptimSimu;
    ~ProblemGenerationForWaterValueCalculation() override = default;
};

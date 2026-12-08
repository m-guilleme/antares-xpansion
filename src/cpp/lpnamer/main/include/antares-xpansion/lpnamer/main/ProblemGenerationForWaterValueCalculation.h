//
// Created by marechaljas on 27/10/23.
//

#pragma once

#include "antares-xpansion/lpnamer/main/ProblemGenerationOptimSimu.h"

/// @brief Generate in memory the problems used for the water values calculation (see
/// WaterValueCalculation for their modification). Inherits the whole generation from
/// ProblemGenerationOptimSimu, without any override
class ProblemGenerationForWaterValueCalculation: public ProblemGenerationOptimSimu
{
public:
    using ProblemGenerationOptimSimu::ProblemGenerationOptimSimu;
    ~ProblemGenerationForWaterValueCalculation() override = default;
};

#pragma once
///@file

namespace nix {
class Evaluator;

namespace flake {
    void initFlakes(Evaluator * eval);
}
}

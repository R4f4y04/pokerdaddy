#include "poker.hpp"

#include <chrono>

namespace poker {
Result serial(const Prepared& prepared) {
    Result result;
    const auto start = std::chrono::steady_clock::now();
    for (std::uint64_t index = 0; index < prepared.scenario.trials; ++index)
        trial(prepared, index, result.tally);
    const double elapsed = std::chrono::duration<double, std::milli>(
        std::chrono::steady_clock::now() - start).count();
    result.workers.push_back({0, result.tally.completed, elapsed, 0});
    return result;
}
} // namespace poker

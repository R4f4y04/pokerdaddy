#pragma once

#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace poker {
using Card = std::uint8_t;
using Score = std::uint32_t;
constexpr int max_opponents = 8;

Card parse_card(const std::string& text);
std::vector<Card> parse_cards(const std::string& text);
std::string card_text(Card card);
// Internal evaluator precondition: five to seven distinct card IDs in [0, 51].
// analyze() validates all user-supplied cards before evaluation.
Score evaluate(const Card* cards, int count);
std::string category_name(Score score);

// Independent trials are identified by their index, never by their worker.
struct Random {
    std::uint64_t state;
    std::uint64_t next();
    std::uint64_t bounded(std::uint64_t bound);
};

struct Scenario {
    std::array<Card, 2> hero{};
    std::vector<Card> board;
    int opponents = 3;
    std::uint64_t trials = 200000;
    std::uint64_t seed = 2026;
};
enum class Mode { serial, static_schedule, dynamic_schedule };
struct Options {
    Mode mode = Mode::static_schedule;
    int workers = 4;
    int chunk = 1024;
};
struct Tally {
    // shares[k] counts outcomes where hero shares the best hand with k players.
    // shares[1] is an outright win; losses have a zero share.
    std::array<std::uint64_t, max_opponents + 2> shares{};
    std::uint64_t losses = 0;
    std::uint64_t completed = 0;
    std::uint64_t trial_index_sum = 0;
    std::uint64_t trial_index_xor = 0;
    void add(const Tally& other);
};
struct Worker {
    int id = 0;
    std::uint64_t trials = 0;
    double loop_ms = 0;
    double barrier_wait_ms = 0;
};
struct Result {
    Tally tally;
    std::vector<Worker> workers;
    double elapsed_ms = 0;
    double win = 0;
    double tie = 0;
    double loss = 0;
    double equity = 0;
    double equity_low = 0;
    double equity_high = 0;
    bool terminal = false;
};
struct Prepared {
    Scenario scenario;
    std::array<Card, 52> unseen{};
    int unseen_count = 0;
};

void validate(const Scenario& scenario, const Options& options);
Prepared prepare(const Scenario& scenario);
void trial(const Prepared& prepared, std::uint64_t index, Tally& tally);
Result serial(const Prepared& prepared);
Result parallel(const Prepared& prepared, const Options& options);
Result analyze(const Scenario& scenario, const Options& options);
std::string mode_name(Mode mode);
} // namespace poker

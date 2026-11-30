#include "poker.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <stdexcept>

namespace poker {
std::uint64_t Random::next() {
    std::uint64_t value = (state += UINT64_C(0x9e3779b97f4a7c15));
    value = (value ^ (value >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    value = (value ^ (value >> 27)) * UINT64_C(0x94d049bb133111eb);
    return value ^ (value >> 31);
}
std::uint64_t Random::bounded(std::uint64_t bound) {
    // Rejection removes modulo bias. bound is always positive in our partial shuffle.
    const auto threshold = (std::uint64_t{0} - bound) % bound;
    for (;;) {
        const auto value = next();
        if (value >= threshold) return value % bound;
    }
}
void Tally::add(const Tally& other) {
    for (std::size_t i = 0; i < shares.size(); ++i) shares[i] += other.shares[i];
    losses += other.losses;
    completed += other.completed;
    trial_index_sum += other.trial_index_sum;
    trial_index_xor ^= other.trial_index_xor;
}
void validate(const Scenario& scenario, const Options& options) {
    if (scenario.opponents < 0 || scenario.opponents > max_opponents)
        throw std::invalid_argument("Choose zero to eight active opponents.");
    if (scenario.board.size() != 0 && scenario.board.size() != 3 &&
        scenario.board.size() != 4 && scenario.board.size() != 5)
        throw std::invalid_argument("The board must contain zero, three, four, or five cards.");
    if (scenario.trials == 0 || scenario.trials > 100000000)
        throw std::invalid_argument("Trials must be between 1 and 100000000.");
    if (options.workers < 1 || options.workers > 128)
        throw std::invalid_argument("Workers must be between 1 and 128.");
    if (options.chunk < 1 || options.chunk > 1000000)
        throw std::invalid_argument("Chunk size must be between 1 and 1000000.");
    std::array<bool, 52> used{};
    auto accept = [&](Card card) {
        if (card >= 52) throw std::invalid_argument("Card index is outside the deck.");
        if (used[card]) throw std::invalid_argument("A card is selected more than once: " + card_text(card));
        used[card] = true;
    };
    for (Card card : scenario.hero) accept(card);
    for (Card card : scenario.board) accept(card);
}
Prepared prepare(const Scenario& scenario) {
    Prepared prepared;
    prepared.scenario = scenario;
    std::array<bool, 52> known{};
    for (Card card : scenario.hero) known[card] = true;
    for (Card card : scenario.board) known[card] = true;
    for (int card = 0; card < 52; ++card)
        if (!known[card]) prepared.unseen[prepared.unseen_count++] = static_cast<Card>(card);
    return prepared;
}
void trial(const Prepared& prepared, std::uint64_t index, Tally& tally) {
    Random index_random{index ^ UINT64_C(0xd1b54a32d192ed03)};
    Random random{prepared.scenario.seed ^ index_random.next()};
    std::array<Card, 52> deck{};
    std::copy_n(prepared.unseen.begin(), prepared.unseen_count, deck.begin());
    int drawn = 0;
    auto draw = [&]() {
        const int pick = drawn + static_cast<int>(random.bounded(prepared.unseen_count - drawn));
        std::swap(deck[drawn], deck[pick]);
        return deck[drawn++];
    };
    std::array<Card, 7> hand{};
    for (std::size_t i = 0; i < prepared.scenario.board.size(); ++i) hand[i] = prepared.scenario.board[i];
    for (std::size_t i = prepared.scenario.board.size(); i < 5; ++i) hand[i] = draw();
    hand[5] = prepared.scenario.hero[0];
    hand[6] = prepared.scenario.hero[1];
    const Score hero_score = evaluate(hand.data(), 7);
    Score best = hero_score;
    int winners = 1;
    for (int opponent = 0; opponent < prepared.scenario.opponents; ++opponent) {
        hand[5] = draw();
        hand[6] = draw();
        const Score score = evaluate(hand.data(), 7);
        if (score > best) { best = score; winners = 1; }
        else if (score == best) ++winners;
    }
    if (hero_score == best) ++tally.shares[winners];
    else ++tally.losses;
    ++tally.completed;
    tally.trial_index_sum += index;
    tally.trial_index_xor ^= index;
}
Result analyze(const Scenario& scenario, const Options& options) {
    validate(scenario, options);
    const auto start = std::chrono::steady_clock::now();
    Result result;
    if (scenario.opponents == 0) {
        result.terminal = true;
        result.win = result.equity = result.equity_low = result.equity_high = 1;
    } else {
        const auto prepared = prepare(scenario);
        result = options.mode == Mode::serial ? serial(prepared) : parallel(prepared, options);
        const auto n = result.tally.completed;
        if (n != scenario.trials) throw std::runtime_error("Simulation did not complete every trial.");
        result.win = static_cast<double>(result.tally.shares[1]) / n;
        result.loss = static_cast<double>(result.tally.losses) / n;
        long double equity_total = 0;
        std::uint64_t ties = 0;
        for (std::size_t k = 1; k < result.tally.shares.size(); ++k) {
            equity_total += static_cast<long double>(result.tally.shares[k]) / k;
            if (k > 1) ties += result.tally.shares[k];
        }
        result.tie = static_cast<double>(ties) / n;
        result.equity = static_cast<double>(equity_total / n);
        // Hoeffding's inequality for the bounded [0,1] pot share of each trial.
        // This conservative 95% sampling bound does not claim model accuracy.
        const double margin = std::sqrt(std::log(40.0) / (2.0 * static_cast<double>(n)));
        result.equity_low = std::max(0.0, result.equity - margin);
        result.equity_high = std::min(1.0, result.equity + margin);
    }
    result.elapsed_ms = std::chrono::duration<double, std::milli>(
        std::chrono::steady_clock::now() - start).count();
    return result;
}
std::string mode_name(Mode mode) {
    switch (mode) {
        case Mode::serial: return "serial";
        case Mode::static_schedule: return "static";
        case Mode::dynamic_schedule: return "dynamic";
    }
    throw std::invalid_argument("Unknown execution mode.");
}
} // namespace poker

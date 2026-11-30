#include "poker.hpp"

#include <algorithm>
#include <cmath>
#include <functional>
#include <iostream>
#include <numeric>
#include <stdexcept>

namespace {
int checks = 0;
void require(bool condition, const std::string& message) {
    ++checks;
    if (!condition) throw std::runtime_error(message);
}
poker::Score score(const std::string& text) {
    const auto cards = poker::parse_cards(text);
    return poker::evaluate(cards.data(), static_cast<int>(cards.size()));
}
// Deliberately separate, sorted-five-card evaluator. The optimized seven-card
// evaluator is checked against the best of all 21 five-card subsets.
poker::Score reference_five(const std::array<poker::Card, 5>& cards) {
    std::array<int, 5> ranks{};
    bool flush = true;
    for (int i = 0; i < 5; ++i) {
        ranks[i] = cards[i] / 4 + 2;
        flush = flush && cards[i] % 4 == cards[0] % 4;
    }
    std::sort(ranks.begin(), ranks.end(), std::greater<int>());
    bool straight = true;
    for (int i = 1; i < 5; ++i) straight = straight && ranks[i - 1] == ranks[i] + 1;
    int straight_top = straight ? ranks[0] : 0;
    if (ranks == std::array<int, 5>{14, 5, 4, 3, 2}) straight_top = 5;
    std::vector<std::pair<int, int>> groups;
    for (int rank : ranks) {
        auto it = std::find_if(groups.begin(), groups.end(), [rank](const auto& group) { return group.second == rank; });
        if (it == groups.end()) groups.emplace_back(1, rank);
        else ++it->first;
    }
    std::sort(groups.begin(), groups.end(), std::greater<std::pair<int, int>>());
    int category = 0;
    std::array<int, 5> ordered = ranks;
    if (straight_top && flush) { category = 8; ordered = {straight_top, 0, 0, 0, 0}; }
    else if (groups[0].first == 4) { category = 7; ordered = {groups[0].second, groups[1].second, 0, 0, 0}; }
    else if (groups[0].first == 3 && groups[1].first == 2) {
        category = 6; ordered = {groups[0].second, groups[1].second, 0, 0, 0};
    }
    else if (flush) category = 5;
    else if (straight_top) { category = 4; ordered = {straight_top, 0, 0, 0, 0}; }
    else if (groups[0].first == 3) {
        category = 3; ordered = {groups[0].second, groups[1].second, groups[2].second, 0, 0};
    }
    else if (groups[0].first == 2 && groups[1].first == 2) {
        category = 2; ordered = {groups[0].second, groups[1].second, groups[2].second, 0, 0};
    }
    else if (groups[0].first == 2) {
        category = 1; ordered = {groups[0].second, groups[1].second, groups[2].second, groups[3].second, 0};
    }
    poker::Score value = static_cast<poker::Score>(category);
    for (int rank : ordered) value = (value << 4) | static_cast<poker::Score>(rank);
    return value;
}
void evaluator_checks() {
    require(poker::card_text(poker::parse_card("10S")) == "Ts", "Card notation normalization");
    require(score("As 2h 3c 4d 5s") < score("2s 3h 4c 5d 6s"), "Ace-low straight ordering");
    require(score("As Qs Js Ts 2s 7d 2d") < score("Jh Jd Js 2s 2d 7d Ts"), "Full house beats flush");
    require(score("As Ah Ac Ks Kh Kc 2d") == score("As Ah Ac Ks Kh"), "Two trips choose full house");
    require(score("As Ah Ks Kh Qs Qh 2c") == score("As Ah Ks Kh Qs"), "Three pairs choose best kicker");
    require(score("As Ks Qs Js Ts 2h 3d") == score("As Ks Qs Js Ts 9h 8d"), "Board plays without hole cards");
    require(score("As Ah Ks Qh 9c") > score("Ac Ad Kc Qd 8s"), "Last kicker breaks a tie");
    require(score("As Ks 8s 7s 5s 3s 2s") == score("As Ks 8s 7s 5s"), "Best five flush cards");
    poker::Random random{2026};
    for (int sample = 0; sample < 10000; ++sample) {
        std::array<poker::Card, 52> deck{};
        std::iota(deck.begin(), deck.end(), 0);
        for (int i = 0; i < 7; ++i) std::swap(deck[i], deck[i + random.bounded(52 - i)]);
        poker::Score expected = 0;
        for (int a = 0; a < 7; ++a) for (int b = a + 1; b < 7; ++b) {
            std::array<poker::Card, 5> five{};
            int n = 0;
            for (int i = 0; i < 7; ++i) if (i != a && i != b) five[n++] = deck[i];
            expected = std::max(expected, reference_five(five));
        }
        require(poker::evaluate(deck.data(), 7) == expected, "Seven-card result differs from exhaustive subsets");
    }
}
void simulation_checks() {
    poker::Scenario scenario;
    scenario.hero = {poker::parse_card("As"), poker::parse_card("Qs")};
    scenario.trials = 1003; // Deliberately not divisible by 2, 3, 4, or 8 workers.
    poker::Options options;
    for (const auto& board : {"", "Js 7d 2s", "Js 7d 2s Ts", "Js 7d 2s Ts 2d"}) {
        scenario.board = poker::parse_cards(board);
        for (int opponents : {1, 3, 8}) {
            scenario.opponents = opponents;
            options.mode = poker::Mode::serial;
            const auto reference = poker::analyze(scenario, options);
            require(reference.tally.completed == scenario.trials, "Normal trial count");
            require(std::abs(reference.win + reference.tie + reference.loss - 1) < 1e-12, "Outcome probabilities sum to one");
            for (auto mode : {poker::Mode::static_schedule, poker::Mode::dynamic_schedule}) {
                options.mode = mode;
                options.chunk = 37;
                for (int workers : {1, 2, 3, 4, 8}) {
                    options.workers = workers;
                    const auto result = poker::analyze(scenario, options);
                    require(result.tally.shares == reference.tally.shares && result.tally.losses == reference.tally.losses,
                            "Serial/parallel integer counts must match exactly");
                    require(result.equity == reference.equity, "Equity is derived deterministically from integer counts");
                    require(result.tally.trial_index_sum == scenario.trials * (scenario.trials - 1) / 2,
                            "Every trial index contributes to the expected sum");
                    require(result.tally.trial_index_xor == reference.tally.trial_index_xor, "Trial index XOR matches");
                    std::uint64_t worker_total = 0;
                    for (const auto& worker : result.workers) worker_total += worker.trials;
                    require(worker_total == scenario.trials, "Worker totals include every trial");
                }
            }
        }
    }
    scenario.hero = {poker::parse_card("2c"), poker::parse_card("3d")};
    scenario.board = poker::parse_cards("As Ks Qs Js Ts");
    scenario.opponents = 2;
    const auto royal = poker::analyze(scenario, options);
    require(royal.tally.shares[3] == scenario.trials && royal.tie == 1, "Royal board is always a three-way tie");
    require(std::abs(royal.equity - 1.0 / 3) < 1e-15, "Three-way split has one-third equity");
    scenario.trials = 3;
    options.workers = 8;
    require(poker::analyze(scenario, options).tally.completed == 3, "More workers than trials");
    scenario.opponents = 0;
    const auto folded = poker::analyze(scenario, options);
    require(folded.terminal && folded.equity == 1 && folded.tally.completed == 0 && folded.workers.empty(),
            "All opponents folded: award pot without simulation");
    scenario.opponents = 1;
    scenario.board = poker::parse_cards("2c Ks Qs Js Ts");
    bool rejected = false;
    try { poker::analyze(scenario, options); } catch (const std::invalid_argument&) { rejected = true; }
    require(rejected, "Duplicate cards rejected");
    scenario.board = poker::parse_cards("Ks Qs");
    rejected = false;
    try { poker::analyze(scenario, options); } catch (const std::invalid_argument&) { rejected = true; }
    require(rejected, "Incomplete flop rejected");
}
void exhaustive_checks() {
    std::array<std::uint64_t, 9> frequencies{};
    std::array<poker::Card, 5> hand{};
    for (int a = 0; a < 48; ++a) for (int b = a + 1; b < 49; ++b)
    for (int c = b + 1; c < 50; ++c) for (int d = c + 1; d < 51; ++d)
    for (int e = d + 1; e < 52; ++e) {
        hand = {static_cast<poker::Card>(a), static_cast<poker::Card>(b), static_cast<poker::Card>(c),
                static_cast<poker::Card>(d), static_cast<poker::Card>(e)};
        const auto actual = poker::evaluate(hand.data(), 5);
        require(actual == reference_five(hand), "Exhaustive five-card rank differs from reference");
        ++frequencies[actual >> 20];
    }
    const std::array<std::uint64_t, 9> expected{1302540, 1098240, 123552, 54912, 10200, 5108, 3744, 624, 40};
    require(frequencies == expected, "All 2598960 five-card hands match category frequencies");
}
} // namespace
int main(int argc, char** argv) {
    try {
        if (argc > 1 && std::string(argv[1]) == "--exhaustive") exhaustive_checks();
        else { evaluator_checks(); simulation_checks(); }
        std::cout << "Passed " << checks << " checks.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAILED after " << checks << " checks: " << error.what() << '\n';
        return 1;
    }
}

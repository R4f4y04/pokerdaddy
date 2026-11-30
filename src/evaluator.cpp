#include "poker.hpp"

#include <initializer_list>
#include <stdexcept>

namespace poker {
namespace {
Score pack(int category, const std::array<int, 5>& ranks) {
    Score score = static_cast<Score>(category);
    for (int rank : ranks) score = (score << 4) | static_cast<Score>(rank);
    return score;
}
int straight_high(unsigned mask) {
    for (int high = 14; high >= 6; --high)
        if ((mask & (31u << (high - 4))) == (31u << (high - 4))) return high;
    constexpr unsigned wheel = (1u << 14) | (1u << 5) | (1u << 4) | (1u << 3) | (1u << 2);
    return (mask & wheel) == wheel ? 5 : 0;
}
std::array<int, 5> highest(unsigned mask) {
    std::array<int, 5> ranks{};
    int n = 0;
    for (int rank = 14; rank >= 2 && n < 5; --rank)
        if (mask & (1u << rank)) ranks[n++] = rank;
    return ranks;
}
} // namespace

Score evaluate(const Card* cards, int count) {
    if (count < 5 || count > 7) throw std::invalid_argument("Evaluate five to seven cards.");
    std::array<int, 15> counts{};
    std::array<int, 4> suit_counts{};
    std::array<unsigned, 4> suit_masks{};
    unsigned mask = 0;
    for (int i = 0; i < count; ++i) {
        const int rank = cards[i] / 4 + 2, suit = cards[i] % 4;
        ++counts[rank];
        ++suit_counts[suit];
        suit_masks[suit] |= 1u << rank;
        mask |= 1u << rank;
    }
    int flush_suit = -1;
    for (int suit = 0; suit < 4; ++suit) {
        if (suit_counts[suit] >= 5) {
            flush_suit = suit;
            const int high = straight_high(suit_masks[suit]);
            if (high) return pack(8, {high, 0, 0, 0, 0});
        }
    }
    int four = 0, trip = 0;
    for (int rank = 14; rank >= 2; --rank) {
        if (counts[rank] == 4) four = rank;
        if (!trip && counts[rank] >= 3) trip = rank;
    }
    if (four) {
        const auto kickers = highest(mask & ~(1u << four));
        return pack(7, {four, kickers[0], 0, 0, 0});
    }
    if (trip) {
        for (int rank = 14; rank >= 2; --rank)
            if (rank != trip && counts[rank] >= 2) return pack(6, {trip, rank, 0, 0, 0});
    }
    if (flush_suit >= 0) return pack(5, highest(suit_masks[flush_suit]));
    const int straight = straight_high(mask);
    if (straight) return pack(4, {straight, 0, 0, 0, 0});
    if (trip) {
        const auto kickers = highest(mask & ~(1u << trip));
        return pack(3, {trip, kickers[0], kickers[1], 0, 0});
    }
    int first_pair = 0, second_pair = 0;
    for (int rank = 14; rank >= 2; --rank) {
        if (counts[rank] >= 2) {
            if (!first_pair) first_pair = rank;
            else if (!second_pair) second_pair = rank;
        }
    }
    if (second_pair) {
        const auto kickers = highest(mask & ~(1u << first_pair) & ~(1u << second_pair));
        return pack(2, {first_pair, second_pair, kickers[0], 0, 0});
    }
    if (first_pair) {
        const auto kickers = highest(mask & ~(1u << first_pair));
        return pack(1, {first_pair, kickers[0], kickers[1], kickers[2], 0});
    }
    return pack(0, highest(mask));
}

std::string category_name(Score score) {
    static const std::array<const char*, 9> names{
        "High card", "One pair", "Two pair", "Three of a kind", "Straight",
        "Flush", "Full house", "Four of a kind", "Straight flush"};
    if ((score >> 20) == 8 && ((score >> 16) & 15) == 14) return "Royal flush";
    return names.at(score >> 20);
}
} // namespace poker

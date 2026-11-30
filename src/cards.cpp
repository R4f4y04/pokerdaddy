#include "poker.hpp"

#include <algorithm>
#include <cctype>
#include <sstream>
#include <stdexcept>

namespace poker {
Card parse_card(const std::string& input) {
    std::string text = input;
    if (text.size() == 3 && text.substr(0, 2) == "10") text = "T" + text.substr(2);
    if (text.size() != 2) throw std::invalid_argument("Use card codes such as As, Qh, or 10d.");
    const std::string ranks = "23456789TJQKA";
    const std::string suits = "cdhs";
    auto rank = ranks.find(static_cast<char>(std::toupper(static_cast<unsigned char>(text[0]))));
    auto suit = suits.find(static_cast<char>(std::tolower(static_cast<unsigned char>(text[1]))));
    if (rank == std::string::npos || suit == std::string::npos)
        throw std::invalid_argument("Invalid card: " + input);
    return static_cast<Card>(rank * 4 + suit);
}

std::vector<Card> parse_cards(const std::string& input) {
    std::string text = input;
    std::replace(text.begin(), text.end(), ',', ' ');
    std::istringstream stream(text);
    std::vector<Card> cards;
    std::string token;
    while (stream >> token) cards.push_back(parse_card(token));
    return cards;
}

std::string card_text(Card card) {
    if (card >= 52) throw std::invalid_argument("Card index is outside the deck.");
    return std::string(1, "23456789TJQKA"[card / 4]) + "cdhs"[card % 4];
}
} // namespace poker

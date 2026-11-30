#include "poker.hpp"

#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>

namespace {
std::string quoted(const std::string& text) {
    std::ostringstream out;
    out << '"';
    for (unsigned char ch : text) {
        if (ch == '"' || ch == '\\') out << '\\' << ch;
        else if (ch == '\n') out << "\\n";
        else if (ch == '\r') out << "\\r";
        else if (ch == '\t') out << "\\t";
        else if (ch < 32) out << '?';
        else out << ch;
    }
    out << '"';
    return out.str();
}
std::uint64_t integer(const std::string& value) {
    if (value.empty() || value.find_first_not_of("0123456789") != std::string::npos)
        throw std::invalid_argument("Expected an unsigned whole number: " + value);
    std::size_t end = 0;
    const auto parsed = std::stoull(value, &end);
    if (end != value.size()) throw std::invalid_argument("Invalid whole number.");
    return parsed;
}
int small_integer(const std::string& value) {
    const auto parsed = integer(value);
    if (parsed > static_cast<std::uint64_t>(std::numeric_limits<int>::max()))
        throw std::invalid_argument("Number is too large.");
    return static_cast<int>(parsed);
}
double chips(const std::string& value) {
    std::size_t end = 0;
    const double parsed = std::stod(value, &end);
    if (end != value.size() || !std::isfinite(parsed) || parsed < 0)
        throw std::invalid_argument("Chip amounts must be finite and nonnegative.");
    if (parsed > 1000000000000.0) throw std::invalid_argument("Chip amount is too large.");
    return parsed;
}
void card_array(std::ostream& out, const std::vector<poker::Card>& cards) {
    out << '[';
    for (std::size_t i = 0; i < cards.size(); ++i) {
        if (i) out << ',';
        out << quoted(poker::card_text(cards[i]));
    }
    out << ']';
}
void output(const poker::Scenario& scenario, const poker::Options& options,
            const poker::Result& result, bool has_call, double pot, double call) {
    auto& out = std::cout;
    out << std::setprecision(12);
    out << "{\"version\":\"0.1.0\",\"build\":{\"compiler\":";
    #ifdef __VERSION__
    out << quoted(__VERSION__);
    #else
    out << quoted("MSVC " + std::to_string(_MSC_VER));
    #endif
    out << ",\"openmp\":" << _OPENMP << ",\"release\":";
    #ifdef NDEBUG
    out << "true";
    #else
    out << "false";
    #endif
    out << "},\"scenario\":{\"hero\":";
    card_array(out, {scenario.hero[0], scenario.hero[1]});
    out << ",\"board\":";
    card_array(out, scenario.board);
    out << ",\"opponents\":" << scenario.opponents << ",\"seed\":" << quoted(std::to_string(scenario.seed))
        << "},\"mode\":" << quoted(poker::mode_name(options.mode))
        << ",\"requested_workers\":" << options.workers
        << ",\"actual_workers\":" << result.workers.size()
        << ",\"chunk_size\":" << (options.mode == poker::Mode::dynamic_schedule ? options.chunk : 0)
        << ",\"trials_requested\":" << scenario.trials
        << ",\"trials_completed\":" << result.tally.completed
        << ",\"counts\":{\"wins\":" << result.tally.shares[1]
        << ",\"losses\":" << result.tally.losses << ",\"ties\":";
    std::uint64_t ties = 0;
    for (std::size_t k = 2; k < result.tally.shares.size(); ++k) ties += result.tally.shares[k];
    out << ties << ",\"split_counts\":[";
    for (std::size_t k = 0; k < result.tally.shares.size(); ++k) {
        if (k) out << ',';
        out << result.tally.shares[k];
    }
    out << "],\"trial_index_sum\":" << quoted(std::to_string(result.tally.trial_index_sum))
        << ",\"trial_index_xor\":" << quoted(std::to_string(result.tally.trial_index_xor))
        << "},\"probabilities\":{\"win\":" << result.win << ",\"tie\":" << result.tie
        << ",\"loss\":" << result.loss << "},\"equity\":" << result.equity
        << ",\"equity_interval\":{\"low\":" << result.equity_low << ",\"high\":" << result.equity_high
        << ",\"confidence\":0.95,\"method\":\"Hoeffding\"},\"terminal\":" << (result.terminal ? "true" : "false")
        << ",\"elapsed_ms\":" << result.elapsed_ms
        << ",\"trials_per_second\":" << (result.elapsed_ms > 0 ? result.tally.completed * 1000.0 / result.elapsed_ms : 0);
    std::string made_hand;
    if (scenario.board.empty()) made_hand = scenario.hero[0] / 4 == scenario.hero[1] / 4 ? "Pocket pair" : "Unpaired";
    else {
        std::vector<poker::Card> known = scenario.board;
        known.insert(known.end(), scenario.hero.begin(), scenario.hero.end());
        made_hand = poker::category_name(poker::evaluate(known.data(), static_cast<int>(known.size())));
    }
    out << ",\"made_hand\":" << quoted(made_hand) << ",\"workers\":[";
    for (std::size_t i = 0; i < result.workers.size(); ++i) {
        if (i) out << ',';
        const auto& worker = result.workers[i];
        out << "{\"id\":" << worker.id << ",\"trials\":" << worker.trials
            << ",\"loop_ms\":" << worker.loop_ms << ",\"barrier_wait_ms\":" << worker.barrier_wait_ms << '}';
    }
    out << "],\"call_analysis\":";
    if (!has_call || result.terminal) out << "null";
    else out << "{\"pot_before_call\":" << pot << ",\"amount_to_call\":" << call
             << ",\"break_even_equity\":" << (call > 0 ? call / (pot + call) : 0)
             << ",\"expected_chip_value\":" << result.equity * (pot + call) - call << '}';
    out << "}\n";
}
} // namespace

int main(int argc, char** argv) {
    try {
        std::map<std::string, std::string> args;
        const std::set<std::string> allowed{
            "--hero", "--board", "--opponents", "--trials", "--seed", "--mode",
            "--threads", "--chunk", "--pot", "--call"};
        for (int i = 1; i < argc; ++i) {
            const std::string key = argv[i];
            if (key == "--help") {
                std::cout << "PokerDaddy 0.1.0 - Texas Hold'em hand analyzer\n\n"
                    "pokerdaddy --hero \"As Qs\" [--board \"Js 7d 2s\"] [options]\n"
                    "  --opponents 0..8        Active opponents (default 3)\n"
                    "  --trials 1..100000000   Monte Carlo trials (default 200000)\n"
                    "  --seed N               Reproducible unsigned 64-bit seed (default 2026)\n"
                    "  --mode serial|static|dynamic  Execution design (default static)\n"
                    "  --threads 1..128       Requested workers (default 4)\n"
                    "  --chunk N              Dynamic scheduling chunk (default 1024)\n"
                    "  --pot N --call N       Pot before your call and amount to call\n\n"
                    "Outputs JSON. Board length must be 0, 3, 4, or 5. No side pots or fees.\n";
                return 0;
            }
            if (!allowed.count(key)) throw std::invalid_argument("Unknown option: " + key);
            if (i + 1 >= argc || args.count(key)) throw std::invalid_argument("Missing or repeated option: " + key);
            args[key] = argv[++i];
        }
        if (!args.count("--hero")) throw std::invalid_argument("Provide your two cards with --hero \"As Qs\".");
        poker::Scenario scenario;
        poker::Options options;
        const auto hero = poker::parse_cards(args.at("--hero"));
        if (hero.size() != 2) throw std::invalid_argument("Exactly two private cards are required.");
        scenario.hero = {hero[0], hero[1]};
        if (args.count("--board")) scenario.board = poker::parse_cards(args.at("--board"));
        if (args.count("--opponents")) scenario.opponents = small_integer(args.at("--opponents"));
        if (args.count("--trials")) scenario.trials = integer(args.at("--trials"));
        if (args.count("--seed")) scenario.seed = integer(args.at("--seed"));
        if (args.count("--threads")) options.workers = small_integer(args.at("--threads"));
        if (args.count("--chunk")) options.chunk = small_integer(args.at("--chunk"));
        if (args.count("--mode")) {
            const auto mode = args.at("--mode");
            if (mode == "serial") options.mode = poker::Mode::serial;
            else if (mode == "static") options.mode = poker::Mode::static_schedule;
            else if (mode == "dynamic") options.mode = poker::Mode::dynamic_schedule;
            else throw std::invalid_argument("Mode must be serial, static, or dynamic.");
        }
        if (args.count("--pot") != args.count("--call")) throw std::invalid_argument("Provide both --pot and --call.");
        const bool has_call = args.count("--pot") != 0;
        const double pot = has_call ? chips(args.at("--pot")) : 0;
        const double call = has_call ? chips(args.at("--call")) : 0;
        const auto result = poker::analyze(scenario, options);
        output(scenario, options, result, has_call, pot, call);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "{\"error\":" << quoted(error.what()) << "}\n";
        return 2;
    }
}

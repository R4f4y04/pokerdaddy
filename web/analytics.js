(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.PokerAnalytics = api;
})(globalThis, function () {
  "use strict";

  function choose(n, k) {
    if (!Number.isInteger(n) || !Number.isInteger(k) || n < 0 || n > 52) {
      throw new RangeError("Card combination inputs must be integers within one deck.");
    }
    if (k < 0 || k > n) return 0n;
    k = Math.min(k, n - k);
    let result = 1n;
    for (let i = 1; i <= k; i += 1) result = result * BigInt(n - k + i) / BigInt(i);
    return result;
  }

  function dealSpace(boardCount, opponents) {
    if (![0, 3, 4, 5].includes(boardCount) || !Number.isInteger(opponents) || opponents < 0 || opponents > 8) {
      throw new RangeError("Use a legal board and zero to eight opponents.");
    }
    const unseen = 50 - boardCount;
    const missingBoard = 5 - boardCount;
    const boardCompletions = choose(unseen, missingBoard);
    let available = unseen - missingBoard;
    let opponentAssignments = 1n;
    const opponentFactors = [];
    for (let i = 0; i < opponents; i += 1) {
      const factor = choose(available, 2);
      opponentAssignments *= factor;
      opponentFactors.push({ available, combinations: factor });
      available -= 2;
    }
    return {
      unseen, missingBoard, opponentCards: opponents * 2, boardCompletions,
      opponentAssignments, opponentFactors, finalDeals: boardCompletions * opponentAssignments,
    };
  }

  function facts(value) {
    const n = value.trials_completed;
    const counts = value.counts;
    const terms = counts.split_counts.flatMap((count, players) =>
      players > 0 && count > 0 ? [{ count, players }] : []);
    const splitWins = counts.split_counts[1] || 0;
    const splitTies = counts.split_counts.slice(2).reduce((total, count) => total + count, 0);
    if (counts.wins !== splitWins || counts.ties !== splitTies || counts.wins + counts.ties + counts.losses !== n) {
      throw new Error("The recorded outcome counts do not agree.");
    }
    if (value.terminal) {
      if (n !== 0 || value.scenario.opponents !== 0) throw new Error("Invalid terminal estimate.");
      return { terminal: true, trials: 0, handsEvaluated: 0, cardsDrawn: 0, terms: [], equity: 1, margin: 0 };
    }
    if (n <= 0) throw new Error("A sampled estimate needs at least one trial.");
    const weightedWins = terms.reduce((total, term) => total + term.count / term.players, 0);
    const equity = weightedWins / n;
    if (Math.abs(equity - value.equity) > 1e-10) throw new Error("The recorded equity does not match its split counts.");
    const space = dealSpace(value.scenario.board.length, value.scenario.opponents);
    return {
      terminal: false, trials: n, handsEvaluated: n * (value.scenario.opponents + 1),
      cardsDrawn: n * (space.missingBoard + space.opponentCards),
      terms, weightedWins, equity, margin: Math.sqrt(Math.log(40) / (2 * n)), space,
    };
  }

  function comparisonMatches(record, comparison) {
    if (!record || !comparison || !comparison.scenario) return false;
    const value = record.result;
    return JSON.stringify(value.scenario) === JSON.stringify(comparison.scenario) &&
      value.trials_completed === comparison.trials && record.snapshot.workers === comparison.workers &&
      record.snapshot.chunk === comparison.chunk &&
      JSON.stringify(value.counts) === JSON.stringify(comparison.counts);
  }

  function exportRecord(record, comparison) {
    const derived = facts(record.result);
    return {
      format: "pokerdaddy-estimate-v1",
      recorded_at_utc: record.recordedAt,
      state: {
        hero: record.result.scenario.hero, board: record.result.scenario.board,
        opponents: record.result.scenario.opponents, pot: record.snapshot.pot, call: record.snapshot.call,
      },
      engine_result: record.result,
      derived: {
        hands_evaluated: derived.handsEvaluated, cards_drawn: derived.cardsDrawn,
        possible_final_deals: derived.space ? derived.space.finalDeals.toString() : null,
        possible_final_deals_definition: derived.space ?
          "Unordered missing board cards and unordered private pairs, with distinct opponent seats. This is a combinatorial count, not the number of unique trials sampled." : null,
        confidence_method: derived.terminal ? "Terminal poker rule; no simulation." : "Two-sided 95% Hoeffding sampling bound.",
      },
      comparison: comparisonMatches(record, comparison) ? comparison : null,
    };
  }

  return Object.freeze({ choose, dealSpace, facts, comparisonMatches, exportRecord });
});

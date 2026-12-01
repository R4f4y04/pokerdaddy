const test = require("node:test");
const assert = require("node:assert/strict");
const analytics = require("../web/analytics.js");

function result(overrides = {}) {
  return {
    scenario: { hero: ["As", "Qs"], board: ["Js", "7d", "2s"], opponents: 3, seed: "2026" },
    trials_completed: 100,
    counts: { wins: 20, ties: 30, losses: 50, split_counts: [0, 20, 12, 12, 6, 0, 0, 0, 0, 0] },
    equity: (20 + 12 / 2 + 12 / 3 + 6 / 4) / 100,
    terminal: false,
    ...overrides,
  };
}

test("card combinations use exact integer arithmetic", () => {
  assert.equal(analytics.choose(50, 5), 2118760n);
  assert.equal(analytics.choose(47, 2), 1081n);
  assert.equal(analytics.choose(45, 2), 990n);
  assert.equal(analytics.choose(52, 26), 495918532948104n);
  assert.equal(analytics.choose(5, 0), 1n);
  assert.equal(analytics.choose(5, 6), 0n);
});

test("final deal counts distinguish board completions and labeled opponent seats", () => {
  assert.equal(analytics.dealSpace(5, 1).finalDeals, 990n);
  assert.equal(analytics.dealSpace(5, 2).finalDeals, 893970n);
  assert.equal(analytics.dealSpace(5, 3).finalDeals, 733055400n);
  assert.equal(analytics.dealSpace(4, 1).finalDeals, 45540n);
  assert.equal(analytics.dealSpace(3, 1).finalDeals, 1070190n);
  assert.equal(analytics.dealSpace(0, 1).finalDeals, 2097572400n);
  assert.equal(analytics.dealSpace(0, 8).finalDeals, 111973393664173216721145600000n);
});

test("each street has the right known and unknown cards", () => {
  for (const [board, unseen, missing] of [[0, 50, 5], [3, 47, 2], [4, 46, 1], [5, 45, 0]]) {
    const space = analytics.dealSpace(board, 3);
    assert.equal(space.unseen, unseen);
    assert.equal(space.missingBoard, missing);
    assert.equal(space.opponentCards, 6);
  }
  assert.throws(() => analytics.dealSpace(2, 3));
  assert.throws(() => analytics.dealSpace(5, 9));
});

test("equity weights two-, three-, and four-way ties separately", () => {
  const facts = analytics.facts(result());
  assert.equal(facts.equity, 0.315);
  assert.equal(facts.handsEvaluated, 400);
  assert.equal(facts.cardsDrawn, 800);
  assert.equal(facts.space.finalDeals, 792432887400n);
  assert.equal(facts.terms.length, 4);
});

test("a royal board's three-way split has zero outright wins and one-third equity", () => {
  const value = result({
    scenario: { hero: ["2c", "3d"], board: ["As", "Ks", "Qs", "Js", "Ts"], opponents: 2, seed: "2026" },
    counts: { wins: 0, ties: 100, losses: 0, split_counts: [0, 0, 0, 100, 0, 0, 0, 0, 0, 0] },
    equity: 1 / 3,
  });
  assert(Math.abs(analytics.facts(value).equity - 1 / 3) < 1e-15);
});

test("terminal wins need no simulated work or division by zero", () => {
  const value = result({
    scenario: { hero: ["As", "Qs"], board: [], opponents: 0, seed: "2026" },
    counts: { wins: 0, ties: 0, losses: 0, split_counts: Array(10).fill(0) },
    trials_completed: 0, terminal: true, equity: 1,
  });
  assert.equal(analytics.facts(value).handsEvaluated, 0);
  assert.equal(analytics.facts(value).equity, 1);
});

test("corrupted outcome counts and equity are rejected", () => {
  const value = result();
  value.counts.losses = 49;
  assert.throws(() => analytics.facts(value), /counts/);
  assert.throws(() => analytics.facts(result({ equity: 0.5 })), /equity/);
});

test("exports use only revealed cards and attach only matching comparisons", () => {
  const value = result();
  const record = {
    result: value, recordedAt: "2026-12-01T00:00:00Z",
    snapshot: { workers: 4, chunk: 1024, pot: 80, call: 20, board: ["Js", "7d", "2s", "Ts", "2d"] },
  };
  const comparison = { scenario: value.scenario, trials: 100, workers: 4, chunk: 1024, counts: value.counts };
  const exported = analytics.exportRecord(record, comparison);
  assert.equal(exported.state.board.length, 3);
  assert.equal(exported.derived.possible_final_deals, "792432887400");
  assert.equal(exported.comparison, comparison);
  assert.doesNotThrow(() => JSON.stringify(exported));
  assert.equal(analytics.exportRecord(record, { ...comparison, trials: 200 }).comparison, null);
  assert.equal(analytics.exportRecord(record, { ...comparison, workers: 2 }).comparison, null);
});

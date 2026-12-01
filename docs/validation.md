# Correctness and verification

~~~sh
ctest --test-dir build -C Release --output-on-failure
~~~

## Independent evaluator checks

The production evaluator directly ranks five to seven cards using counts and bit masks. The independent test evaluator sorts five cards and groups equal ranks.

Every one of the **2,598,960 five-card hands** is checked for its complete rank and category. Expected category totals are:

| Category | Hands |
| --- | ---: |
| High card | 1,302,540 |
| One pair | 1,098,240 |
| Two pair | 123,552 |
| Three of a kind | 54,912 |
| Straight | 10,200 |
| Flush | 5,108 |
| Full house | 3,744 |
| Four of a kind | 624 |
| Straight flush, including royal | 40 |

For **10,000 deterministic seven-card hands**, the optimized result must equal the strongest of all **21 five-card subsets**. Explicit cases cover ace-low straights, two trips, three pairs, the last kicker, board-only hands, and full houses beating flushes.

## Parallel equivalence

For every street and **1, 3, and 8 opponents**, the tests compare **1,003 trials** in serial, static, and dynamic execution using **1, 2, 3, 4, and 8 workers**.

Integer losses and split counts must match exactly. Completed trials, sum/XOR of trial indices, and the sum of worker trial totals are checked. Another case uses **3 trials with 8 requested workers**.

Equity is derived after integer aggregation and must match exactly within one compiled program. Probability sums and cross-format floating-point calculations use **1e-12** tolerance.

## Boundary cases

- A royal flush on the board with two opponents: tie probability **1**, equity **1/3**.
- All opponents folded: terminal equity **1**, no simulated trials or workers.
- Duplicate cards, incomplete flops, invalid counts, unsupported modes, and invalid seeds: structured errors.

## Integration and browser verification

The Python suite starts a real HTTP server on an available loopback port and invokes the compiled engine. It verifies static/serial count agreement, actual comparison runs, split-pot equity, invalid input, CLI errors, and the **80-chip pot / 20-chip call** threshold of **0.2**.

Browser QA checks the example streets, folds/restoration, custom card entry, duplicate prevention, bet/raise/call recording, history restoration, execution controls, and real comparisons. Desktop and phone layouts are checked for overflow, clipped controls, JavaScript errors, and stale results.

## Calculation and analytics checks

With optional Node.js 18 or newer:

~~~sh
node --test tests/analytics.test.cjs
~~~

These tests use known combination counts, including an eight-opponent case beyond the safe floating-point integer range. They check deck sizes at each street, mixed two-/three-/four-way split weights, terminal zero-work states, inconsistent counters, revealed-only exports, and rejection of unrelated comparison data.

The HTTP comparison checks also verify median arithmetic, speedup, actual worker counts, and all three repetitions per mode.

Browser QA covers collapsing history, preserving state across tabs, arrow/Home/End tab navigation, selecting historical records without extra simulations, exported JSON, timeline inspection, serial/dynamic controls, three-way ties, and free calls with a zero pot. Layouts were checked at widths 320, 390, 768, 1024, and 1440 pixels.

# How PokerDaddy works

The C++ engine is the computational project. Python serves the interface, validates requests, and launches the compiled executable. The browser owns replay state and presentation.

## One estimate

1. Validate private cards, board length, unique known cards, opponents, and simulation settings.
2. Build an immutable list of unseen cards.
3. Derive each trial’s random stream from the user seed and its trial index.
4. Partially shuffle the unseen deck. Draw the missing board first, then opponents’ private cards.
5. Evaluate hero and every opponent using the best five of seven cards.
6. Count a loss, outright win, or split involving a specific number of winners.
7. Merge integer counters before deriving probabilities and equity.

The evaluator uses rank counts and suit bit masks. It handles ace-low straights, multiple trips, three pairs, all kickers, and board-only hands.

## Reproducibility and ownership

Each trial has a stack-local deck, random generator, and temporary hands. The prepared scenario is shared read-only. Each worker has a local tally and writes one partial result after finishing. No shared counters are updated inside the loop.

The seed depends on the trial index rather than thread ID, so worker counts and scheduling never change the deals. Unsigned 64-bit generator arithmetic has defined wrapping behavior. Bounded draws use rejection to remove modulo bias.

Tallies include the count, sum, and XOR of processed trial indices. These diagnostic checks, alongside exact outcome comparisons, help detect omitted or repeated work; the fingerprints are not a mathematical uniqueness proof.

**shares[k]** counts trials where hero is among **k** tied winners. **shares[1]** counts outright wins. Equity is **sum(shares[k] / k) / trials**. Integer aggregation happens before a single floating-point derivation.

## Serial reference

**src/serial.cpp** uses a plain loop over trial indices **0 through N−1**. It shares the workload and evaluator with the parallel implementations. Independent evaluator tests check poker correctness separately.

## Static distribution

OpenMP divides the loop into approximately equal contiguous portions using static scheduling. Each worker owns its portion. A nondivisible count gives slightly different portion sizes while still processing every index.

Trials in a fixed scenario evaluate the same number of players, so useful imbalance may be small. The measurements determine whether finer distribution is worth extra coordination.

## Dynamic distribution

Workers request another chunk after finishing their current one. The default chunk is 1,024 trials. Smaller chunks increase scheduling requests; larger chunks can leave a larger final imbalance.

The generator, evaluator, counters, trial count, seed, and opponent count stay identical to the static workload.

## OpenMP operations and timing

The implementation uses **omp_set_schedule**, **parallel num_threads(...)**, and **for schedule(runtime) nowait**, followed by an explicit barrier. It records the actual team size and each worker’s loop and barrier intervals using **omp_get_wtime**. Differences use readings from the same thread.

After the parallel region, the caller merges partial tallies. Result records are aligned to cache-line boundaries; active counters live on worker stacks. Dynamic team resizing is disabled for each run and previous runtime settings are restored.

The outer **steady_clock** interval in **analyze()** includes unseen-deck preparation, worker setup, random deals, evaluation, coordination, merging, and probability derivation. It excludes CLI parsing, JSON output, process startup, Python, HTTP, and rendering. The benchmark also records whole-subprocess wall time separately.

Barrier wait measures the explicit final barrier and can include runtime/OS effects. It does not capture every cause of idle time. Per-worker loop intervals include scheduling and must not be added together as elapsed wall time.

## Local HTTP adapter

| Endpoint | Purpose |
| --- | --- |
| **GET /api/info** | Version and allowed worker/trial limits |
| **POST /api/analyze** | One real engine estimate |
| **POST /api/compare** | Three measurements per design and exact count checks |

The server binds to loopback, serves **web/**, and passes validated arguments to the engine without a shell. It admits one compute job at a time. The browser queues changed inputs and ignores stale responses.

History snapshots restore cards, active seats, chip amounts, and simulation settings. The history section is collapsible. Action entry records contributions and the resulting amount to call; it does not validate a complete betting-round state machine.

The app-bar **Parallel computing** tab shares this state with Hand review. Its calculation inspector retains the actual engine output for each completed estimate. Inspecting an older result does not restore the hand or launch another simulation. The inspector uses the result’s revealed board rather than future replay cards.

**web/analytics.js** contains independently tested exact combination counts and checked equity arithmetic. **web/computation.js** renders those facts, worker measurements, comparison repetitions, and the recorded-state timeline. Benchmark comparisons report actual team sizes per repetition. Exports attach comparisons only when the workload and counters match.

See **docs/analytics.md** for the formulas, interpretation limits, and priorities for future measurements.

## Sampling range

Each trial’s pot share **X** lies in **[0,1]**. Hoeffding’s two-sided bound is:

**P(|mean(X) − E[X]| ≥ ε) ≤ 2 exp(−2Nε²)**.

The 95% range uses **ε = sqrt(log(40) / (2N))**, clipped to **[0,1]**. It is conservative and does not cover opponent-model error. The pseudorandom stream approximates independent sampling; the engine does not enumerate every possible deal.

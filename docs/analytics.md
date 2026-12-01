# Explaining the computation

The project’s main lesson is how independent simulation trials are distributed, evaluated, and assembled into one result. The interface should let someone follow that process and verify its numbers. These additions put the parallel computation in a dedicated app-bar tab and keep replay history collapsible.

## What the views do

**Hand review** owns input and replay. **Parallel computing** explains the current simulation and its measurements. Switching tabs preserves the hand and does not run another estimate.

The current-work summary and worker charts describe the latest completed estimate. A busy state marks those values while new inputs are being evaluated.

The calculation inspector is separate: it can show an older recorded estimate while the current hand stays unchanged. Its heading identifies the run, street, mode, actual workers, and seed. Returning to **Latest estimate** follows new results.

## Why these analytics were added

### Exact outcome arithmetic

A percentage alone hides how the result was produced. The inspector displays the actual integer counts for outright wins, ties, and losses, followed by their denominators.

Equity uses the split-size histogram:

**equity = (W + S₂/2 + S₃/3 + …) / N**.

Here **Sₖ** counts trials where hero is among **k** tied winners. A tie cannot always be treated as half a win. The calculation helpers check that the outcome counts sum to N, agree with the split histogram, and reproduce the engine’s equity within tolerance.

### Known information and simulated workload

The inspector reads only the board stored in the engine result. It does not use future cards held in the replay UI.

For board length **b** and **m** active opponents:

- Known cards: **2 + b**.
- Unseen cards: **50 − b**.
- Missing board cards sampled per trial: **5 − b**.
- Opponent cards sampled per trial: **2m**.
- Hands ranked per trial: **m + 1**.
- Simulated hands ranked: **N(m + 1)**.

The current evaluator always ranks hero and every active opponent in each trial. These derived work counts therefore describe the actual implementation. They do not claim to measure CPU instructions or generator rejection attempts.

For example, at the turn with two active opponents and 200,000 trials, six cards are known and 46 are unseen. Each trial samples one river card and four opponent cards, then ranks three hands. That is 600,000 simulated hand evaluations.

### The size of the possible-deal space

Under the uniform model, the number of distinct final card assignments is:

**C(50 − b, 5 − b) × C(45, 2) × C(43, 2) × …**,

with one private-pair factor for each active opponent. Missing board cards and cards within a private pair are unordered. Opponent seats remain distinct.

This count is calculated with JavaScript BigInt rather than floating-point arithmetic. With eight opponents it can exceed the safe range of ordinary JavaScript integers.

For a complete board and two opponents there are **990 × 903 = 893,970** private-card assignments. On the turn, the same two-opponent workload has **46 × 893,970 = 41,122,620** final assignments.

Sampling does not enumerate that space. Trials can repeat an assignment, so **N / possible deals** is not a measured coverage percentage. The UI deliberately avoids reporting it as one. Unknown folded cards are marginalized under the uniform model.

### Measured worker charts

Trial-total bars answer whether work was divided evenly. The separate stacked timing bars show each worker’s measured loop interval and final barrier wait.

Those are different questions. Equal trial counts do not guarantee identical worker times, and low final-barrier wait does not prove high CPU utilization. The UI labels the measurements by what they actually measure.

### Repeat-aware execution comparison

The comparison chart shows median engine time and a dot for each of the three actual runs. It exposes variation instead of hiding it behind one selected result.

The table calculates:

**speedup = median serial time / median design time**

**efficiency = speedup / actual worker count**.

Actual team sizes are returned by the engine for every repetition. If they vary, the UI does not invent a single-worker-count efficiency. Efficiency is a parallel-performance ratio, not a measurement of hardware utilization.

The timer scope stays unchanged: C++ setup, random deals, evaluation, coordination, merging, and probability derivation are included; process startup and HTTP/browser work are excluded. The C++ simulation and initial benchmark files were not changed by this UI work.

### Recorded equity timeline

The timeline places actual hand states in chronological order. Its vertical axis stays at 0–100%, and whiskers show the conservative 95% sampling interval.

Both cards and opponent count may change between points. The graph does not attribute every movement to the newly revealed board card. Selecting a point inspects its recorded calculation and does not modify the current hand.

### Exportable evidence

JSON exports contain revealed inputs, the original engine result, exact counters, worker measurements, and derived workload facts. The possible-deal count is exported as a decimal string to preserve exactness.

A comparison is attached only if its scenario, seed, trial count, worker setting, chunk size, and integer outcomes match that record. Historical exports cannot silently inherit an unrelated current benchmark.

## Edge cases

- **Everyone else folded:** equity is one by the terminal poker rule. No simulations, worker team, sampling interval, or division by a zero trial count is used.
- **Royal flush on the board:** with two opponents, tie probability is one and equity is one-third. The displayed formula shows the three-way split.
- **Free continuation:** a zero call amount is explained directly; a zero pot does not produce a displayed 0/0 threshold.
- **Older street inspection:** future community cards remain absent from the explanation, CLI command, and exported state.
- **Incomplete new hand:** current workload values clear; previous completed records remain explicitly recorded estimates until the hand/session is reset.

## What would be worth adding next

### Worker scaling experiments

The current interactive comparison varies design at one worker setting. A useful next experiment would run 1, 2, 4, and 8 workers at both input sizes, then plot measured median time, speedup, and efficiency against workers.

This directly strengthens the course discussion about scaling limits and coordination costs. The existing benchmark script already produces much of the required data. An in-app sweep should show progress, preserve raw repetitions, and distinguish recorded datasets from fresh measurements.

### Real convergence measurements

A convergence curve would explain the tradeoff between precision and computation. It needs actual intermediate estimates, such as 1,000, 5,000, 10,000, 50,000, 100,000, and 200,000 trials with the same seed.

The engine’s index-based generator supports nested prefixes. Explicitly rerunning those prefixes can supply real points without changing its simulation algorithm, but it repeats work and must be labelled as separate runs. Alternatively, optional checkpoint instrumentation could expose a single run’s progression. Its overhead should be measured separately from baseline benchmarks.

No convergence points or progress percentages are fabricated from a final estimate.

### Conditional next-card analysis

For poker exploration, a table or heatmap could show estimated equity conditional on each legal next community card. It could explain why some cards help or hurt while keeping the opponent model explicit.

This requires additional real simulations and sampling ranges. It is less central to the parallel-computing brief than the first two additions, so it is a later feature.

### Save and resume

Saving the full hand and its records would help demo preparation and teammate exchange. JSON import would need validation and clear provenance for imported timings. Current exports provide evidence for one estimate; they do not yet restore a full session.

Strategy recommendations, opponent-range inference, and side-pot handling would require new modeling assumptions. They should be deliberate scope changes rather than implied by the existing equity display.

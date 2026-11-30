# Benchmark reproduction

Use a Release build. The default experiment keeps one flop scenario fixed and changes the trial count.

| Execution | Workers | Input sizes | Repeats |
| --- | --- | --- | --- |
| Serial | 1 | 100,000 and 1,000,000 | 3 each |
| Static OpenMP | 1, 2, 4 | 100,000 and 1,000,000 | 3 each |
| Dynamic OpenMP | 1, 2, 4 | 100,000 and 1,000,000 | 3 each |

This gives **42 measured runs**. Each design/configuration gets an unmeasured warm-up. Configuration order is deterministically shuffled per repetition to reduce consistent ordering effects.

~~~sh
python scripts/benchmark.py --sizes 100000 1000000 --workers 1 2 4 --repeats 3 --output benchmark-results/run-1
~~~

Use **py -3** on Windows or **python3** on Linux if appropriate. Choose three distinct feasible worker configurations for the course submission.

## Workload

Hero holds **As Qs**, flop **Js 7d 2s**, with three opponents. Seed **2026** and dynamic chunk **1024** stay fixed across implementations. The trial count is the input size.

For additional experiments, use **--street preflop|flop|turn|river**, **--opponents N**, or **--chunk N**. Save each experiment in a separate output folder.

## Output

- **raw.csv:** every engine and subprocess wall-time measurement, outcome counts, equity, worker totals, loop times, and barrier waits.
- **summary.csv:** minimum, median, maximum, and speedup for every configuration.
- **metadata.json:** CPU/OS information, compiler/OpenMP metadata, scenario, command, timing definition, seed, and Git state.

Exact integer outcomes must match before summaries are written. Prior output is never overwritten. Cross-format floating-point comparisons should use a **1e-12** tolerance.

## Interpretation

Speedup is **median serial time / median parallel time** for the same input size. Values below one mean the parallel configuration took longer in those measurements.

Engine timings include thread coordination and result assembly. There is no GPU transfer or MPI communication. Process startup is recorded separately and must not be silently added to only one side.

Record power mode, whether the laptop was plugged in, and competing activity. Keep unusual samples in the raw data. Inspect actual worker counts before reporting requested configurations.

Initial measurements are in **docs/measurements/initial/**. They describe one machine, not guaranteed performance elsewhere. The team should write its own interpretation of trends, outliers, bottlenecks, and the scheduling tradeoff.

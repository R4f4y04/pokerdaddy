# Course requirements and implementation

This map summarizes the visible user-supplied Parallel Processing Programming Project brief. It is a project checklist rather than a replacement for the original.

| Brief requirement | Project evidence |
| --- | --- |
| Meaningful C/C++ parallel computation | C++ Monte Carlo deal evaluation and OpenMP trial loops |
| Serial reference and parallel version | **src/serial.cpp** and **src/parallel.cpp** |
| Compare two distribution/coordination choices | Static contiguous partitioning and dynamic chunk allocation |
| Explain data ownership and dependencies | **docs/architecture.md**, local decks/tallies, shared read-only scenario |
| Exact integer verification / stated float tolerance | Count equality checks; explicit **1e-12** tolerance where appropriate |
| Normal, uneven, and boundary tests | **tests/engine_tests.cpp**, 1,003 trials, royal board, zero opponents |
| Two input sizes, three feasible configurations | Default benchmark uses 100,000 / 1,000,000 trials and 1 / 2 / 4 workers |
| Three repeats and median-based speedup | **scripts/benchmark.py**, raw and summary CSV files |
| Include communication/transfer costs | CPU setup, OpenMP coordination, and merging are inside the engine timer |
| Explain a bottleneck and measured tradeoff | Worker diagnostics and raw measurements support the team’s own analysis |
| Resolve an uncertain design choice with evidence | Compare static/dynamic schedules and chunk sizes using the same deals |
| Source, commands, tests, timings, hardware in ZIP | Repository structure and README; **docs/measurements/initial/** |
| Contributions and credits | Credit notice provided; team must record actual member contributions |
| Team-written comparison and report | **docs/report-outline.md** provides structure for the team to complete |

The benchmark scenario is fixed within a comparison. Input size means the number of trials. The two OpenMP choices share the evaluator and trial stream, so changing unrelated implementation details does not confound their comparison.

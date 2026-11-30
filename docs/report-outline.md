# Team report outline

Use this structure with actual results and your own interpretation. The brief asks the team to write its comparison of serial and parallel execution.

## Problem and scope

Explain the hand-analysis workload and why evaluating many possible completions is useful. State the uniform-opponent, single-pot, and no-further-betting assumptions.

## Design

Describe the serial reference and both parallel distributions. Explain ownership, independent trials, thread-local state, integer assembly, and OpenMP API operations. Use **docs/architecture.md** and the actual source.

## Correctness

Include test commands/output, a normal input, a nondivisible partition, and a boundary case. State the floating-point tolerance and why exact integer comparisons are possible.

## Experimental setup

Record hardware, compiler/flags, build type, OS, input sizes, workers, chunk size, repeats, and power/activity conditions.

## Measured results

Insert actual timings from **raw.csv** and medians/speedups from **summary.csv**. Explain the timing scope. Preserve and identify unusual samples.

## Team analysis

Write your explanation of changes with input size and workers. Compare static and dynamic designs on the same workload. Use worker trial counts, loop times, and barrier waits to explain an observed bottleneck and the runtime/memory/coordination tradeoff.

Explain which uncertain choice the measurements helped resolve and the limits of that evidence.

## Contributions and credits

Record each member’s actual contributions. Credit reused material using **docs/credits.md** and any additions. Describe assistance according to course expectations.

## Submission

Include serial and parallel source, build/run commands, tests, timings, hardware details, contributions, and the short report in one ZIP. Local build caches and generated binaries are not required for a source submission.

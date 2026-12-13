# PokerDaddy

A Texas Hold’em hand analyzer for our parallel processing project. Replay a hand from your seat, estimate showdown outcomes against up to eight opponents, and measure the C++ computation behind the estimate.

The engine has a serial reference and two OpenMP work-distribution choices. The browser calls the engine through a local Python server. No JavaScript packages, database, API key, or Python packages are needed.

The course submission is described in [START_HERE.md](START_HERE.md). The [report PDF](docs/report/PokerDaddy_Project_Report.pdf), [editable HTML](docs/report/PokerDaddy_Project_Report.html), team contributions and fresh 13 December measurements are included. The generated source/report ZIP is under **submission/**.

![PokerDaddy showing the example flop and a measured equity estimate](docs/images/hand-review.png)

## Quick start

Clone the repository, install the prerequisites below, and open a terminal in its root:

~~~powershell
git clone https://github.com/R4f4y04/pokerdaddy.git
cd pokerdaddy
powershell -ExecutionPolicy Bypass -File .\scripts\run.ps1
~~~

The Windows helper locates a standard MSYS2 installation, builds the engine, and starts the app. Its execution policy applies only to that process. Open **http://127.0.0.1:8000** and leave the terminal running. Press **Ctrl+C** to stop.

On Linux, after installing prerequisites:

~~~sh
sh scripts/run.sh
~~~

For another port:

~~~powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run.ps1 -Port 8080
~~~

~~~sh
sh scripts/run.sh --port 8080
~~~

## Prerequisites

Use a C++17 compiler with OpenMP, CMake 3.20 or newer, Ninja, Python 3.9 or newer, and a current browser.

### Windows

1. Install [Python](https://www.python.org/downloads/) with its launcher, and [MSYS2](https://www.msys2.org/).
2. Open **MSYS2 UCRT64** and install the compiler and build tools:

   ~~~sh
   pacman -S --needed mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-cmake mingw-w64-ucrt-x86_64-ninja
   ~~~

3. Return to PowerShell in the repository and use the quick-start command. The helper looks in both standard UCRT64 and MINGW64 locations. New installations should use UCRT64, as recommended by [MSYS2](https://www.msys2.org/docs/environments/).

For manual commands, put the matching toolchain on this terminal’s PATH first:

~~~powershell
$env:Path = "C:\msys64\ucrt64\bin;$env:Path"
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --parallel
py -3 server.py
~~~

If your compiler is under MINGW64, use **C:\msys64\mingw64\bin** instead. Keep compiler, build tools, and runtime DLLs from the same environment. Initial validation used Windows, GCC 15.2.0, OpenMP 4.5, CMake 4.2.0, and Python 3.13.7.

### Ubuntu or Debian

~~~sh
sudo apt update
sudo apt install build-essential cmake ninja-build python3
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
python3 server.py
~~~

The Linux commands are provided for portability; recorded validation was performed on Windows. Other platforms need a working OpenMP C++ toolchain.

## Try the example

The app starts with **A♠ Q♠ against three opponents**.

1. Select **Reveal flop**: J♠ 7♦ 2♠.
2. Select an opponent to fold them. Their contributed chips stay in the pot.
3. Reveal **10♠** on the turn, then **2♦** on the river.
4. Change the pot or call amount to compare the price against your equity.
5. Select the **Parallel computing** tab in the app bar. **Run comparison** runs serial, static, and dynamic execution three times each and verifies exact count agreement.

Select a card to edit it. The card picker prevents duplicate known cards. **New hand** clears the cards and keeps simulation settings. Hand history starts collapsed; select its heading to expand it. It stores twelve hand states in the current browser session. Select a moment to restore its cards, opponents, and chip amounts. Reloading the page resets the session.

**Record action** records a bet, raise, or call. Enter the new chips contributed now and your resulting amount to call. For a raise, enter the extra contribution, not a raise-to total. The app records these snapshots without enforcing a full betting-round state machine.

## Parallel computing and calculation records

The two app-bar tabs share the current hand. **Hand review** edits cards and actions. **Parallel computing** makes the course workload visible:

- Current trial count, engine time, trial throughput, and actual worker count.
- Per-worker trial totals and measured loop/barrier-wait bars.
- Serial/static/dynamic median-time bars, the three individual measurements, speedup, and efficiency based on actual worker counts.
- An explanation of the known cards, unseen deck, cards sampled per trial, and simulated hands ranked.
- Actual win/tie/loss counts and the equity formula with separate weights for different split sizes.
- The theoretical number of final deals, computed with exact integers, and a clear distinction between that count and sampled trials.
- An equity timeline of recorded hand states, with sampling ranges.

Under **The actual calculation**, **Inspect estimate** selects a previous run without changing the current hand or launching another simulation. **Latest estimate** follows new runs automatically. You can also select a timeline entry to inspect its calculation.

**Export JSON** downloads that record’s inputs, actual engine output, worker measurements, and derived workload information. A benchmark comparison is included only when its scenario, seed, trial count, worker setting, chunk size, and integer counts match the exported record.

The session retains 32 recent calculation runs, plus any older records attached to the twelve hand-history states. **New hand**, **Load example**, and page reload clear the records. They are not saved automatically.

See the [parallel-computing screenshot](docs/images/parallel-computing.png) and [analytics design notes](docs/analytics.md) for the rationale, formulas, and suggested next additions.

## Use the CLI

PowerShell:

~~~powershell
.\build\pokerdaddy.exe --hero "As Qs" --board "Js 7d 2s" --opponents 3 --trials 200000 --mode static --threads 4 --seed 2026 --pot 80 --call 20
~~~

Linux:

~~~sh
./build/pokerdaddy --hero "As Qs" --board "Js 7d 2s" --opponents 3 --trials 200000 --mode static --threads 4 --seed 2026 --pot 80 --call 20
~~~

Output is JSON. Use **--mode serial**, **--mode static**, or **--mode dynamic --chunk 1024**. Omit **--board** for preflop. Cards use ranks **2–9, T, J, Q, K, A** and suits **c, d, h, s**; **10s** also works. Run **--help** for every option.

A multi-configuration generator may put the executable under **build/Release/**. Pass a nonstandard location to **server.py --engine PATH** or **scripts/benchmark.py --engine PATH**.

## Correctness tests

After building:

~~~sh
ctest --test-dir build -C Release --output-on-failure
~~~

Tests cover:

- All **2,598,960 five-card hands**, compared with an independent evaluator and known category totals.
- **10,000 seven-card hands**, compared with all 21 five-card subsets.
- Exact serial/static/dynamic integer counts across all streets, multiple opponent counts, and 1/2/3/4/8 workers.
- An uneven **1,003-trial** workload, more workers than trials, a royal-flush board, no opponents, and invalid inputs.
- Real HTTP/CLI requests, split-pot equity, call-price arithmetic, and the three-design timing comparison.

See [validation details](docs/validation.md).

The frontend calculation helpers also have independent tests. If Node.js 18 or newer is installed, run:

~~~sh
node --test tests/analytics.test.cjs
~~~

Node is optional for these development tests; it is not needed to launch or use the app.

## Reproduce benchmarks

PowerShell:

~~~powershell
py -3 scripts/benchmark.py --sizes 100000 1000000 --workers 1 2 4 --repeats 3 --output benchmark-results/run-1
~~~

Linux:

~~~sh
python3 scripts/benchmark.py --sizes 100000 1000000 --workers 1 2 4 --repeats 3 --output benchmark-results/run-1
~~~

This produces **42 measured runs**: the serial reference and both parallel designs at two input sizes, three worker configurations, and three repeats. It saves **raw.csv**, **summary.csv**, and **metadata.json**. It preserves prior output and verifies matching integer results before writing summaries.

Speedup is **median serial time / median parallel time**. Raw samples retain outliers. Engine timing includes deal generation, evaluation, OpenMP coordination, and merging. A separate wall-time column includes subprocess startup.

See [methodology](docs/benchmarks.md), [initial measurements](docs/measurements/initial/summary.csv), and the [report outline](docs/report-outline.md). The team should write its own interpretation of the measured comparisons, as requested in the brief.

The completed report uses [the submission measurement set](docs/measurements/submission-2026-12-13/summary.csv). It preserves all 42 samples and discusses the observed variation; the earlier initial measurements are kept separately.

## Rebuild the report and submission archive

These authoring tools are optional and are not needed to run the app. Install **requirements-report.txt** to regenerate the PDF using **python scripts/build_report.py**. The script also writes editable HTML, structured content and the vector speedup chart. Editing generated HTML directly is possible; rerunning the builder replaces it.

Create the clean ZIP with:

~~~sh
python scripts/package_submission.py --output submission/PokerDaddy_Submission_2026-12-13.zip
~~~

Use **--replace** only to rebuild that named archive. The packager verifies file hashes and writes a SHA-256 file and contents manifest beside the ZIP.

## Poker model and limits

- Opponents have uniformly random legal hands. A raise does not imply a stronger hand without an explicit strategy model.
- Each trial draws missing board cards and active opponents’ cards without replacement.
- **Win** means hero is the sole best hand. **Tie** means hero shares the best hand. **Equity** is average pot share; a three-way split contributes one-third.
- A completed river still has uncertainty when opponents’ cards are unknown.
- Unknown folded cards are marginalized under the uniform model. Folded players cannot win; their chips stay in the pot.
- Call EV is **equity × (pot + call) − call**; break-even equity is **call / (pot + call)**. Previously contributed chips are already in the pot.
- The call model assumes one common pot, no fees, and no further betting. Side pots, unequal all-in eligibility, stack limits, betting order, and minimum raises are outside this version.
- The conservative **95% sampling range** uses Hoeffding’s inequality. It measures sampling uncertainty under the model, not how well random opponents describe a real table.
- Zero opponents ends the hand immediately, without simulation.
- The UI allows 2,000,000 trials; interactive comparisons allow 500,000. The CLI allows 100,000,000.

## Project structure

~~~text
include/poker.hpp         Shared types and engine API
src/cards.cpp            Card notation and parsing
src/evaluator.cpp        Five-to-seven-card evaluation
src/simulation.cpp       Validation, deterministic deals, equity aggregation
src/serial.cpp           Serial reference loop
src/parallel.cpp         OpenMP distribution and worker measurements
src/main.cpp             CLI and JSON output
server.py                Local HTTP adapter, Python standard library
web/                     Buildless HTML, CSS, and JavaScript
web/analytics.js          Exact combination counts and checked calculation helpers
web/computation.js        Recorded calculations and measured charts
tests/                   Engine and HTTP/CLI correctness checks
scripts/                 Launch helpers and benchmark runner
docs/                    Architecture, validation, timings, report outline
~~~

Read [the architecture](docs/architecture.md) before changing the simulation. The original [vision document](Texas_Holdem_Hand_Analyzer_Project_Vision.docx) remains in the repository root.

The [course requirement map](docs/course-requirements.md) connects the brief to source, tests, and documentation.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| CMake cannot find OpenMP | Use MSYS2 GCC on Windows or GCC on Linux. Put the matching compiler on PATH before configuring. |
| Compiler or generator changed | Configure a fresh build directory, then pass its executable with **--engine**. Do not mix cached toolchains. |
| Missing runtime DLL | Keep the compiler’s **bin** directory on PATH in the terminal running Python. The Windows helper does this for standard installations. |
| Engine not found | Build first, or supply **--engine** for a nonstandard location. |
| Port occupied | Start with **python server.py --port 8080**. |
| No estimates | Use the local address printed by the server; do not open **index.html** directly. Read the app’s error message. |
| Another calculation is running | Wait for the current job. One engine job runs at a time to avoid competing measurements. |
| Serial faster on a small input | Preserve the measurement and compare larger inputs. Parallel startup and coordination are included. |
| Different seeds look identical | The interface rounds percentages. Inspect CLI JSON for exact counts and more precision. |

## Credits

The evaluator, simulation integration, interface, and tests are implemented here. The random generator uses the SplitMix64 transition and constants from [Sebastiano Vigna’s public-domain implementation](https://prng.di.unimi.it/splitmix64.c). See [credits](docs/credits.md) for its notice and references.

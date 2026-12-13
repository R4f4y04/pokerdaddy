# PokerDaddy submission

Muhammad Rafay Akram **2023491**, Mohammad Musa Ali **2023330**, and Ahmad Talal **2023668**

Open [the report PDF](docs/report/PokerDaddy_Project_Report.pdf) first. An [editable HTML version](docs/report/PokerDaddy_Project_Report.html) is included with the same report content. System screenshots and the chart source are in **docs/report/assets/**.

## Run

From PowerShell in this folder:

~~~powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run.ps1
~~~

Open **http://127.0.0.1:8000**. Use **Load example**, reveal the board, then open **Parallel computing** and select **Run comparison**. Keep the terminal running; Ctrl+C stops the server.

The [README](README.md) lists compiler, CMake, Ninja and Python prerequisites, manual build commands, Linux instructions, CLI usage and troubleshooting. The app needs no Python packages, Node.js packages, API keys or database.

## Verify correctness

~~~sh
ctest --test-dir build -C Release --output-on-failure
~~~

Optional frontend arithmetic tests, with Node.js 18 or newer:

~~~sh
node --test tests/analytics.test.cjs
~~~

Captured test output and exact scenario results are in [docs/report/evidence](docs/report/evidence/).

## Reproduce the report measurements

~~~powershell
py -3 scripts/benchmark.py --sizes 100000 1000000 --workers 1 2 4 --repeats 3 --output benchmark-results/new-run
~~~

Use a new output directory so the submitted measurements are preserved. The report uses **docs/measurements/submission-2026-12-13/**. Earlier development measurements remain under **docs/measurements/initial/** and are not pooled into the report’s tables.

The report discusses actual timing variation, including the slower serial sample. Screenshots use a separate interactive 200,000-trial example, as stated in their captions.

## Source locations

- **src/serial.cpp**: serial reference.
- **src/parallel.cpp**: static and dynamic OpenMP runners.
- **src/simulation.cpp**, **src/evaluator.cpp**, **include/poker.hpp**: shared workload, evaluation and types.
- **server.py** and **web/**: local HTTP adapter and interface.
- **tests/**: correctness and integration tests.
- **TEAM.md** and **docs/credits.md**: contributions and reused-material credits.

The ZIP excludes build caches, executables, Git internals and temporary render images. **SHA256SUMS.txt** lists the packaged file hashes.

The findings section is drafted for the team to review and revise before submission. The course brief specifically asks for the team’s own interpretation of the comparisons.

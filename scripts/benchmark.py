#!/usr/bin/env python3
"""Reproduce the course benchmark matrix and save raw measurements, summaries, and hardware details."""
import argparse
import csv
import hashlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from server import find_engine

BOARDS = {
    "preflop": [], "flop": ["Js", "7d", "2s"],
    "turn": ["Js", "7d", "2s", "Ts"], "river": ["Js", "7d", "2s", "Ts", "2d"],
}


def hardware():
    info = {
        "system": platform.system(), "release": platform.release(),
        "machine": platform.machine(), "processor": platform.processor(),
        "logical_cpus": os.cpu_count(), "python": platform.python_version(),
    }
    if os.name == "nt":
        try:
            command = ["powershell", "-NoProfile", "-Command",
                       "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json -Compress"]
            value = subprocess.run(command, capture_output=True, text=True, timeout=15,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if value.returncode == 0:
                info["cpu"] = json.loads(value.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    elif Path("/proc/cpuinfo").exists():
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                info["cpu_model"] = line.split(":", 1)[1].strip()
                break
    return info


def run(engine, args, trials, mode, workers):
    command = [
        str(engine), "--hero", "As Qs", "--board", " ".join(BOARDS[args.street]),
        "--opponents", str(args.opponents), "--trials", str(trials),
        "--seed", str(args.seed), "--mode", mode, "--threads", str(workers), "--chunk", str(args.chunk),
    ]
    start = time.perf_counter()
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                               timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    wall_ms = (time.perf_counter() - start) * 1000
    if completed.returncode:
        raise RuntimeError(completed.stderr.strip() or "Engine failed.")
    result = json.loads(completed.stdout)
    if result["trials_completed"] != trials or sum(w["trials"] for w in result["workers"]) != trials:
        raise RuntimeError("A trial was omitted from the benchmark.")
    return result, wall_ms


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine")
    parser.add_argument("--sizes", type=int, nargs="+", default=[100000, 1000000])
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--street", choices=BOARDS, default="flop")
    parser.add_argument("--opponents", type=int, default=3)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--chunk", type=int, default=1024)
    parser.add_argument("--output", type=Path, default=ROOT / "benchmark-results")
    args = parser.parse_args()
    if args.repeats < 3:
        parser.error("Use at least three repeats for the course measurements.")
    if any(not 1 <= size <= 100000000 for size in args.sizes):
        parser.error("Sizes must be between 1 and 100000000 trials.")
    if any(not 1 <= worker <= 128 for worker in args.workers) or len(set(args.workers)) != len(args.workers):
        parser.error("Choose distinct worker counts between 1 and 128.")
    if not 1 <= args.opponents <= 8 or not 0 <= args.seed < 2**64 or not 1 <= args.chunk <= 1000000:
        parser.error("Invalid opponents, seed, or chunk size.")
    engine = find_engine(args.engine)
    args.output.mkdir(parents=True, exist_ok=True)
    for name in ("raw.csv", "summary.csv", "metadata.json"):
        if (args.output / name).exists():
            parser.error(f"{args.output / name} already exists. Choose another --output folder to preserve prior measurements.")
    cases = [("serial", 1)] + [(mode, worker) for mode in ("static", "dynamic") for worker in args.workers]
    order_rng = random.Random(2026)
    metadata = {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "hardware": hardware(),
        "scenario": {"hero": ["As", "Qs"], "board": BOARDS[args.street], "opponents": args.opponents, "seed": str(args.seed)},
        "sizes": args.sizes, "workers": args.workers, "repeats": args.repeats, "dynamic_chunk": args.chunk,
        "timing_scope": "C++ analyze(): unseen-deck setup, random deals, evaluation, OpenMP coordination, and integer result merge; excludes process startup and HTTP.",
        "order": "Deterministic shuffle per repetition, seed 2026. One unmeasured warm-up per design/configuration.",
        "command": ["python", "scripts/benchmark.py", *sys.argv[1:]],
        "command_paths_normalized": True,
        "source_sha256": {
            str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted([ROOT / "CMakeLists.txt", *ROOT.glob("src/*.cpp"), *ROOT.glob("include/*.hpp")])
        },
    }
    try:
        revision = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        metadata["git_head_before_run"] = revision.stdout.strip()
        status = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True, timeout=10)
        metadata["working_tree_dirty"] = bool(status.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        metadata["git_head_before_run"] = None
    raw = []
    for trials in args.sizes:
        print(f"\n{trials:,} trials, {args.opponents} opponents on the {args.street}", flush=True)
        for mode, workers in cases:
            run(engine, args, min(trials, 2000), mode, workers)
        expected_counts = None
        for repeat in range(1, args.repeats + 1):
            order = list(cases)
            order_rng.shuffle(order)
            for mode, workers in order:
                result, wall_ms = run(engine, args, trials, mode, workers)
                if expected_counts is None:
                    expected_counts = result["counts"]
                if result["counts"] != expected_counts:
                    raise RuntimeError("Serial and parallel counts differ; refusing to publish timing summaries.")
                metadata["engine_build"] = result.get("build", {})
                raw.append({
                    "trials": trials, "mode": mode, "requested_workers": workers,
                    "actual_workers": result["actual_workers"], "repeat": repeat,
                    "elapsed_ms": result["elapsed_ms"], "process_wall_ms": wall_ms,
                    "wins": result["counts"]["wins"], "ties": result["counts"]["ties"],
                    "losses": result["counts"]["losses"], "equity": result["equity"],
                    "split_counts": json.dumps(result["counts"]["split_counts"]),
                    "worker_trials": json.dumps([w["trials"] for w in result["workers"]]),
                    "worker_loop_ms": json.dumps([w["loop_ms"] for w in result["workers"]]),
                    "worker_barrier_wait_ms": json.dumps([w["barrier_wait_ms"] for w in result["workers"]]),
                })
                print(f"  {mode:7} workers={workers:<2} repeat={repeat}  {result['elapsed_ms']:9.3f} ms", flush=True)
    summary = []
    for trials in args.sizes:
        baseline = statistics.median(row["elapsed_ms"] for row in raw if row["trials"] == trials and row["mode"] == "serial")
        for mode, workers in cases:
            samples = [row["elapsed_ms"] for row in raw if row["trials"] == trials and row["mode"] == mode and row["requested_workers"] == workers]
            median = statistics.median(samples)
            summary.append({
                "trials": trials, "mode": mode, "workers": workers, "repeats": len(samples),
                "median_ms": median, "min_ms": min(samples), "max_ms": max(samples),
                "speedup": baseline / median,
            })
    for filename, rows in (("raw.csv", raw), ("summary.csv", summary)):
        with (args.output / filename).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    metadata["all_integer_counts_match"] = True
    (args.output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"\nVerified matching counts. Saved raw.csv, summary.csv, and metadata.json to {args.output}", flush=True)


if __name__ == "__main__":
    main()

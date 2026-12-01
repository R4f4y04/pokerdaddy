#!/usr/bin/env python3
"""Local browser interface for the real C++ engine. Python standard library only."""

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
MAX_WEB_TRIALS = 2_000_000
MAX_WEB_WORKERS = min(os.cpu_count() or 1, 32)


def find_engine(explicit=None):
    candidates = [Path(explicit)] if explicit else [
        ROOT / "build" / "pokerdaddy.exe",
        ROOT / "build" / "pokerdaddy",
        ROOT / "build" / "Release" / "pokerdaddy.exe",
        ROOT / "build" / "Release" / "pokerdaddy",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "Build the C++ engine first: cmake -S . -B build -DCMAKE_BUILD_TYPE=Release "
        "then cmake --build build --config Release"
    )


def whole(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be a whole number between {low} and {high}.")
    return value


def engine_arguments(data):
    if not isinstance(data, dict):
        raise ValueError("Send a JSON object.")
    hero, board = data.get("hero"), data.get("board", [])
    if not isinstance(hero, list) or len(hero) != 2 or not all(isinstance(c, str) for c in hero):
        raise ValueError("Choose your two private cards.")
    if not isinstance(board, list) or len(board) not in (0, 3, 4, 5) or not all(isinstance(c, str) for c in board):
        raise ValueError("Complete the selected street: zero, three, four, or five board cards.")
    if any(len(card) not in (2, 3) or not card.isascii() or any(c.isspace() for c in card) for card in hero + board):
        raise ValueError("Use single card codes such as As or 10d.")
    mode = data.get("mode", "static")
    if mode not in ("serial", "static", "dynamic"):
        raise ValueError("Choose serial, static, or dynamic execution.")
    trials = whole(data.get("trials", 200000), "Trials", 1, MAX_WEB_TRIALS)
    opponents = whole(data.get("opponents", 3), "Opponents", 0, 8)
    workers = whole(data.get("workers", min(4, MAX_WEB_WORKERS)), "Workers", 1, MAX_WEB_WORKERS)
    chunk = whole(data.get("chunk", 1024), "Chunk size", 1, 1000000)
    seed = data.get("seed", "2026")
    if isinstance(seed, bool) or not isinstance(seed, (str, int)) or not str(seed).isascii() or not str(seed).isdigit():
        raise ValueError("Seed must be an unsigned whole number.")
    if int(seed) > 2**64 - 1:
        raise ValueError("Seed must fit in an unsigned 64-bit integer.")
    args = [
        "--hero", " ".join(hero), "--board", " ".join(board),
        "--opponents", str(opponents), "--trials", str(trials), "--seed", str(seed),
        "--mode", mode, "--threads", str(workers), "--chunk", str(chunk),
    ]
    if "pot" in data or "call" in data:
        import math
        for key in ("pot", "call"):
            value = data.get(key)
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1e12:
                raise ValueError("Pot and call amounts must be finite, nonnegative chip amounts.")
            args.extend([f"--{key}", str(value)])
    return args


def run_engine(engine, data):
    command = [str(engine), *engine_arguments(data)]
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8",
            timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("The estimate took too long. Try fewer trials or opponents.") from error
    if completed.returncode:
        try:
            message = json.loads(completed.stderr)["error"]
        except (ValueError, KeyError):
            message = "The engine could not run. Check the terminal and compiler runtime setup."
        raise ValueError(message)
    return json.loads(completed.stdout)


def comparison(engine, data):
    engine_arguments(data)  # Validate before starting any computation.
    if data.get("opponents", 3) == 0:
        raise ValueError("There is no simulation to benchmark after all opponents fold.")
    if data.get("trials", 200000) > 500000:
        raise ValueError("Use at most 500,000 trials for the interactive comparison. The benchmark script supports larger runs.")
    modes = ("serial", "static", "dynamic")
    for mode in modes:
        run_engine(engine, dict(data, mode=mode, trials=1000))
    samples = {mode: [] for mode in modes}
    teams = {mode: [] for mode in modes}
    reference_counts = None
    start = time.perf_counter()
    for repeat in range(3):
        order = modes[repeat:] + modes[:repeat]
        for mode in order:
            result = run_engine(engine, dict(data, mode=mode))
            if reference_counts is None:
                reference_counts = result["counts"]
            if result["counts"] != reference_counts:
                raise RuntimeError("Correctness check failed: the comparison produced different integer counts.")
            samples[mode].append(result["elapsed_ms"])
            teams[mode].append(result["actual_workers"])
    baseline = statistics.median(samples["serial"])
    return {
        "trials": data.get("trials", 200000),
        "workers": data.get("workers", min(4, MAX_WEB_WORKERS)),
        "repeats": 3,
        "matching_counts": True,
        "scenario": result["scenario"],
        "counts": reference_counts,
        "chunk": data.get("chunk", 1024),
        "wall_ms": (time.perf_counter() - start) * 1000,
        "runs": [
            {"mode": mode, "times_ms": samples[mode], "median_ms": statistics.median(samples[mode]),
             "speedup": baseline / statistics.median(samples[mode]),
             "actual_workers": teams[mode][0] if len(set(teams[mode])) == 1 else None,
             "worker_counts": teams[mode]}
            for mode in modes
        ],
    }


def make_server(host="127.0.0.1", port=8000, engine=None):
    engine = find_engine(engine)
    compute_lock = threading.BoundedSemaphore(1)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT / "web"), **kwargs)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
            super().end_headers()

        def send_json(self, value, status=200):
            payload = json.dumps(value, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if urlsplit(self.path).path == "/api/info":
                self.send_json({"version": "0.1.0", "logical_cpus": os.cpu_count(),
                                "max_workers": MAX_WEB_WORKERS, "max_trials": MAX_WEB_TRIALS})
            elif urlsplit(self.path).path.startswith("/api/"):
                self.send_json({"error": "Unknown endpoint."}, 404)
            else:
                # Static requests can read web/ only; never serve directory listings.
                if Path(self.translate_path(self.path)).is_dir() and urlsplit(self.path).path != "/":
                    self.send_error(404)
                    return
                super().do_GET()

        def do_POST(self):
            path = urlsplit(self.path).path
            if path not in ("/api/analyze", "/api/compare"):
                self.send_json({"error": "Unknown endpoint."}, 404)
                return
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                self.send_json({"error": "Open the app from this server's local address."}, 403)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_json({"error": "Use application/json."}, 415)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 16384:
                    raise ValueError("Invalid request size.")
                data = json.loads(self.rfile.read(length))
                engine_arguments(data)
                if not compute_lock.acquire(blocking=False):
                    self.send_json({"error": "Another calculation is running. Try again in a moment."}, 409)
                    return
                try:
                    result = run_engine(engine, data) if path == "/api/analyze" else comparison(engine, data)
                finally:
                    compute_lock.release()
                self.send_json(result)
            except (ValueError, OverflowError) as error:
                self.send_json({"error": str(error)}, 400)
            except (RuntimeError, OSError) as error:
                self.send_json({"error": str(error)}, 500)

    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1", choices=("127.0.0.1", "localhost"))
    parser.add_argument("--engine", help="Optional path to the compiled C++ engine")
    args = parser.parse_args()
    try:
        server = make_server(args.host, args.port, args.engine)
    except (FileNotFoundError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(f"PokerDaddy is running at http://{args.host}:{server.server_address[1]}", flush=True)
    print("Press Ctrl+C to stop. All analysis runs locally.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

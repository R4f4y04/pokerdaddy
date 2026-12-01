"""Integration tests against the compiled engine and a real loopback HTTP server."""
import argparse
import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import statistics
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("poker_server", ROOT / "server.py")
server_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server_module)
ENGINE = None


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = server_module.make_server(port=0, engine=ENGINE)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, payload, path="/api/analyze", origin=None):
        headers = {"Content-Type": "application/json"}
        if origin:
            headers["Origin"] = origin
        request = Request(self.url + path, data=json.dumps(payload).encode(), headers=headers)
        return json.load(urlopen(request, timeout=60))

    def scenario(self, **overrides):
        data = dict(hero=["As", "Qs"], board=["Js", "7d", "2s"], opponents=2,
                    trials=1003, workers=2, seed="2026", mode="static")
        data.update(overrides)
        return data

    def test_home_and_runtime(self):
        with urlopen(self.url) as response:
            self.assertIn(b"PokerDaddy", response.read())
        with urlopen(self.url + "/api/info") as response:
            self.assertGreaterEqual(json.load(response)["max_workers"], 1)

    def test_serial_parallel_and_call_price(self):
        data = self.scenario()
        data.update(pot=80, call=20)
        parallel = self.post(data)
        data["mode"] = "serial"
        serial = self.post(data)
        self.assertEqual(parallel["counts"], serial["counts"])
        self.assertEqual(parallel["trials_completed"], 1003)
        self.assertEqual(parallel["call_analysis"]["break_even_equity"], 0.2)
        self.assertAlmostEqual(parallel["call_analysis"]["expected_chip_value"], parallel["equity"] * 100 - 20)

    def test_comparison_uses_real_matching_counts(self):
        result = self.post(self.scenario(), "/api/compare")
        self.assertTrue(result["matching_counts"])
        self.assertEqual(len(result["runs"]), 3)
        self.assertTrue(all(len(run["times_ms"]) == 3 for run in result["runs"]))
        self.assertEqual(result["scenario"]["board"], ["Js", "7d", "2s"])
        self.assertEqual(result["counts"]["wins"] + result["counts"]["ties"] + result["counts"]["losses"], 1003)
        baseline = next(run["median_ms"] for run in result["runs"] if run["mode"] == "serial")
        for run in result["runs"]:
            self.assertEqual(run["median_ms"], statistics.median(run["times_ms"]))
            self.assertAlmostEqual(run["speedup"], baseline / run["median_ms"])
            self.assertEqual(run["actual_workers"], 1 if run["mode"] == "serial" else 2)
            self.assertEqual(run["worker_counts"], [run["actual_workers"]] * 3)

    def test_royal_board_and_fold_terminal(self):
        data = self.scenario()
        data.update(hero=["2c", "3d"], board=["As", "Ks", "Qs", "Js", "Ts"])
        result = self.post(data)
        self.assertEqual(result["probabilities"]["tie"], 1)
        self.assertAlmostEqual(result["equity"], 1 / 3)
        data["opponents"] = 0
        result = self.post(data)
        self.assertTrue(result["terminal"])
        self.assertEqual(result["equity"], 1)
        self.assertEqual(result["trials_completed"], 0)

    def test_invalid_requests(self):
        for field, value in [
            ("board", ["As", "7d", "2s"]), ("board", ["Js"]), ("opponents", 9),
            ("trials", 0), ("trials", 1.5), ("trials", True), ("mode", "fake"),
            ("seed", "-1"), ("seed", str(2**64)), ("workers", 0),
            ("hero", ["As Qs", "Kd"]), ("pot", float("nan")),
        ]:
            data = self.scenario()
            data[field] = value
            with self.subTest(field=field, value=value):
                with self.assertRaises(HTTPError) as error:
                    self.post(data)
                self.assertEqual(error.exception.code, 400)
        with self.assertRaises(HTTPError) as error:
            self.post(self.scenario(), origin="https://unrelated.example")
        self.assertEqual(error.exception.code, 403)

    def test_cli_errors_are_structured(self):
        for args in [
            ["--hero", "As As"], ["--hero", "As Qs", "--board", "Js 2d"],
            ["--hero", "As Qs", "--seed", "-1"], ["--hero", "As Qs", "--pot", "80"],
        ]:
            result = subprocess.run([str(ENGINE), *args], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("error", json.loads(result.stderr))

    def test_benchmark_matrix_and_preserved_output(self):
        with tempfile.TemporaryDirectory() as directory:
            command = [
                sys.executable, str(ROOT / "scripts" / "benchmark.py"), "--engine", str(ENGINE),
                "--sizes", "17", "1003", "--workers", "1", "2", "3", "--repeats", "3",
                "--output", directory,
            ]
            completed = subprocess.run(command, capture_output=True, text=True, timeout=60)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            output = Path(directory)
            with (output / "raw.csv").open(newline="") as handle:
                raw = list(csv.DictReader(handle))
            with (output / "summary.csv").open(newline="") as handle:
                summary = list(csv.DictReader(handle))
            self.assertEqual(len(raw), 42)
            self.assertEqual(len(summary), 14)
            for row in summary:
                samples = [float(sample["elapsed_ms"]) for sample in raw
                           if sample["trials"] == row["trials"] and sample["mode"] == row["mode"]
                           and sample["requested_workers"] == row["workers"]]
                baseline = [float(sample["elapsed_ms"]) for sample in raw
                            if sample["trials"] == row["trials"] and sample["mode"] == "serial"]
                self.assertEqual(float(row["median_ms"]), statistics.median(samples))
                self.assertAlmostEqual(float(row["speedup"]), statistics.median(baseline) / statistics.median(samples))
            metadata_path = output / "metadata.json"
            original = metadata_path.read_bytes()
            metadata = json.loads(original)
            self.assertTrue(metadata["all_integer_counts_match"])
            self.assertIn("src/parallel.cpp", metadata["source_sha256"])
            repeated = subprocess.run(command, capture_output=True, text=True, timeout=20)
            self.assertEqual(repeated.returncode, 2)
            self.assertEqual(metadata_path.read_bytes(), original)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine")
    args, remaining = parser.parse_known_args()
    ENGINE = server_module.find_engine(args.engine)
    unittest.main(argv=[sys.argv[0], *remaining])

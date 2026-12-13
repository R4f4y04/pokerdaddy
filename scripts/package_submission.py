#!/usr/bin/env python3
"""Create a clean source/report ZIP and verify every packaged file's SHA-256."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = [
    ".gitattributes", ".gitignore", "CMakeLists.txt", "README.md", "START_HERE.md", "TEAM.md",
    "server.py", "requirements-report.txt", "Texas_Holdem_Hand_Analyzer_Project_Vision.docx",
]
FOLDERS = ["include", "src", "web", "tests", "scripts", "docs"]
EXCLUDED_PARTS = {".git", "build", "__pycache__", ".venv", "node_modules", "rendered", "test-results", "playwright-report"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "submission" / "PokerDaddy_Submission.zip")
    parser.add_argument("--replace", action="store_true", help="Replace the named output archive if it already exists.")
    args = parser.parse_args()
    target = args.output.resolve()
    if target.exists() and not args.replace:
        parser.error("Output exists. Choose another name or use --replace.")
    required = [
        "docs/report/PokerDaddy_Project_Report.pdf", "docs/report/PokerDaddy_Project_Report.html",
        "docs/report/evidence/ctest.txt", "docs/report/evidence/analytics-tests.txt",
        "docs/report/evidence/correctness-cases.json",
        "docs/measurements/submission-2026-12-13/raw.csv",
        "docs/measurements/submission-2026-12-13/summary.csv",
        "docs/measurements/submission-2026-12-13/metadata.json",
    ]
    for name in required:
        if not (ROOT / name).is_file():
            parser.error("Missing required submission file: " + name)
    paths = [ROOT / name for name in ROOT_FILES]
    for folder in FOLDERS:
        paths.extend(p for p in (ROOT / folder).rglob("*") if p.is_file())
    paths = sorted(set(p for p in paths if p.is_file() and
                       not any(part in EXCLUDED_PARTS for part in p.relative_to(ROOT).parts) and
                       p.suffix.lower() not in {".pyc", ".exe", ".dll", ".obj", ".o", ".log"}))
    for path in paths:
        if not path.resolve().is_relative_to(ROOT):
            raise RuntimeError("Refusing to package a path outside the project: " + str(path))
    target.parent.mkdir(parents=True, exist_ok=True)
    entries = {}
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in paths:
            relative = path.relative_to(ROOT).as_posix()
            data = path.read_bytes()
            archive.writestr("PokerDaddy/" + relative, data)
            entries[relative] = hashlib.sha256(data).hexdigest()
        manifest = "".join(f"{digest}  {name}\n" for name, digest in entries.items())
        archive.writestr("PokerDaddy/SHA256SUMS.txt", manifest.encode("utf-8"))
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        for name, digest in entries.items():
            assert hashlib.sha256(archive.read("PokerDaddy/" + name)).hexdigest() == digest
    archive_digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(f"{archive_digest}  {target.name}\n", encoding="utf-8")
    target.with_suffix(".contents.json").write_text(json.dumps({
        "archive": target.name, "sha256": archive_digest,
        "packaged_files_including_manifest": len(entries) + 1,
        "bytes": target.stat().st_size, "file_sha256": entries,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Created and verified {target}")
    print(f"{len(entries) + 1} files; {target.stat().st_size:,} bytes; SHA-256 {archive_digest}")


if __name__ == "__main__":
    main()

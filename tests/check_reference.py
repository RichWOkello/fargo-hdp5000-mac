"""Compare original or rebuilt driver output with checked-in print jobs."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
EMULATOR = ROOT / "emu" / "run_original.py"
PAYLOAD = ROOT / "original" / "payload"
PRINTER_DATA = ROOT / "driver/pkgroot/Library/Printers/Fargo/HDP5000"
FIXTURES = ROOT / "testdata"
SUITES = {"bars": "sweep_bars", "white": "sweep", "stress": "stress"}
STRESS_PAGES = {
    "disable_mag": ("photo_text",),
    "duplex_mixed": ("photo_text", "bars"),
    "lam": ("bars",),
    "mag": ("bars",),
    "noise_icc": ("noise",),
    "noise_none_ymckk": ("noise",),
    "pt_icc": ("photo_text",),
    "pt_kfull": ("photo_text",),
    "pt_premium": ("photo_text",),
    "pt_ymckh": ("photo_text",),
    "pt_ymc_split": ("photo_text",),
}
JOB_OPTIONS = re.compile(r"^DEBUG: arg 5: '(.*)'$", re.MULTILINE)


def job_inputs(suite, name):
    if suite == "stress":
        pages = STRESS_PAGES[name]
        raster = "duplex_mixed" if name == "duplex_mixed" else pages[0]
    elif name == "duplex":
        pages, raster = (suite, suite), f"{suite}2"
    else:
        pages, raster = (suite,), suite
    return ",".join(f"{page}.ppm" for page in pages), FIXTURES / f"{raster}.ras"


def run_case(reference, suite, native_filter, output):
    log_path = reference.with_suffix(".log")
    log = log_path.read_text(encoding="utf-8", errors="replace")
    match = JOB_OPTIONS.search(log)
    if not match:
        return f"Missing CUPS options in {log_path.name}"

    options = match[1]
    pages, raster = job_inputs(suite, reference.stem)
    if native_filter:
        env = dict(os.environ)
        env.setdefault("PPD", str(PAYLOAD / "usr/share/cups/model/HDP5000.ppd"))
        env.setdefault("HDP5000_DATADIR", str(PRINTER_DATA))
        command = [str(native_filter), "1", "user", "title", "1", options, str(raster)]
        with output.open("wb") as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.PIPE, env=env)
    else:
        command = [sys.executable, str(EMULATOR), pages, str(output), options]
        result = subprocess.run(command, capture_output=True, cwd=FIXTURES)

    if result.returncode:
        return f"Driver exited {result.returncode}\n{result.stderr.decode(errors='replace').rstrip()}"

    actual = output.read_bytes()
    expected = reference.read_bytes()
    if actual != expected:
        return f"Output differs from reference ({len(actual)} bytes vs {len(expected)} bytes)"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=SUITES, default="bars")
    parser.add_argument("--case", action="append", help="Case name, repeatable. Default: entire suite.")
    parser.add_argument("--filter", type=Path, help="Path to a built filter. Default: use the emulator.")
    args = parser.parse_args()

    native_filter = args.filter.resolve() if args.filter else None
    if native_filter and not native_filter.is_file():
        parser.error(f"Filter executable does not exist: {native_filter}")

    suite = ROOT / "reference" / SUITES[args.suite]
    cases = {path.stem: path for path in sorted(suite.glob("*.prn"))}
    if not cases:
        parser.error(f"No reference jobs found in {suite}")
    if args.suite == "stress" and cases.keys() != STRESS_PAGES.keys():
        parser.error("Stress inputs and saved references do not match")
    selected = args.case or cases
    unknown = [name for name in selected if name not in cases]
    if unknown:
        parser.error(f"Unknown case(s): {', '.join(unknown)}. Available: {', '.join(cases)}")

    failures = 0
    with tempfile.TemporaryDirectory() as directory:
        for index, name in enumerate(selected):
            output = Path(directory) / f"{index}.prn"
            try:
                error = run_case(cases[name], args.suite, native_filter, output)
            except OSError as exc:
                error = str(exc)
            failures += bool(error)
            print(f"FAIL {name}: {error}" if error else f"PASS {name}", flush=True)
    print(f"{len(selected) - failures} identical, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

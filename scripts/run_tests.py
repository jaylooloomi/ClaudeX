"""Run the Agents Neuron Hands tests in parallel, one process per test.

    python scripts/run_tests.py          quick tier: core logic, skips end-to-end modules
    python scripts/run_tests.py --full   every test (run this before merging to main)
    python scripts/run_tests.py --jobs 8 limit the number of parallel processes

Each test runs in its own process with `tests/` as the start directory, the
same way `python -m unittest discover -s tests` imports it, so results match the
serial run. CLAUDECODE is removed from the environment, as the serial command does
with `env -u CLAUDECODE`.
"""

import argparse
import os
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"

# End-to-end modules: real installs, runtimes, hosts and whole-flow rehearsals.
# They are slow and change rarely; the quick tier leaves them to --full.
SLOW = {
    "test_acceptance",
    "test_benchmarks",
    "test_claude_code",
    "test_integration",
    "test_interface",
    "test_migrate",
    "test_restore",
    "test_runtime",
    "test_scheduled",
}


def collect(full):
    sys.path[:0] = [str(TESTS), str(ROOT)]
    suite = unittest.defaultTestLoader.discover(str(TESTS), top_level_dir=str(TESTS))
    ids = []

    def walk(item):
        if isinstance(item, unittest.TestSuite):
            for child in item:
                walk(child)
        else:
            ids.append(item.id())

    walk(suite)
    broken = [i for i in ids if i.startswith("unittest.loader.")]
    if broken:
        sys.exit("cannot import: " + ", ".join(broken))
    return [i for i in ids if full or i.split(".", 1)[0] not in SLOW]


def environment():
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    return env


def run(test_id, env):
    started = time.monotonic()
    done = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", test_id],
        cwd=TESTS,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return test_id, done.returncode, time.monotonic() - started, done.stderr + done.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--full", action="store_true", help="run every test, end-to-end modules included")
    parser.add_argument("--jobs", type=int, default=min(16, os.cpu_count() or 4), help="parallel processes")
    parser.add_argument("--slowest", type=int, default=5, help="list the N slowest tests at the end")
    args = parser.parse_args()

    ids = collect(args.full)
    tier = "full" if args.full else "quick"
    print(f"{tier}: {len(ids)} tests, {args.jobs} at a time", flush=True)
    env = environment()
    started = time.monotonic()
    failed, times = [], []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(run, test_id, env) for test_id in ids]
        for count, future in enumerate(as_completed(futures), 1):
            test_id, code, seconds, output = future.result()
            times.append((seconds, test_id))
            if code:
                failed.append((test_id, output))
                print(f"FAIL {test_id}", flush=True)
            elif count % 50 == 0:
                print(f"{count}/{len(ids)}", flush=True)

    # A test that fails under parallel load is re-run once on its own. If it then passes it is
    # reported as flaky by name, not counted as a failure, so a busy machine does not block a merge.
    flaky = []
    for test_id, output in list(failed):
        if run(test_id, env)[1] == 0:
            failed.remove((test_id, output))
            flaky.append(test_id)
    for test_id in flaky:
        print(f"FLAKY {test_id} (failed in parallel, passed when re-run alone)")
    for test_id, output in failed:
        print(f"\n===== {test_id}\n{output.rstrip()}")
    if args.slowest:
        print("\nslowest:")
        for seconds, test_id in sorted(times, reverse=True)[: args.slowest]:
            print(f"  {seconds:6.1f}s  {test_id}")
    elapsed = time.monotonic() - started
    print(f"\n{tier}: {len(ids) - len(failed)} passed, {len(failed)} failed in {elapsed:.0f}s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

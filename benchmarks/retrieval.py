"""Measure search against offline synthetic repositories. See benchmarks/README.md."""
import argparse
import json
import math
import os
import platform
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from neuron_hands import pool, repository, search


# The relevant items and contexts were hand-selected when the fixture was designed.
GOLD = {
    "prototype wireflow": {"sample-00000", "sample-00001"},
    "estimate labor": {"sample-00002", "sample-00003"},
    "unmatchedquasar": set(),
}
GRANT = {"actor": "owner", "scopes": ["global", "project:studio"]}
# BENCH-1: every synthetic body holds these words, so ranking, task fit and exclusion run over every
# authorized entry instead of a few exact title matches. All fixture entries weigh the same, so the
# expected order is by task fit, then ID: every fifth entry's applicability also names review, and every
# seventh entry carries the "archived batch 3" exclusion.
LOOSE = [
    {"query": "inspect output decision"},
    {"query": "inspect the output and retain the decision", "task": "synthetic development review"},
    {"query": "inspect output decision", "task": "archived batch 3"},
]
# Predeclared gates (benchmarks/README.md). Latency gates apply at 10,000 entries.
GATES = {"warm_p95_ms": 250, "loose_p95_ms": 250, "minimum_byte_reduction": .90}


def sample(i):
    labels = ["Prototype wireflow layout", "Prototype wireflow accessibility",
              "Estimate labor assumptions", "Estimate labor risks"]
    title = labels[i % 4] if i < 8 else f"Inventory bin {i} inspection"
    scope = "project:elsewhere" if 4 <= i < 8 else "project:studio"
    return {"id": f"sample-{i:05d}", "topic": f"topic-{i // 50:04d}", "type": "lesson",
            "status": "active", "scope": scope, "title": title, "tags": [],
            "body": f"{title}. Inspect the output and retain the justified decision.",
            # Each entry has its own applies and excludes text, so no per-text memo collapses the work.
            "applies": f"synthetic development area{i:05d}" + (" review" if i % 5 == 0 else ""),
            "excludes": f"archived batch {i % 7}; legacy import{i:05d}",
            "why": "Support repeatable review.",
            "source_ref": f"fixture-{i}", "evidence": f"Synthetic check {i} passed.",
            "approved_at": "2026-11-28T10:00:00Z", "proposed_at": "2026-11-28T09:00:00Z"}


def timed(fn):
    start = time.perf_counter_ns()
    result = fn()
    return (time.perf_counter_ns() - start) / 1e6, result


def times(samples):
    ordered = sorted(samples)
    return {"rounds": len(samples), "p50_ms": round(statistics.median(ordered), 2),
            "p95_ms": round(ordered[math.ceil(len(samples) * .95) - 1], 2)}


def full_read(repo, version):
    """Scan all committed topics, then serialize only authorized formal content."""
    fragments, ids = [], set()
    for _, items in search._read_topics(repo, sorted(search._topic_blobs(repo, version).items())):
        visible = [x for x in items if x["scope"] in GRANT["scopes"] and x["status"] == "active"]
        if visible:
            fragments.append(pool.format_topic(visible))
            ids.update(x["id"] for x in visible)
    return "\n".join(fragments), ids


def measure(repo, size, token_count):
    repository.dispatch("init", repo, GRANT, {})
    folder = repo / "memory"
    folder.mkdir()
    for start in range(0, size, 50):
        group = [sample(i) for i in range(start, min(start + 50, size))]
        (folder / (group[0]["topic"] + ".md")).write_text(pool.format_topic(group), encoding="utf-8")
    repository.git(repo, "add", "--", "memory")
    repository.git(repo, "commit", "-qm", "Synthetic benchmark corpus")
    version = repository.head(repo)

    def query(q):
        return search.dispatch("search", repo, GRANT, {"query": q})
    cache = repository.private_dir(repo) / search.INDEX_FILE
    cold = []
    for _ in range(3):
        cache.unlink(missing_ok=True)  # this measurement's disposable database only
        latency, _ = timed(lambda: query("prototype wireflow"))
        cold.append(latency)
    rebuild = []
    for _ in range(3):
        latency, coverage = timed(lambda: search.dispatch("reindex", repo, GRANT, {}))
        assert coverage["entries"] == size
        rebuild.append(latency)

    full_latencies = []
    for _ in range(3):
        latency, (corpus, all_ids) = timed(lambda: full_read(repo, version))
        full_latencies.append(latency)
    assert len(all_ids) == size - 4
    full_bytes = len(corpus.encode("utf-8"))
    by_query, warm = {}, []
    for q, gold in GOLD.items():
        latencies = []
        for _ in range(10):
            elapsed, data = timed(lambda: query(q))
            latencies.append(elapsed)
        warm.extend(latencies)
        ids = [item["id"] for item in data["results"]]
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        recall = len(set(ids) & gold) / len(gold) if gold else None
        by_query[q] = {
            "expected": sorted(gold), "returned": ids,
            "recall_at_5": recall, "full_corpus_recall": len(all_ids & gold) / len(gold) if gold else None,
            "exact_result": set(ids) == gold, "bytes": len(payload.encode()),
            "tokens": token_count(payload), "warm": times(latencies),
        }
    loose, loose_warm = [], []
    for case in LOOSE:
        terms = search.words(case["query"])
        matched = [s for s in map(sample, range(size)) if s["scope"] in GRANT["scopes"] and terms & search.words(
            " ".join((s["title"], s["body"], s["why"], s["applies"], *s["tags"])))]
        context = case.get("task", "") + " " + case["query"]
        task = search.words(case.get("task", ""))
        expected = [s["id"] for s in sorted(
            (s for s in matched if not search._excluded(s["excludes"], context)),
            key=lambda s: (-len(search.words(s["applies"]) & task), s["id"]))][:5]
        latencies = []
        for _ in range(10):
            elapsed, data = timed(lambda: search.dispatch("search", repo, GRANT, case))
            latencies.append(elapsed)
        loose_warm.extend(latencies)
        ids = [item["id"] for item in data["results"]]
        loose.append({**case, "matched": len(matched), "expected": expected, "returned": ids,
                      "exact_result": ids == expected, "warm": times(latencies)})
    update = []
    topic = folder / "topic-0000.md"
    changed = pool.parse_topic(topic.read_text(encoding="utf-8"))
    # Inspect changed paths from the committed tree and check invalidation through normal reads.
    for turn in range(3):
        changed[0]["body"] = f"Changed sample decision number {turn}."
        topic.write_text(pool.format_topic(changed), encoding="utf-8")
        repository.git(repo, "add", "--", str(topic))
        repository.git(repo, "commit", "-qm", "Synthetic increment")
        elapsed, current = timed(lambda: query("wireflow"))
        update.append(elapsed)
        assert any(result["summary"] == changed[0]["body"] for result in current["results"])
    minimum_reduction = 1 - max(r["bytes"] for r in by_query.values()) / full_bytes
    timing, loose_timing = times(warm), times(loose_warm)
    fast = size != 10000 or (timing["p95_ms"] < GATES["warm_p95_ms"]
                             and loose_timing["p95_ms"] < GATES["loose_p95_ms"])
    return {"entries": size, "topic_files": math.ceil(size / 50), "cold": times(cold),
            "forced_rebuild": times(rebuild), "warm": timing,
            "loose": {"warm": loose_timing, "queries": loose}, "one_topic_update": times(update),
            "full_scan": times(full_latencies), "full_authorized_bytes": full_bytes,
            "full_authorized_tokens": token_count(corpus), "queries": by_query,
            "minimum_byte_reduction": round(minimum_reduction, 5),
            "passed": all(r["exact_result"] for r in [*by_query.values(), *loose])
                      and minimum_reduction >= GATES["minimum_byte_reduction"] and fast}


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[100, 1000, 10000])
    parser.add_argument("--tokens", action="store_true",
                        help="measure cl100k_base via optional tiktoken and its vocabulary")
    args = parser.parse_args()
    count = lambda text: None
    tokenizer = "unmeasured"
    if args.tokens:
        import tiktoken
        encoder = tiktoken.get_encoding("cl100k_base")
        count = lambda text: len(encoder.encode_ordinary(text))
        tokenizer = f"cl100k_base / tiktoken {tiktoken.__version__}"
    hardware = platform.processor() or platform.machine()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        hardware = next((line.split(":", 1)[1].strip() for line in cpuinfo.read_text().splitlines()
                         if line.startswith("model name")), hardware)
    result = {"platform": platform.platform(), "cpu": hardware, "logical_cpus": os.cpu_count(),
              "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
              "git": subprocess.check_output(["git", "--version"], text=True).strip(),
              "tokenizer": tokenizer, "measurements": []}
    with tempfile.TemporaryDirectory() as tmp:
        for size in args.sizes:
            if size < 8:
                parser.error("use at least eight entries")
            result["measurements"].append(measure(Path(tmp) / str(size), size, count))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(not all(row["passed"] for row in result["measurements"]))


if __name__ == "__main__":
    sys.exit(main())

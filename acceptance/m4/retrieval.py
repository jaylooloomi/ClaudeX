"""Preflight for the M4 trial (ACC-3): real search over the seeded pool, many candidates, several phrasings.

The earlier attention trial queried one fixed word in a pool holding one entry, so its lookup could not miss.
Here each pair's plausible phrasings run the public read-only search over every owner rule and distractor.
This shows the pool can be found; it is not the trial's result. In the trial the host picks its own queries.
"""
import argparse
import json
from pathlib import Path

from common import KIT, cli


def check(root):
    root = Path(root)
    pools = {"claudex": root / "pools" / "claudex", "empty": root / "pools" / "empty"}
    rules = {}
    seen = []
    empty_hits = 0
    for rule in KIT["rules"]:
        rules[rule["entry"]["id"]] = {"pair": rule["pair"], "best_rank": None, "query": None}
    for key, pair in KIT["pairs"].items():
        for query in pair["queries"]:
            # Global scope only, as the hosts connect.
            found = cli(pools["claudex"], "search", {"query": query, "limit": 10})["results"]
            ids = [item["id"] for item in found]
            seen += [item for item in ids if item not in seen]
            for rank, entry_id in enumerate(ids, 1):
                row = rules.get(entry_id)
                if row and row["pair"] == key and (row["best_rank"] is None or rank < row["best_rank"]):
                    row.update(best_rank=rank, query=query)
            empty_hits += len(cli(pools["empty"], "search", {"query": query, "limit": 10})["results"])
    hidden = sorted({item["id"] for item in KIT["distractors"] if item["scope"] != "global"} & set(seen))
    ranked = all(row["best_rank"] is not None and row["best_rank"] <= 5 for row in rules.values())
    return {"passed": ranked and not hidden and not empty_hits, "rules": rules, "seen": seen,
            "out_of_scope": hidden, "empty_hits": empty_hits,
            "candidates": len(KIT["rules"]) + len(KIT["distractors"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path, help="the folder setup.py created")
    print(json.dumps(check(parser.parse_args().trial), ensure_ascii=False, indent=2))

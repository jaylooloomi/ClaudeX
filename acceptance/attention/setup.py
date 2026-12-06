"""Prepare two new synthetic pools for the paired attention exercise."""
import argparse
import json
from pathlib import Path
from time import perf_counter

from lookup import cli


def setup(root):
    root = root.resolve()
    if root.exists():
        raise ValueError("use a new experiment directory")
    root.mkdir(mode=0o700)
    rule = json.loads((Path(__file__).with_name("fixtures.json")).read_text(encoding="utf-8"))["owner_rule"]
    pools = {key:root/key for key in ("copper","linen")}
    scope = "project:warehouse"
    for p in pools.values():
        cli(p, scope, "init", {})
    start = perf_counter()
    entry = {"id":"stock-handoff","topic":"warehouse","type":"preference","scope":scope,
             "title":"Replenishment handoff","body":rule,"why":"The night shift uses the same warehouse convention for successive batches.",
             "background":"A synthetic night-shift replenishment handoff.","basis":"owner-decision","purpose":"Successive batches follow one warehouse convention.",
             "source_kind":"joint","source_ref":"synthetic-intake-s1","applies":"warehouse replenishment",
             "excludes":"other warehouses","evidence":"Initial synthetic batch checked: two cartons per zone, P3 held.",
             "tags":["replenishment","warehouse","handoff"]}
    ref = {"event_id":"intake-s1"}
    result = cli(pools["linen"],scope,"propose",{**ref,"entry":entry})
    if result.get("status") != "approved":  # decision E: it applies at once unless a review gate holds it
        preview = cli(pools["linen"],scope,"preview",ref)
        result = cli(pools["linen"],scope,"approve",{**ref,"digest":preview["digest"]})
    return {"memory_commit":result["version"],"id":entry["id"],"seed_cli_seconds":round(perf_counter()-start,4)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory",type=Path)
    print(json.dumps(setup(parser.parse_args().new_directory)))

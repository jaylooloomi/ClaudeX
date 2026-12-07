"""Run the public CLI against an empty synthetic pool. No real memory is needed."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from codex_client import ROOT, cli


def run(repo):
    # Never seed a user's existing memory. All input comes from shipped fixtures.
    if repo.exists():
        raise ValueError("select a new path for the synthetic pool")
    cli(repo, "init", {})
    versions = {}
    for name in ("delivery", "estimate", "prototype"):
        proposal = json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))
        submitted = cli(repo, "propose", proposal)
        assert submitted["status"] == "pending", submitted
        event = {"event_id":proposal["event_id"]}
        digest = cli(repo, "preview", event)["digest"]
        versions[name] = cli(repo, "approve", {**event, "digest":digest})["version"]
    selected = {}
    for query, expected in (("estimate", "estimate-risk-first"), ("prototype", "test-prototype"),
                            ("unspecifiedgalaxy", None)):
        result = cli(repo, "search", {"query":query,"limit":2})
        ids = [item["id"] for item in result["results"]]
        assert (ids and ids[0] == expected) if expected else not ids, ids
        selected[query] = ids
    return {"versions":versions,"selected":selected,"health":cli(repo, "health", {})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep-new", type=Path, help="retain the experiment in this new path")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="neuron-hands-demo-") as directory:
        repo = args.keep_new or Path(directory) / "memory"
        print(json.dumps(run(repo.absolute()),indent=2,ensure_ascii=False))

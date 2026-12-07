"""One read through public search/get, restricted to the assigned synthetic pool."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter

PRODUCT = Path(__file__).resolve().parents[2]


def cli(repo, scope, action, args):
    cmd = [sys.executable,"-B","-m","neuron_hands","--repo",str(repo),"--scope",scope]
    if action in {"search","get"}:
        cmd.append("--read-only")
    # The CLI writes UTF-8; decode it as such whatever the console code page is (cp950 here).
    out = subprocess.run([*cmd,action,"--file","-"],input=json.dumps(args),text=True,encoding="utf-8",
                         capture_output=True,cwd=PRODUCT,check=True,timeout=20)
    return json.loads(out.stdout)


def lookup(repo):
    start = perf_counter()
    scope = "project:warehouse"
    hits = cli(repo,scope,"search",{"query":"replenishment","limit":1})["results"]
    experience = None
    if hits:
        found = cli(repo,scope,"get",{"id":hits[0]["id"]})
        entry = found["entry"]
        experience = {"id":entry["id"],"version":found["version"],"source_ref":entry["source_ref"],
                      "body":entry["body"],"applies":entry["applies"]}
    return {"experience":experience,"lookup_seconds":round(perf_counter()-start,4)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pool",type=Path)
    print(json.dumps(lookup(parser.parse_args().pool),ensure_ascii=False))

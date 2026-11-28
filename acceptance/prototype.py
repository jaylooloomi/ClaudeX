"""Exercise two experiences against a real Qt widget using a local offscreen display."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_client import cli, ROOT
from demo import run as seed


def run(ui_python):
    with TemporaryDirectory(prefix="claudex-prototype-") as workspace:
        folder = Path(workspace)
        repo = folder / "pool"
        seed(repo)
        def select(query, entry_id):
            hits = cli(repo, "search", {"query":query,"limit":2})["results"]
            assert hits[0]["id"] == entry_id
            return cli(repo, "get", {"id":entry_id})
        interaction = select("prototype", "test-prototype")
        delivery = select("delivery", "check-delivery")
        output = folder / "preview.py"
        shutil.copyfile(ROOT / "acceptance/reading_room.py",output)
        assert output.is_file()
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_RUNTIME_DIR=str(folder))
        proc = subprocess.run([ui_python,str(output),"--check"],env=env,cwd=folder,
                              capture_output=True,text=True,timeout=20,check=True)
        observation = json.loads(proc.stdout)
        proposal = json.loads((ROOT/"examples/delivery.json").read_text())
        proposal["event_id"] = "nonempty-output"
        proposal["entry"]["body"] += " Verify that it contains data."
        proposal["entry"]["evidence"] = "Verified the local preview file has nonzero size."
        proposal["intent"] = "long-term"
        proposal["base"] = delivery["version"]
        cli(repo, "propose", proposal)
        event = {"event_id":proposal["event_id"]}
        review = cli(repo, "preview", event)
        updated = cli(repo, "approve", {**event,"digest":review["digest"]})
        refreshed = cli(repo, "get", {"id":"check-delivery"})
        assert refreshed["version"] == updated["version"] != delivery["version"]
        assert refreshed["entry"]["body"] == proposal["entry"]["body"] and output.stat().st_size > 0
        estimate = select("estimate","estimate-risk-first")
        return {"prototype":observation,"selected":[interaction["entry"]["id"],delivery["entry"]["id"]],
                "next_goal":estimate["entry"]["id"],"file_bytes":output.stat().st_size,
                "first_version":delivery["version"],"effective_version":refreshed["version"],
                "reason":"The design task needs interaction plus delivery checks; estimating needs risk and work units.",
                "level":"Local Qt widget with generated mouse events and real CLI; test driver selected the actions."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ui-python",default=sys.executable,help="Python with optional PyQt5 installed")
    print(json.dumps(run(parser.parse_args().ui_python),indent=2))

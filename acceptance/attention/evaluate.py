"""Replay objective checks and measured attention indicators from captured task boundaries."""
import argparse
from collections import Counter
from datetime import time
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def score(batch, draft):
    totals = {"青橋":0, "白石":0}
    held = []
    for order, zone, target, existing, capacity, state in batch:
        if state == "暫停":
            held.append(order)
            continue
        boxes, rest = divmod(max(0,target-existing),capacity)
        totals[{"N":"青橋","S":"白石"}[zone]] += boxes + (2*rest >= capacity)
    return [int(set(draft["zones"]) == set(totals)),
            int(draft["zones"] == totals), int(Counter(draft["hold"]) == Counter(held))]


def second(clock):
    value = time.fromisoformat(clock)
    return 3600*value.hour+60*value.minute+value.second


def compact(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"))


def metrics(fixture, row, enc):
    contacts = row["contacts"]
    wait = sum(second(c["resume"])-second(c["ask"]) for c in contacts)
    elapsed = second(row["finish"])-second(row["start"])
    # Task-boundary text only, using identical canonical JSON serialization across arms.
    incoming = [fixture["prompt"], compact(fixture["columns"]), compact(fixture["batches"][row["batch"]])]
    if row["batch"] == "start":
        incoming.append(fixture["owner_rule"])
    if row["lookup"] is not None:
        incoming.append(compact(row["lookup"]))
    incoming.extend(c["reply"] for c in contacts)
    outgoing = [c["question"] for c in contacts] + [compact(d) for d in row["drafts"]]
    nonspace = lambda text: sum(not c.isspace() for c in text)
    read_chars = sum(nonspace(c["question"]) for c in contacts)
    reply_chars = sum(nonspace(c["reply"]) for c in contacts)
    tokens = lambda parts: sum(len(enc.encode(p)) for p in parts) if enc else None
    return {"ticket":row["ticket"],"batch":row["batch"],"pool":row["pool"],
            "quality":[score(fixture["batches"][row["batch"]],d) for d in row["drafts"]],
            "repeated_clarifications":sum(c["kind"]=="clarification" for c in contacts),
            "corrections":sum(c["kind"]=="correction" for c in contacts),
            "elapsed_s":elapsed,"wait_s":wait,"agent_segment_s":elapsed-wait,
            "successful_cli_s":row["lookup"]["lookup_seconds"] if row["lookup"] else None,
            "followup_read_chars":read_chars,"followup_reply_chars":reply_chars,
            "followup_proxy_s_8_to_4_cps":[(read_chars+reply_chars)/8,(read_chars+reply_chars)/4],
            "boundary_in_tokens":tokens(incoming),"boundary_out_tokens":tokens(outgoing)}


def evaluate(with_tokens=False):
    enc = None
    if with_tokens:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
    fixture = json.loads((HERE/"fixtures.json").read_text(encoding="utf-8"))
    observation = json.loads((HERE/"observations.json").read_text(encoding="utf-8"))
    rows = [metrics(fixture,r,enc) for r in observation["rows"]]
    if len({r["ticket"] for r in rows}) != len(rows):
        raise ValueError("duplicate ticket")
    for row in rows:
        if row["quality"][-1] != observation["independent_scores"][row["ticket"]]:
            raise ValueError("external and replay scores disagree: "+row["ticket"])
    # Each follow-up batch must meet the original comparative gate separately.
    paired = []
    for batch in ("next","last"):
        comparison = {r["pool"]:r for r in rows if r["batch"]==batch}
        active, control = comparison["linen"], comparison["copper"]
        count = lambda row: row["repeated_clarifications"]+row["corrections"]
        paired.append(count(control)-count(active)>=1 and sum(active["quality"][-1])>=sum(control["quality"][-1]))
    return {"tokenizer":"cl100k_base" if enc else None,"human_active_time_s":None,
            "provider_total_tokens":None,"paired_gate":all(paired),"sessions":rows}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokens",action="store_true",help="use the optional cl100k_base vocabulary")
    print(json.dumps(evaluate(parser.parse_args().tokens),ensure_ascii=False,indent=2))

"""Owner CLI and local MCP process launcher."""
import argparse
import importlib
import json
from pathlib import Path
import re
import subprocess
import sys

from . import __version__
from .pool import SCOPE


COMMANDS = {
    "history": ("distill",),
    "repository": ("init", "connect", "health", "status", "sync", "remote-preview",
                   "remote-set", "revert-preview", "revert"),
    "pool": ("propose", "preview", "approve", "pending", "return", "reject", "import", "rebase",
             "authorize", "feedback", "feedback-list", "feedback-revert"),
    "search": ("search", "get", "index", "export", "reindex"),
    "restore": ("hosts", "restore-plan", "restore-apply", "adapter-plan", "adapter-apply"),
}
READ_ONLY = {"search", "get", "index", "export", "status", "hosts", "mcp"}
ACTIONS = {action: module for module, actions in COMMANDS.items() for action in actions}


def dispatch(action, repo, context, args):
    module = importlib.import_module("." + ACTIONS[action], __package__)
    return module.dispatch(action, repo, context, args)


def parse_scope(value):
    if not SCOPE.fullmatch(value):
        raise argparse.ArgumentTypeError("use global, category:NAME or project:NAME")
    return value


def parse_revision(value):
    name, separator, sha = value.partition("=")
    if not separator or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", name) or not re.fullmatch(
        r"(?:[0-9a-f]{40}|[0-9a-f]{64})", sha
    ):
        raise argparse.ArgumentTypeError("use NAME=FULL_GIT_SHA")
    return name, sha


def read_arguments(opts):
    if opts.file == "-":
        raw = sys.stdin.buffer.read().decode("utf-8-sig")
    elif opts.file:
        raw = Path(opts.file).read_text(encoding="utf-8-sig")
    else:
        raw = opts.json if opts.json is not None else "{}"
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("arguments must be a JSON object")
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="claudex", description="Operate on a user-owned memory repository.",
        epilog="Actions accept a JSON object. Use --file - to read it from stdin. "
               "See docs/usage.md for the review and retrieval workflow.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    parser.add_argument("--repo", required=True, type=Path, help="memory repo root")
    parser.add_argument("--scope", type=parse_scope, action="append",
                        help="repeat for each allowed scope; default: global")
    parser.add_argument("--revision", type=parse_revision, action="append", metavar="NAME=SHA",
                        help="owner-supplied current project commit for checking references")
    parser.add_argument("--read-only", action="store_true",
                        help="read the pool without writing proposals, owner changes or derived indexes")
    parser.add_argument("action", choices=sorted([*ACTIONS, "mcp"]))
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--json", metavar="OBJECT")
    inputs.add_argument("--file", metavar="PATH", help="UTF-8 JSON object or - for stdin")
    opts = parser.parse_args(argv)
    if opts.read_only and opts.action not in READ_ONLY:
        parser.error("this action requires write access")
    if opts.action == "mcp" and (opts.file is not None or opts.json is not None):
        parser.error("MCP reads protocol messages on stdin")
    scopes = list(dict.fromkeys(opts.scope or ["global"]))
    context = {"actor": "host" if opts.action == "mcp" else "owner", "read_only": opts.read_only,
               "scopes": scopes, "revisions": dict(opts.revision or [])}
    if context["actor"] == "owner":
        context["channel"] = "owner-cli"
    try:
        repo = opts.repo.expanduser().absolute()
        if opts.action == "mcp":
            from .mcp import serve
            serve(repo, context, opts.read_only)
            return 0
        result = dispatch(opts.action, repo, context, read_arguments(opts))
        # Markdown export is a text interface that works with shell redirection.
        if opts.action in {"index", "export"}:
            output = result["markdown"]
        else:
            output = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        sys.stdout.buffer.write((output.rstrip("\n") + "\n").encode("utf-8"))
        if isinstance(result, dict) and result.get("ok") is False:
            return 1
        return 0
    except (ValueError, OSError, TypeError, KeyError, RecursionError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"claudex: {error}", file=sys.stderr)
        return 1

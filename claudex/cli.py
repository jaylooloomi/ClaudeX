"""Owner CLI and local MCP process launcher."""
import argparse
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from . import __version__, inbox
from .pool import SCOPE


COMMANDS = {
    "history": ("distill",),
    "repository": ("init", "connect", "health", "status", "sync", "remote-preview",
                   "remote-set", "revert-preview", "revert"),
    "pool": ("propose", "preview", "approve", "pending", "return", "reject", "import", "rebase",
             "authorize", "feedback", "feedback-list", "feedback-revert", "review-plan", "review"),
    "search": ("search", "get", "index", "export", "reindex"),
    "restore": ("hosts", "restore-plan", "restore-apply", "adapter-plan", "adapter-apply", "distiller-login",
                "distiller-check"),
    "migrate": ("layout-migrate",),
    "runtime": ("runtime-plan", "runtime-apply"),
    "worker": ("hook-status", "distill-next", "distill-submit"),
}
# layout-migrate previews under --read-only; applying it with a digest needs write access.
READ_ONLY = {"search", "get", "index", "export", "status", "hosts", "mcp", "layout-migrate", "runtime-plan",
             "hook-status"}
ACTIONS = {action: module for module, actions in COMMANDS.items() for action in actions}
# Design 4.5: with CLAUDECODE set (a process started by Claude Code), only these actions run.
UNGUARDED = {"search", "get", "index", "export", "status", "hosts", "health", "preview", "pending",
             "feedback-list", "remote-preview", "revert-preview", "restore-plan", "adapter-plan",
             "runtime-plan", "review-plan", "hook-status", "mcp",
             # The scheduled distiller's session (owner decision 2026-11-30): it only creates pending candidates on
             # the claude-code-hook channel, never approves, and runs as a Claude app scheduled task. distill-next
             # prints excerpts, so worker.dispatch refuses both inside an allowlisted project's folder.
             "distill-next", "distill-submit"}
# Design 2.5: these run the inbox intake first, so new inbox candidates and inbox errors show.
INTAKE = {"pending", "review-plan", "review"}
RUNTIME = {"runtime-plan", "runtime-apply"}
FLAGS = {"digest": {"layout-migrate"}, "commit": RUNTIME, "checkout": RUNTIME, "root": RUNTIME,
         "plan_id": {"runtime-apply"}}
CHOICES = {"a": "approve", "r": "return", "j": "reject", "s": "skip"}
# With the hooks configuration, MCP resolves the project on every call (design 3.10).
CONFIGURED = {"mcp", "hook-status", "distill-next", "distill-submit"}
# These need no --repo: runtime and distiller actions have none, and the hooks actions read it from hooks.json.
REPOLESS = RUNTIME | {"hook-status", "distill-next", "distill-submit", "hosts", "distiller-login", "distiller-check"}


def dispatch(action, repo, context, args):
    module = importlib.import_module("." + ACTIONS[action], __package__)
    return module.dispatch(action, repo, context, args)


def intake(repo):
    """Line 4's inbox procedure; it takes the writer lock per proposal, so callers hold no lock here."""
    report = inbox.ingest(repo)
    return {"intake": report, **inbox.list_errors(repo)}


def _say(text):
    sys.stdout.buffer.write((text.rstrip("\n") + "\n").encode("utf-8"))
    sys.stdout.flush()


def _terminal():
    """stdin is an interactive console; on Windows the NUL device also reports isatty, so ask the console."""
    if sys.stdin is None or not sys.stdin.isatty():
        return False
    if os.name != "nt":
        return True
    import ctypes
    import msvcrt
    try:
        handle = msvcrt.get_osfhandle(sys.stdin.fileno())
    except (OSError, ValueError):
        return False
    return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(ctypes.c_ulong())))


def interactive_review(repo, context, ask=None):
    """Batch review on a terminal: show each candidate card, then apply the decisions in one review call."""
    ask = ask or input
    plan = dispatch("review-plan", repo, context, {})
    decisions = []
    cards = [card for group in plan["groups"] for card in group["candidates"]]
    for card in cards:
        _say(json.dumps(card, ensure_ascii=False, indent=2))
        choice = ""
        while choice not in {*CHOICES, "q"}:
            try:
                choice = ask("[a]pprove, [r]eturn, re[j]ect, [s]kip, [q]uit: ").strip().lower()
            except EOFError:
                choice = "q"
        if choice == "q":
            break
        decision = {"event_id": card["event_id"], "decision": CHOICES[choice], "digest": card["review_digest"]}
        if decision["decision"] in {"return", "reject"}:
            decision["why"] = ask("why: ")
        decisions.append(decision)
    if not decisions:
        return {"version": plan["version"], "results": [], "ok": True}
    return dispatch("review", repo, context, {"decisions": decisions})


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
    parser.add_argument("--repo", type=Path,
                        help="memory repo root (optional for hosts, runtime-*, distiller-*, distill-* and hook-status)")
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
    parser.add_argument("--digest", help="layout-migrate: apply the reviewed preview with this digest")
    parser.add_argument("--commit", help="runtime-plan/apply: the full reviewed ClaudeX commit SHA")
    parser.add_argument("--checkout", help="runtime-plan/apply: the ClaudeX checkout (default: this product)")
    parser.add_argument("--root", help="runtime-plan/apply: the install root "
                                       "(default: CLAUDEX_HOME, else %%USERPROFILE%%/.claudex on Windows)")
    parser.add_argument("--plan-id", dest="plan_id", help="runtime-apply: the reviewed plan_id")
    parser.add_argument("--config", type=Path, help="mcp, hook-status, distill-next, distill-submit: "
                                                    "the Claude Code hooks.json")
    opts = parser.parse_args(argv)
    if opts.config is not None and opts.action not in CONFIGURED:
        parser.error(f"--config applies to {', '.join(sorted(CONFIGURED))} only")
    if opts.repo is None and opts.action not in REPOLESS:
        parser.error("the following arguments are required: --repo")
    if os.environ.get("CLAUDECODE") and opts.action not in UNGUARDED:
        # Only stops processes that inherit CLAUDECODE; it is not a hard boundary (design 4.5, 7).
        parser.error(f"{opts.action} is refused inside Claude Code (CLAUDECODE is set); run it from your own terminal")
    if opts.read_only and opts.action not in READ_ONLY:
        parser.error("this action requires write access")
    flags = {name: getattr(opts, name) for name in FLAGS if getattr(opts, name) is not None}
    for name in flags:
        if opts.action not in FLAGS[name]:
            parser.error(f"--{name.replace('_', '-')} applies to {', '.join(sorted(FLAGS[name]))} only")
    interactive = opts.action == "review" and opts.file is None and opts.json is None
    if opts.action == "mcp" and (opts.file is not None or opts.json is not None):
        parser.error("MCP reads protocol messages on stdin")
    scopes = list(dict.fromkeys(opts.scope or ["global"]))
    context = {"actor": "host" if opts.action == "mcp" else "owner", "read_only": opts.read_only,
               "scopes": scopes, "revisions": dict(opts.revision or [])}
    if context["actor"] == "owner":
        context["channel"] = "owner-cli"
    try:
        repo = opts.repo.expanduser().absolute() if opts.repo is not None else None
        if opts.action == "mcp":
            from .mcp import serve
            serve(repo, context, opts.read_only, opts.config)
            return 0
        if interactive and not _terminal():
            raise ValueError("review needs the decisions with --file or --json, or a terminal for interactive review")
        args = {} if interactive else read_arguments(opts)
        for name, value in flags.items():
            if args.setdefault(name, value) != value:
                raise ValueError(f"--{name.replace('_', '-')} differs from the JSON argument {name}")
        if opts.action in CONFIGURED - {"mcp"}:
            from .runtime import default_root
            args.setdefault("config", str(opts.config or default_root() / "claude-code" / "hooks.json"))
        report = intake(repo) if opts.action in INTAKE else None
        if interactive:
            result = interactive_review(repo, context)
        else:
            result = dispatch(opts.action, repo, context, args)
        if report is not None:
            result["inbox"] = report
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

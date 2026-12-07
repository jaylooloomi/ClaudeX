"""The Agents Neuron Hands CLI for the owner and for the agent inside Claude Code (decision F, 2026-12-08: no MCP server).

The full MCP server that this module used to launch is kept in branch archive/mcp-server-before-skill-only-2026-12-08.
"""
import argparse
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from . import __version__, inbox, schema
from .pool import SCOPE


COMMANDS = {
    "history": ("distill",),
    "repository": ("init", "connect", "health", "status", "sync", "sync-due", "remote-preview",
                   "remote-set", "revert-preview", "revert"),
    "pool": ("propose", "preview", "approve", "pending", "return", "reject", "import", "rebase",
             "authorize", "feedback", "feedback-list", "feedback-revert", "review-plan", "review", "settle",
             "disable", "undo", "confirm"),
    "search": ("search", "get", "index", "export", "reindex"),
    "restore": ("hosts", "restore-plan", "restore-apply", "adapter-plan", "adapter-apply", "distiller-login",
                "distiller-check"),
    "migrate": ("layout-migrate",),
    "runtime": ("runtime-plan", "runtime-apply"),
    "worker": ("hook-status", "distill-next", "distill-submit"),
    "owner": ("decide",),
    "approval": ("owner-plan", "owner-run", "hooks-mode"),
    "setup": ("install",),
}
# layout-migrate previews under --read-only; applying it with a digest needs write access.
READ_ONLY = {"search", "get", "index", "export", "status", "hosts", "layout-migrate", "runtime-plan", "hook-status"}
ACTIONS = {action: module for module, actions in COMMANDS.items() for action in actions}
# Design 4.5: with CLAUDECODE set (a process started by Claude Code), only these actions run.
UNGUARDED = {"search", "get", "index", "export", "status", "hosts", "health", "preview", "pending",
             "feedback-list", "remote-preview", "revert-preview", "restore-plan", "adapter-plan",
             "runtime-plan", "review-plan", "hook-status",
             # Owner decision E: the background push of commits already made. It takes no arguments and pushes
             # only to the remote the owner approved (remote-set stays guarded).
             "sync-due",
             # Owner decision E ("the user need not know PowerShell"): the agent syncs, settles, and turns back
             # changes when the owner asks in chat. Every write still passes the review gates and is recorded on the
             # agent-cli channel; deciding a gated candidate (approve, return, reject, review) stays the owner's, as do
             # remote, identity, setup and verifier changes.
             "sync", "settle", "revert", "disable", "undo",
             # Decision F (2026-12-08): with the MCP server gone, propose --file is the agent's one write command. It
             # takes the shape the MCP propose tool took (neuron_hands/schema.py), only in global and the allowlisted
             # project scopes, and passes the same review gates. import (a batch) stays the owner's terminal action.
             "propose",
             # 2026-12-07 trust levels: the agent records task outcomes. Feedback never approves or confirms, and
             # an agent-cli record never moves the level, only marks disputed (docs/pool.md#trust).
             "feedback",
             # Owner decision E: decide applies only the choices the owner typed in this session's prompt, which the
             # hook recorded; the agent passes the cards it showed, never a verdict.
             "decide",
             # The scheduled distiller's session (owner decision 2026-11-30): it only creates pending candidates on
             # the claude-code-hook channel, never approves, and runs as a Claude app scheduled task. distill-next
             # prints excerpts, so worker.dispatch refuses both inside an allowlisted project's folder.
             "distill-next", "distill-submit",
             # 2026-12-08 owner approvals: owner-plan only describes an owner-only action and stores it under a
             # four-letter code; owner-run runs it only after the owner typed 同意 CODE in this session's own
             # transcript (neuron_hands/approval.py, docs/pool.md#owner-approvals). The action itself stays guarded.
             "owner-plan", "owner-run"}
# Design 2.5: these run the inbox intake first, so new inbox candidates and inbox errors show.
INTAKE = {"pending", "review-plan", "review"}
RUNTIME = {"runtime-plan", "runtime-apply"}
FLAGS = {"digest": {"layout-migrate"}, "commit": RUNTIME, "checkout": RUNTIME, "root": RUNTIME,
         "plan_id": {"runtime-apply"}}
CHOICES = {"a": "approve", "r": "return", "j": "reject", "s": "skip"}
# These read the Claude Code hooks configuration (hooks.json), given with --config or the installed one.
CONFIGURED = {"hook-status", "distill-next", "distill-submit", "decide", "owner-plan", "owner-run", "hooks-mode"}
# These need no --repo: runtime and distiller actions have none, and the hooks actions read it from hooks.json.
REPOLESS = RUNTIME | {"hook-status", "distill-next", "distill-submit", "decide", "hosts", "distiller-login",
                      "distiller-check", "owner-plan", "owner-run", "hooks-mode", "install"}
# Per-action help (FU-01): purpose, JSON fields and the doc section, printed for `neuron_hands <action> --help`.
HELP = {
    "distill": "Read selected export files page by page so you can distill proposals from them.\n"
               "JSON: sources (absolute paths of UTF-8 .txt, .md or .json exports), optional source_index, offset, "
               "limit (characters, default 4000). Each page holds one source; merge the returned next into the "
               "next call.\nSee docs/usage.md#distill-exports",
    "init": "Create a new standalone memory repository in an empty folder.\nJSON: none.\n"
            "See docs/git.md#git-init",
    "connect": "Clone an existing private memory repository into a new folder.\n"
               "JSON: remote, branch (default main), private_confirmed: true, optional token_env (the NAME of an "
               "environment variable holding an HTTPS token, for example GithubSelfToken; never the token itself; "
               "https remotes only).\nSee docs/git.md#git-auth",
    "health": "Check the repository layout, entries and history.\nJSON: optional remote (true compares with the "
              "remote).\nSee docs/git.md#git-init",
    "status": "Show the local version, working tree and remote settings (with token_env, the variable's name and "
              "token_env_set, never its value).\nJSON: none.\nSee docs/git.md#git-sync",
    "sync": "Fetch and fast-forward or merge from the remote; push only when asked.\n"
            "JSON: optional push: true with expected_remote (the configured remote again).\n"
            "See docs/git.md#git-sync",
    "sync-due": "Push commits waiting for the background push (owner decision E) to the approved remote.\n"
                "JSON: none. A failure keeps the commits and the push-due marker with a code; a merge refusal waits "
                "for a manual sync.\nSee docs/pool.md#auto-push",
    "remote-preview": "Preview a remote destination change.\nJSON: remote, branch (default main), optional "
                      "token_env (a variable NAME, or null to clear it; left out, it is kept for the same remote).\n"
                      "See docs/git.md#git-sync and docs/git.md#git-auth",
    "remote-set": "Apply a reviewed remote change.\nJSON: remote, branch, token_env, expected_head and expected_old "
                  "from remote-preview, private_confirmed: true. token_env is an environment variable's NAME, or null "
                  "to clear it.\nSee docs/git.md#git-sync and docs/git.md#git-auth",
    "revert-preview": "Preview restoring memory content to an older commit.\nJSON: version (full commit SHA).\n"
                      "See docs/git.md#git-revert",
    "revert": "Apply a reviewed revert as a new commit.\nJSON: the revert-preview output (version, review, "
              "expected_head).\nSee docs/git.md#git-revert",
    "propose": "Submit a candidate entry; it applies at once unless it hits a review gate (sensitive, conflict, "
               "external), and then waits for the owner's decision. Inside Claude Code this is the agent's write "
               "command (agent-cli): global and the allowlisted project scopes only, no reviews field.\n"
               "JSON: event_id, entry {id, topic, type, scope, title, body, why, source_ref, applies, excludes, "
               "evidence, background, purpose and basis (required for a new id); optional status, domains, tags, links, "
               "code_ref, method, supersedes, derived_from, refs (project-context and progress need them), context "
               "(stack, language, os, project_kind, task_kind: lists of short labels), "
               "source_kind, source_url, source_version, license}, optional base, intent, ambiguous, reviews. "
               "Type method needs a method object with ten text fields.\nSee docs/pool.md#candidates",
    "preview": "Show a candidate's diff, base and current commit, and the digest to approve.\nJSON: event_id.\n"
               "See docs/pool.md#candidates",
    "approve": "Commit a reviewed candidate. Its base must equal HEAD: after a newer commit, rebase or use review.\n"
               "JSON: event_id, digest (from the latest preview).\nSee docs/pool.md#candidates",
    "pending": "List pending and returned candidates in the allowed scopes; takes the inbox first.\nJSON: none.\n"
               "See docs/pool.md#candidates",
    "return": "Return a candidate for revision.\nJSON: event_id, why.\nSee docs/pool.md#candidates",
    "reject": "Close a candidate.\nJSON: event_id, why.\nSee docs/pool.md#candidates",
    "import": "Submit a batch of distilled candidates; each applies at once unless it hits a review gate, as with "
              "propose.\nJSON: proposals (1-1000 objects in the propose format).\n"
              "See docs/pool.md#candidates",
    "rebase": "Move a candidate onto the current HEAD after reading the three-way diff.\n"
              "JSON: event_id, digest (from preview), optional entry (the revised full entry).\n"
              "See docs/pool.md#candidates",
    "authorize": "Let an independent verifier receipt promote one approved entry, or revoke that.\n"
                 "JSON: id, receipt_file (absolute path outside both repositories), optional repeat_threshold "
                 "(2-100); or id with revoke: true.\nSee docs/pool.md#live-correction",
    "feedback": "Record a task outcome for an approved entry version.\n"
                "JSON: event_id, id, version, context, outcome (pass, error, unknown, inapplicable), why, evidence, "
                "attributable. From your own terminal, two attributable passes with evidence from different contexts "
                "verify the entry and two such errors demote it; inside Claude Code (agent-cli) the record only "
                "marks the entry disputed (docs/pool.md#trust).\nSee docs/pool.md#feedback",
    "confirm": "Confirm a provisional or disputed entry as the owner's rule (confirmed is not verified by use).\n"
               "JSON: event_id, id, digest (from review-plan's provisional list), optional why.\n"
               "See docs/pool.md#trust",
    "feedback-list": "List feedback records in the allowed scopes.\nJSON: optional id.\n"
                     "See docs/pool.md#feedback",
    "feedback-revert": "Remove the effect of one feedback event in a new commit.\nJSON: event_id, why.\n"
                       "See docs/pool.md#feedback",
    "disable": "Turn one entry off in a new commit, at the owner's request; undo turns it back on.\n"
               "JSON: event_id, id, why.\nSee docs/pool.md#disable-undo",
    "undo": "Put one entry back as it was before a commit, in a new commit; undoing the commit that created an "
            "entry removes it, and an undo can itself be undone.\n"
            "JSON: commit (full SHA) or target_event (the event_id that made the commit), why.\n"
            "See docs/pool.md#disable-undo",
    "review-plan": "List pending candidates grouped for batch review, each with its review_digest.\nJSON: none.\n"
                   "See docs/pool.md#batch-review",
    "settle": "Run the review gates on open candidates proposed before them, or whose apply failed; each one "
              "applies or shows its gates.\nJSON: none.\nSee docs/pool.md#review-gates",
    "decide": "Apply the choices the owner typed in this session's latest prompt (第 1 筆核准, approve 2, 全部核准) "
              "to the gated cards shown, numbered from 1 in review-plan order (owner decision E).\n"
              "JSON: version (from review-plan), shown (the gated cards' event IDs in the order shown), and provisional (the provisional entry IDs shown, numbered after the cards, when the owner typed 確認 N). The agent "
              "gives no verdict or why; a choice older than choice_window (600 s) or already used is refused.\n"
              "See docs/pool.md#owner-choices",
    "owner-plan": "Describe one owner-only action for the owner's approval in chat and store it under a four-letter "
                  "code (2026-12-08).\nJSON: action (init, connect, remote-set, runtime-apply, adapter-apply, "
                  "restore-apply, authorize, feedback-revert, layout-migrate, reindex, hooks-mode, install), and args (the "
                  "action's JSON) or file (absolute path of the action's UTF-8 JSON file); --repo, --scope and "
                  "--config as the action takes them (put commit, plan_id, root, digest inside args, not as flags). "
                  "Prints code, summary and tell_owner: relay tell_owner to the owner word for word; never type the "
                  "approval yourself.\nSee docs/pool.md#owner-approvals",
    "owner-run": "Run the request owner-plan stored, once, after the owner typed 同意 CODE (or approve CODE) as the "
                 "latest message in this Claude Code session, within approval_window (600 s); refused if any file "
                 "it reads changed. Give the same --config as owner-plan.\nJSON: code.\nSee docs/pool.md#owner-approvals",
    "hooks-mode": "Switch the Claude Code capture between probe (check the hooks only) and capture.\n"
                  "JSON: mode (probe or capture); --config names hooks.json. Inside Claude Code, approve it with "
                  "owner-plan and owner-run.\nSee docs/pool.md#owner-approvals",
    "install": "Install or update Agents Neuron Hands from the plan `python install.py plan` wrote: runtime, memory pool, "
               "GitHub sync, Claude Code adapter, capture mode, the agent skills (agent-skills/) and the scheduled "
               "folder, "
               "stopping at the first failure.\nJSON: the install plan (use --file). Inside Claude Code it runs only "
               "through install.py run (owner-run) after the owner typed 同意 CODE.\n"
               "See docs/install.md#one-step-install",
    "review": "Apply batch decisions; asks card by card on a real console when no JSON is given.\n"
              "JSON: decisions [{event_id, decision (approve, return, reject, skip), digest, why}].\n"
              "See docs/pool.md#batch-review",
    "search": "Find entries for a task.\nJSON: query, optional task, limit (default 5), since, until, domains, "
              "min_trust (provisional, confirmed or verified; confirmed drops provisional and disputed entries), "
              "context (stack, language, os, project_kind, task_kind, project; leaves out entries declared for "
              "another context).\n"
              "See docs/usage.md#propose-review-read",
    "get": "Read one entry, or an older version of it.\nJSON: id, optional task, version (full commit SHA), context (marks not_applicable fields).\n"
           "See docs/usage.md#propose-review-read",
    "index": "Print a short Markdown index of the allowed scopes.\nJSON: optional limit, task, context.\n"
             "See docs/usage.md#propose-review-read",
    "export": "Print matching entries as Markdown.\nJSON: query, optional task, limit, since, until, domains, min_trust, context.\n"
              "See docs/usage.md#propose-review-read",
    "reindex": "Rebuild the search index.\nJSON: none.\nSee docs/usage.md#propose-review-read",
    "hosts": "List detected hosts, versions and capabilities.\nJSON: none.\nSee docs/restore.md#host-setup",
    "restore-plan": "Preview restoring skills and packages from a commit.\n"
                    "JSON: revision, destination, artifacts, host, host_version, optional state.\n"
                    "See docs/restore.md#restore-cli-example",
    "restore-apply": "Apply a reviewed restore plan.\nJSON: the restore-plan input plus plan_id.\n"
                     "See docs/restore.md#restore-cli-example",
    "adapter-plan": "Preview the Claude Code adapter: hooks, hooks.json, project guides, the agent command "
                    "permissions, and the removal of an older Agents Neuron Hands MCP registration.\n"
                    "JSON: host (claude-code), config (absolute path of settings.json), allowlist, optional state, "
                    "read_only, claude, root, distill_mode, code_version, claude_json, remove.\n"
                    "See docs/restore.md#host-setup and docs/restore.md#claude-code-setup",
    "adapter-apply": "Apply a reviewed adapter plan.\nJSON: the adapter-plan input plus plan_id.\n"
                     "See docs/restore.md#host-setup",
    "distiller-login": "Sign in the isolated claude -p distiller.\nJSON: optional claude, root.\n"
                       "See docs/restore.md#distiller",
    "distiller-check": "Check the isolated claude -p distiller once with synthetic data.\n"
                       "JSON: optional claude, root.\nSee docs/restore.md#distiller",
    "layout-migrate": "Preview, or with --digest apply, moving entries to the current folder layout.\n"
                      "JSON: optional digest (same as --digest).\nSee docs/git.md#layout-migrate",
    "runtime-plan": "Preview a runtime snapshot and virtual environment for a reviewed commit.\n"
                    "Flags or JSON: commit, optional checkout, root.\nSee docs/restore.md#runtime",
    "runtime-apply": "Apply a reviewed runtime plan.\nFlags or JSON: commit, plan_id, optional checkout, root.\n"
                     "See docs/restore.md#runtime",
    "hook-status": "Report the Claude Code capture state without any text.\nJSON: none; --config names hooks.json.\n"
                   "See docs/usage.md#runtime-status",
    "distill-next": "Give the scheduled distiller its next queued jobs.\nJSON: optional limit (default 3).\n"
                    "See docs/scheduled-distill.md#commands",
    "distill-submit": "Submit the scheduled distiller's JSON for a job.\nJSON: job, output.\n"
                      "See docs/scheduled-distill.md#commands",
}
# Options that take a value; a value is never read as the action when looking for help.
VALUED = {"--repo", "--scope", "--revision", "--json", "--file", "--digest", "--commit", "--checkout", "--root",
          "--plan-id", "--config"}


# Decision F: the agent's arguments for these are checked against neuron_hands/schema.py before the pool sees them.
AGENT_SHAPES = {"propose", "feedback"}


def agent_scopes(repo, scopes):
    """Decision F: an agent (agent-cli) reads and writes global and the allowlisted project scopes only, the scopes the
    adapter put in the pool's .git/claudex/config.json inbox_scopes, as the MCP server allowed its launch scopes."""
    from .repository import read_config
    try:
        allowed = {"global", *read_config(repo)["inbox_scopes"]}
    except (ValueError, OSError, TypeError, KeyError):
        allowed = {"global"}
    outside = [scope for scope in scopes if scope not in allowed]
    if outside:
        raise ValueError(f"scope {outside[0]} is not open to the agent: inside Claude Code only global and the "
                         "allowlisted project scopes are (the pool's inbox scopes; docs/pool.md#agent-scopes)")


def dispatch(action, repo, context, args):
    module = importlib.import_module("." + ACTIONS[action], __package__)
    return module.dispatch(action, repo, context, args)


def push_queued(result, repo):
    """Owner decision E: push the new commit now that the action has released the writer lock. A failure keeps the
    commit and the push-due marker for the worker or sync-due; only the status is shown. Actions without --repo
    (decide, distill-submit) push themselves through worker.push."""
    if isinstance(result, dict) and result.get("push") == "queued" and repo is not None:
        from .repository import push_due
        try:
            result["push"] = push_due(repo)["status"]
        except (ValueError, OSError, TypeError, KeyError):
            pass
    return result


def intake(repo):
    """Line 4's inbox procedure; it takes the writer lock per proposal, so callers hold no lock here."""
    report = inbox.ingest(repo)
    return {"intake": report, **inbox.list_errors(repo)}


def _say(text):
    sys.stdout.buffer.write((text.rstrip("\n") + "\n").encode("utf-8"))
    sys.stdout.flush()


def _complain(text):
    """An error line on stderr as UTF-8, like the JSON on stdout, so Chinese in a message (同意 CODE) survives a
    legacy console code page; a stream without a buffer (tests) takes the text."""
    sys.stderr.flush()
    buffer = getattr(sys.stderr, "buffer", None)
    if buffer is None:
        print(text, file=sys.stderr)
        return
    buffer.write((text + "\n").encode("utf-8"))
    buffer.flush()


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


def _not_utf8(opts):
    # The hint follows the source: a named file needs re-saving; a pipe usually carries the shell's encoding.
    if opts.file == "-":
        return ValueError("stdin is not UTF-8 (the pipe's encoding, as in Windows PowerShell, is UTF-16 or a "
                          "legacy code page); write the JSON to a UTF-8 file and pass it with --file PATH")
    return ValueError("the --file content is not UTF-8 (UTF-16 or a legacy code page?); save the file as UTF-8")


def read_arguments(opts):
    # FU-17, FU-58: say what is wrong with the input and how to pass it, never echoing the path or the text.
    try:
        if opts.file == "-":
            raw = sys.stdin.buffer.read().decode("utf-8-sig")
        elif opts.file:
            raw = Path(opts.file).read_bytes().decode("utf-8-sig")
        else:
            raw = opts.json if opts.json is not None else "{}"
    except FileNotFoundError:
        raise ValueError("the --file path was not found; check it, or use --file - to read stdin") from None
    except OSError:
        # A folder (PermissionError on Windows, IsADirectoryError elsewhere) or a file this user cannot read.
        raise ValueError("the --file path is a folder or cannot be read; pass a readable JSON file") from None
    except UnicodeDecodeError:
        raise _not_utf8(opts) from None
    if opts.file and "\0" in raw:
        # FU-59: UTF-16 without a BOM decodes as UTF-8 with a zero byte beside each ASCII character. JSON text never
        # holds a raw NUL, so give the encoding hint rather than a JSON position.
        raise _not_utf8(opts)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        where = f"(line {error.lineno}, column {error.colno})"
        if opts.file == "-":
            raise ValueError(f"stdin is not valid JSON {where}; check what the pipe writes, "
                             "or write the JSON to a UTF-8 file and pass it with --file PATH") from None
        if opts.file:
            raise ValueError(f"the --file content is not valid JSON {where}; fix the file at that spot") from None
        raise ValueError(f"the JSON input is not valid JSON {where}; "
                         "shells such as PowerShell may strip quotes from --json, so write it to a UTF-8 file "
                         "and pass it with --file") from None
    if not isinstance(data, dict):
        raise ValueError("arguments must be a JSON object")
    return data


FLAG_VALUES = {"digest": "DIGEST", "commit": "SHA", "checkout": "PATH", "root": "PATH", "plan_id": "ID"}


def _usage(action):
    """The usage line with only what this action accepts."""
    parts = ["[--json OBJECT | --file PATH]"]
    parts += [f"[--{name.replace('_', '-')} {FLAG_VALUES[name]}]" for name in FLAGS if action in FLAGS[name]]
    parts += ["[--config PATH]"] if action in CONFIGURED else []
    return " ".join(["neuron_hands [options]", action, *parts])


def _help_action(argv):
    """The action next to -h or --help, skipping option values; None leaves the global help to argparse."""
    action, asked, tokens = None, False, iter(argv)
    for token in tokens:
        if token in VALUED:
            next(tokens, None)
        elif token in {"-h", "--help"}:
            asked = True
        elif action is None and token in HELP:
            action = token
    return action if asked else None


class _Parser(argparse.ArgumentParser):
    def _print_message(self, message, file=None):
        # FU-01 (round two): global help and --version end lines with LF, like `<action> --help` and JSON output;
        # text-mode stdout would turn them into CRLF on Windows. Errors on stderr keep argparse's own writing.
        file = sys.stdout if file is None else file
        buffer = getattr(file, "buffer", None) if file is sys.stdout else None
        if not message or buffer is None:
            return super()._print_message(message, file)
        file.flush()
        buffer.write(message.encode("utf-8"))
        buffer.flush()


def main(argv=None):
    parser = _Parser(
        prog="neuron_hands", description="Operate on a user-owned memory repository.",
        epilog="Actions accept a JSON object. Use --file - to read it from stdin. "
               "Run `neuron_hands <action> --help` for an action's JSON fields. "
               "See docs/usage.md for the review and retrieval workflow.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    parser.add_argument("--repo", type=Path,
                        help="memory repo root (optional for hosts, runtime-*, distiller-*, distill-*, hook-status, "
                             "decide, owner-plan, owner-run, hooks-mode and install)")
    parser.add_argument("--scope", type=parse_scope, action="append",
                        help="repeat for each allowed scope; default: global")
    parser.add_argument("--revision", type=parse_revision, action="append", metavar="NAME=SHA",
                        help="owner-supplied current project commit for checking references")
    parser.add_argument("--read-only", action="store_true",
                        help="read the pool without writing proposals, owner changes or derived indexes")
    parser.add_argument("action", choices=sorted(ACTIONS))
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--json", metavar="OBJECT")
    inputs.add_argument("--file", metavar="PATH", help="UTF-8 JSON object or - for stdin")
    parser.add_argument("--digest", help="layout-migrate: apply the reviewed preview with this digest")
    parser.add_argument("--commit", help="runtime-plan/apply: the full reviewed Agents Neuron Hands commit SHA")
    parser.add_argument("--checkout", help="runtime-plan/apply: the Agents Neuron Hands checkout (default: this product)")
    parser.add_argument("--root", help="runtime-plan/apply: the install root "
                                       "(default: NEURON_HANDS_HOME, else %%USERPROFILE%%/.neuron-hands on Windows)")
    parser.add_argument("--plan-id", dest="plan_id", help="runtime-apply: the reviewed plan_id")
    parser.add_argument("--config", type=Path, help="hook-status, distill-next, distill-submit, decide, "
                                                    "owner-plan, owner-run, hooks-mode: the Claude Code hooks.json")
    argv = sys.argv[1:] if argv is None else list(argv)
    action = _help_action(argv)
    if action is not None:
        _say(f"usage: {_usage(action)}\n\n{HELP[action]}")
        return 0
    opts = parser.parse_args(argv)
    if opts.config is not None and opts.action not in CONFIGURED:
        parser.error(f"--config applies to {', '.join(sorted(CONFIGURED))} only")
    if opts.repo is None and opts.action not in REPOLESS:
        parser.error("the following arguments are required: --repo")
    if "CLAUDECODE" in os.environ and opts.action not in UNGUARDED:
        # Only stops processes that inherit CLAUDECODE; it is not a hard boundary (design 4.5, 7).
        # FU-33: presence, as in hook.py and the docs, so an empty value is guarded too. import has an in-session
        # route (propose, one candidate at a time), so its refusal names it. One line, no usage block.
        from .approval import APPROVABLE
        other = ("; inside a Claude Code session, run propose --file once per candidate, or write the candidate to "
                 "the memory repository's inbox/ (docs/pool.md)") if opts.action == "import" else (
            "; inside a Claude Code session, show the gated cards, let the owner type the choice (approve 1) "
            "and run decide (docs/pool.md#owner-choices)") if opts.action in {"approve", "return", "reject",
                                                                            "review", "confirm"} else (
            "; inside a Claude Code session, run owner-plan, relay its summary, and after the owner types "
            "同意 CODE run owner-run (docs/pool.md#owner-approvals)") if opts.action in APPROVABLE else ""
        _complain(f"neuron_hands: error: {opts.action} is refused inside Claude Code (CLAUDECODE is set); "
                  f"run it from your own terminal{other}")
        return 2
    if opts.read_only and opts.action not in READ_ONLY:
        parser.error("this action requires write access")
    flags = {name: getattr(opts, name) for name in FLAGS if getattr(opts, name) is not None}
    for name in flags:
        if opts.action not in FLAGS[name]:
            parser.error(f"--{name.replace('_', '-')} applies to {', '.join(sorted(FLAGS[name]))} only")
    interactive = opts.action == "review" and opts.file is None and opts.json is None
    scopes = list(dict.fromkeys(opts.scope or ["global"]))
    context = {"actor": "owner", "read_only": opts.read_only, "scopes": scopes, "revisions": dict(opts.revision or [])}
    # Owner decision E: inside Claude Code the agent runs the CLI for the owner; its writes say so.
    context["channel"] = "agent-cli" if "CLAUDECODE" in os.environ else "owner-cli"
    try:
        repo = opts.repo.expanduser().absolute() if opts.repo is not None else None
        if context["channel"] == "agent-cli" and repo is not None and opts.action not in {"owner-plan", "owner-run"}:
            agent_scopes(repo, scopes)
        if interactive and not _terminal():
            raise ValueError("review needs the decisions with --file or --json, or a terminal for interactive review")
        args = {} if interactive else read_arguments(opts)
        for name, value in flags.items():
            if args.setdefault(name, value) != value:
                raise ValueError(f"--{name.replace('_', '-')} differs from the JSON argument {name}")
        if context["channel"] == "agent-cli" and opts.action in AGENT_SHAPES:
            # Decision F: the agent's propose and feedback take the shapes the MCP tools took (neuron_hands/schema.py).
            schema.validate_args(args, schema.ACTIONS[opts.action])
        if opts.action in CONFIGURED:
            if opts.config is not None and not opts.config.is_file():
                # FU-43: a given --config that is missing is a wrong path, not a missing installation.
                raise ValueError("the --config path does not exist or is not a file; check it, or omit --config "
                                 "to use the installed hooks.json")
            from .runtime import default_root
            args.setdefault("config", str(opts.config or default_root() / "claude-code" / "hooks.json"))
        report = intake(repo) if opts.action in INTAKE else None
        if interactive:
            result = interactive_review(repo, context)
        else:
            result = dispatch(opts.action, repo, context, args)
        if report is not None:
            result["inbox"] = report
        push_queued(result, repo)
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
        _complain(f"neuron_hands: {error}")
        return 1

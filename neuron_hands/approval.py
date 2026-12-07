"""Owner approvals typed in chat for owner-only actions (2026-12-08).

The owner never pastes PowerShell. Inside Claude Code an owner-only action (not in cli.UNGUARDED) runs in two steps,
both of which the agent may start:

  owner-plan  takes the action name and its exact arguments (or the --file JSON), checks the action is in APPROVABLE,
              computes a digest over the action, its arguments, --repo/--scope/--config and the bytes of every file
              it reads (the --file JSON, a receipt_file, hooks.json for hooks-mode), stores the request under a
              four-letter code derived from that digest and a fresh nonce, and returns the code with a one-line
              Traditional Chinese summary the agent relays to the owner.
  owner-run   takes the code. It runs the action only when the latest prompt a person typed in this session's own
              transcript (<CLAUDE_CONFIG_DIR or ~/.claude>/projects/*/<session id>.jsonl) is exactly the approval
              of that code (同意 K7QM, approve K7QM), typed after the plan was made and within approval_window
              seconds (default 600), the plan is unused, and the digest still matches the files. When the
              UserPromptSubmit hook is installed it also records the approval (owner-approvals/ledger-*.json); a
              ledger record for this session must agree with the transcript. The action then runs in-process as
              the owner CLI would, on the owner-prompt channel, and an audit line is appended to
              owner-approvals/audit.jsonl.

The transcript alone suffices so a new computer, where runtime-apply, connect, init and adapter-apply run before any
hook exists, can approve in chat. A record counts as typed by a person only by distill.human (origin.kind or
turnOrigin "human"; a print or SDK run only with headless_human): tool results, hook-injected, meta and system
records, assistant text and anything quoted in a longer prompt never approve.

Like owner decision E this makes a forged approval evident, not impossible: the agent can read and write the state
folder and the transcript file (docs/m1-design.md 4.5, 7; docs/pool.md#owner-approvals).
"""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import time

from . import distill, hook, pool, session

WINDOW = 600
RETENTION = 86400
# Owner-only actions the owner may approve in chat. Left out on purpose: approve, return, reject, review and confirm
# (decide applies the owner's typed card choices), propose (the agent runs propose --file itself, or uses the
# inbox), rebase (part of card review), distiller-login (an interactive claude session the owner signs in to) and
# distiller-check (a paid claude -p call best started by the owner).
APPROVABLE = ("init", "connect", "remote-set", "runtime-apply", "adapter-apply", "restore-apply", "authorize",
              "feedback-revert", "layout-migrate", "reindex", "hooks-mode",
              # 2026-12-08 one-approval install (neuron_hands/setup.py, install.py): the whole install or update the
              # install plan JSON lists, approved once.
              "install")
# Actions that apply a plan: owner-plan runs the matching preview so the summary names what will be written and a
# stale plan_id is refused before the owner is asked.
PLANS = {"runtime-apply": "runtime-plan", "adapter-apply": "adapter-plan", "restore-apply": "restore-plan"}
MODES = {"probe": "只檢查掛鉤是否正常運作，不擷取對話內容",
         "capture": "開始把允許清單內專案的對話整理成待審的記憶候選"}
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{7,127}")
TAG_BLOCK = re.compile(r"<([a-z][a-z0-9_-]{0,63})(?:\s[^>]*)?>.*</\1>", re.S)


def _key(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f"{path.name}.{os.urandom(3).hex()}.tmp")
    temp.write_text(_canonical(data) + "\n", encoding="utf-8")
    os.replace(temp, path)


def _config(path):
    """hooks.json as a dict when it exists and parses, else {} (a new computer has none yet)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _root(config, env):
    """owner-approvals/ under hooks.json's state_dir, else <Agents Neuron Hands root>/hooks, the folder the hooks use."""
    from .runtime import default_root
    state = config.get("state_dir") if isinstance(config.get("state_dir"), str) else None
    return Path(state or default_root(env) / "hooks") / "owner-approvals"


def window(config):
    value = config.get("approval_window", WINDOW)
    pool.require(type(value) is int and 30 <= value <= 86400, "approval_window must be 30-86400 seconds")
    return value


def code_for(digest, nonce):
    """Four letters from APPROVAL_ALPHABET, derived from the digest and a nonce, so the code names one request."""
    value = int(_sha(f"{nonce}:{digest}".encode("ascii")), 16)
    letters = []
    for _ in range(hook.APPROVAL_LENGTH):
        value, rest = divmod(value, len(hook.APPROVAL_ALPHABET))
        letters.append(hook.APPROVAL_ALPHABET[rest])
    return "".join(letters)


def _code(value):
    pool.require(isinstance(value, str) and len(value) == hook.APPROVAL_LENGTH
                 and all(c in hook.APPROVAL_ALPHABET for c in value.upper()),
                 f"give code: the {hook.APPROVAL_LENGTH}-letter code owner-plan printed")
    return value.upper()


# --- locating this session's transcript -------------------------------------------------------------------------

def claude_dir(env):
    """Claude Code's folder: CLAUDE_CONFIG_DIR when set to an absolute path, else ~/.claude (USERPROFILE or HOME)."""
    folder = env.get("CLAUDE_CONFIG_DIR")
    if isinstance(folder, str) and folder and os.path.isabs(folder):
        return Path(folder)
    home = env.get("USERPROFILE") or env.get("HOME")
    return (Path(home) if home else Path.home()) / ".claude"


def transcript(env, sid):
    """<claude dir>/projects/<encoded folder>/<session id>.jsonl, the only regular file of that name; None when it
    is missing or ambiguous."""
    if not (isinstance(sid, str) and SESSION_ID.fullmatch(sid)):
        return None
    projects = claude_dir(env) / "projects"
    try:
        found = [p for p in projects.glob(f"*/{sid}.jsonl") if p.is_file() and not p.is_symlink()]
    except OSError:
        return None
    return found[0] if len(found) == 1 else None


def _where(env, **sources):
    sid = session.current_id(env, **sources)
    path = transcript(env, sid) if sid else None
    return sid, path


def _terminal_hint(request):
    parts = ["neuron-hands"]
    if request.get("repo"):
        parts += ["--repo", f'"{request["repo"]}"']
    for scope in request.get("scopes") or []:
        if scope != "global" or len(request["scopes"]) > 1:
            parts += ["--scope", scope]
    parts.append(request["action"])
    if request.get("file"):
        parts += ["--file", f'"{request["file"]}"']
    elif request.get("args"):
        parts += ["--json", "'" + _canonical(request["args"]) + "'"]
    return " ".join(parts)


def _no_transcript(request):
    return ("找不到這個 Claude Code 對話的紀錄檔，無法確認是擁有者本人在對話裡同意，所以不執行。"
            "this Claude Code session's transcript cannot be found (CLAUDE_CODE_SESSION_ID and "
            "~/.claude/projects/*/<session>.jsonl), so the owner's chat approval cannot be checked; the owner can "
            "run it in a terminal instead: " + _terminal_hint(request))


def _stamp(record):
    text = record.get("timestamp")
    if not isinstance(text, str):
        return None
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment.timestamp() if moment.tzinfo else None


def _typed_text(record):
    """The prompt's own words: text blocks, without whole blocks Claude Code attaches in tags (an opened file)."""
    blocks = [t.strip() for t in distill._texts(record)]
    return "\n".join(t for t in blocks if t and not TAG_BLOCK.fullmatch(t))


def latest_prompt(path, sid, headless):
    """The newest prompt a person typed in this session's transcript, or None."""
    try:
        records = distill.read_window(path)["records"]
    except (OSError, ValueError):
        return None
    for record in reversed(records):
        if (record["type"] == "user" and record.get("promptId") and distill._texts(record)
                and record.get("sessionId") in (None, sid) and distill.human(record, headless)):
            return record
    return None


# --- describing a request ---------------------------------------------------------------------------------------

def _safe_url(url):
    return re.sub(r"//[^/@\s]+@", "//***@", url) if isinstance(url, str) else "?"


def _token(args):
    name = args.get("token_env")
    return f"，用環境變數 {name} 裡的 token 登入（只記名稱，不記 token）" if isinstance(name, str) and name else ""


def _items(plan):
    rows = [row for row in plan.get("items", []) if isinstance(row, dict) and row.get("status") != "satisfied"]
    names = [str(row.get("destination") or row.get("id") or "?") for row in rows]
    shown = "、".join(names[:4]) + (f" 等 {len(names)} 項" if len(names) > 4 else "")
    return f"會寫入或更新：{shown}" if names else "沒有要改的檔案（已是最新）"


def summary(action, args, repo, extra):
    """One plain Traditional Chinese line saying what will change."""
    where = f"記憶庫 {repo}" if repo else "記憶庫"
    if action == "init":
        return f"在 {repo} 建立一個新的空白記憶庫。"
    if action == "connect":
        return (f"把私有記憶庫 {_safe_url(args.get('remote'))}（分支 {args.get('branch', 'main')}）下載到 "
                f"{repo}{_token(args)}。")
    if action == "remote-set":
        token = _token(args) if args.get("token_env") else "，不使用環境變數 token" if "token_env" in args else ""
        return (f"把{where}的遠端改成 {_safe_url(args.get('remote'))}（分支 {args.get('branch', 'main')}）{token}；"
                "之後的自動推送都會推到這裡。")
    if action == "runtime-apply":
        return (f"把 Agents Neuron Hands 執行環境（版本 {str(args.get('commit'))[:12]}）安裝到 "
                f"{args.get('root') or '預設位置 ~/.neuron-hands'}；{extra}。")
    if action == "adapter-apply":
        return f"套用 {args.get('host')} 的 Agents Neuron Hands 連接設定；{extra}。"
    if action == "restore-apply":
        return f"從{where}的版本 {str(args.get('revision'))[:12]} 還原技能與套件到 {args.get('destination')}；{extra}。"
    if action == "authorize":
        if args.get("revoke") is True:
            return f"撤銷條目 {args.get('id')} 的驗證收據授權（{where}，新增一個 commit）。"
        return (f"用驗證收據 {Path(str(args.get('receipt_file'))).name} 允許條目 {args.get('id')} 升為「已驗證」"
                f"（{where}，新增一個 commit）。")
    if action == "feedback-revert":
        return f"撤銷回饋紀錄 {args.get('event_id')} 的效果（{where}，新增一個 commit）。"
    if action == "layout-migrate":
        return f"把{where}的條目搬到目前的資料夾結構（依預覽 {str(args.get('digest'))[:12]}，新增一個 commit）。"
    if action == "reindex":
        return f"重建{where}的搜尋索引（不改記憶內容）。"
    if action == "install":
        from .setup import describe
        return describe(args)
    if action == "hooks-mode":
        return (f"把 Claude Code 擷取設定 {args.get('config')} 的模式從 {extra} 改成 {args.get('mode')}"
                f"（{MODES.get(args.get('mode'), '')}）。")
    raise ValueError(f"{action} cannot be approved in chat")


def _refusal(action):
    if action in {"approve", "return", "reject", "review", "confirm", "rebase"}:
        return (f"{action} is not approved this way: show the gated cards, let the owner type the choice "
                "(第 1 筆核准) and run decide (docs/pool.md#owner-choices)")
    if action == "propose":
        return "propose is not approved this way: run propose --file yourself (agent-cli), or use the inbox"
    return (f"{action} cannot be approved in chat; approvable actions: {', '.join(APPROVABLE)} "
            "(docs/pool.md#owner-approvals)")


def _read_file(path):
    pool.require(isinstance(path, str) and os.path.isabs(path), "file must be an absolute path to a UTF-8 JSON file")
    try:
        data = Path(path).read_bytes()
    except OSError:
        raise ValueError("the file was not found or cannot be read; check the path") from None
    return data


def _arguments(data):
    try:
        args = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise ValueError("the file is not UTF-8 JSON; save it as UTF-8 JSON") from None
    pool.require(isinstance(args, dict), "the file must hold a JSON object")
    return args


def _files(request):
    """Every file the action reads, as absolute path -> sha256 of its bytes (None while it is missing)."""
    paths = [request.get("file")]
    args = request["args"]
    if request["action"] == "authorize" and args.get("revoke") is not True:
        paths.append(args.get("receipt_file"))
    if request["action"] == "hooks-mode":
        paths.append(args.get("config"))
    out = {}
    for path in paths:
        if isinstance(path, str) and path:
            try:
                out[path] = _sha(Path(path).read_bytes())
            except OSError:
                out[path] = None
    return out


def digest(request):
    return _sha(_canonical({key: request.get(key) for key in
                            ("action", "args", "repo", "scopes", "revisions", "file", "files", "summary",
                             "session", "at")}).encode("utf-8"))


def _context(request):
    # Owner decision E: the owner's own words in a prompt approve; owner-prompt is an owner channel (pool.py).
    return {"actor": "owner", "read_only": False, "scopes": request["scopes"], "revisions": request["revisions"],
            "channel": "owner-prompt"}


def _check(request):
    """Refuse what the action itself would refuse early, and give the summary's extra part."""
    from . import cli
    action, args = request["action"], request["args"]
    pool.require(request["repo"] is not None or action in cli.REPOLESS, f"{action} needs --repo")
    if action == "install":
        from .setup import check
        pool.require(request.get("file"), "install is approved only with the plan file install.py plan wrote")
        check(args)
        return None
    if action == "layout-migrate":
        pool.require(isinstance(args.get("digest"), str) and args["digest"],
                     "layout-migrate is approved only with the digest from its preview")
    if action == "hooks-mode":
        pool.require(args.get("mode") in MODES, "mode must be probe or capture")
        pool.require(isinstance(args.get("config"), str) and Path(args["config"]).is_file(),
                     "hooks.json not found; install the Claude Code hooks first (adapter-apply)")
        current = hook._config(args["config"])  # raises on a missing or invalid hooks.json
        return current["mode"]
    if action in PLANS:
        pool.require(isinstance(args.get("plan_id"), str) and args["plan_id"], f"{action} needs the plan_id it applies")
        preview = cli.dispatch(PLANS[action], request["repo"], dict(_context(request), read_only=True),
                               {k: v for k, v in args.items() if k != "plan_id"})
        pool.require(preview.get("plan_id") == args["plan_id"],
                     f"the {PLANS[action]} changed since it was reviewed; run {PLANS[action]} again and plan again")
        return _items(preview)
    return None


def plan(args, repo, context, env=None, now=None, nonce=None, **sources):
    """owner-plan: store one owner-only request under a code and say what it will change."""
    env = os.environ if env is None else env
    pool.require(set(args) <= {"action", "args", "file", "config"},
                 "owner-plan takes action, and args or file (the action's JSON) only")
    action = args.get("action")
    pool.require(isinstance(action, str) and action in APPROVABLE, _refusal(action))
    pool.require(not ("args" in args and "file" in args), "give args or file, not both")
    config_path = args.get("config")
    request = {"v": 1, "action": action, "repo": str(repo) if repo is not None else None,
               "scopes": list(context.get("scopes") or ["global"]), "revisions": dict(context.get("revisions") or {}),
               "file": args.get("file"), "config": config_path}
    if "file" in args:
        request["args"] = _arguments(_read_file(args["file"]))
    else:
        pool.require(isinstance(args.get("args", {}), dict), "args must be a JSON object")
        request["args"] = dict(args.get("args", {}))
    if action == "hooks-mode":
        pool.require(request["args"].get("config", config_path) == config_path,
                     "hooks-mode changes the hooks.json given with --config")
        request["args"]["config"] = config_path
    config = _config(config_path) if config_path else {}
    limit = window(config)
    sid, path = _where(env, **sources)
    pool.require(path is not None, _no_transcript(request))
    extra = _check(request)
    request["files"] = _files(request)
    pool.require(all(value is not None for value in request["files"].values()), "a file the action reads is missing")
    request["summary"] = summary(action, request["args"], request["repo"], extra)
    request["session"] = _key(sid)
    now = time.time() if now is None else now
    request["at"] = now
    # The digest covers what the owner is asked (summary), when and in which session, so the code names them too.
    request["digest"] = digest(request)
    root = _root(config, env)
    _prune(root, now)
    for attempt in range(64):
        request["nonce"] = nonce if nonce is not None else os.urandom(8).hex()
        code = code_for(request["digest"], request["nonce"])
        target = root / "pending" / f"{code}.json"
        if not target.exists():
            break
        pool.require(nonce is None, "the code is already pending; try again")
    else:
        raise ValueError("no free code; try again later")
    _write(target, request)
    return {"code": code, "action": action, "summary": request["summary"], "owner_types": f"同意 {code}",
            "expires_in": limit, "digest": request["digest"][:12],
            "tell_owner": f"{request['summary']} 如果同意，請在對話框輸入：同意 {code}（{limit // 60} 分鐘內有效）"}


def _prune(root, now):
    for folder in (root / "pending", root / "used"):
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for name in names:
            path = folder / name
            try:
                if path.is_file() and os.path.getmtime(path) < now - RETENTION:
                    path.unlink()
            except OSError:
                continue


def _ledger(root, sid, prompt, code):
    """The hook's record of the approval when the hook is installed: absent, or it must name this prompt and code."""
    path = root / f"ledger-{_key(sid)}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return "absent"
    except (OSError, ValueError):
        raise ValueError("the hook's approval record cannot be read; ask the owner to type the approval again")
    pool.require(isinstance(data, dict) and data.get("prompt") == prompt.get("promptId") and data.get("code") == code,
                 "the hook's approval record disagrees with the transcript; ask the owner to type the approval again")
    return "matched"


def run(args, repo=None, env=None, now=None, **sources):
    """owner-run: run the stored request only after the owner typed its approval in this session."""
    from . import cli
    env = os.environ if env is None else env
    pool.require(set(args) <= {"code", "config"}, "owner-run takes code only")
    code = _code(args.get("code"))
    config = _config(args["config"]) if args.get("config") else {}
    limit = window(config)
    root = _root(config, env)
    pending = root / "pending" / f"{code}.json"
    try:
        request = json.loads(pending.read_text(encoding="utf-8"))
    except FileNotFoundError:
        used = (root / "used" / f"{code}.json").exists()
        raise ValueError(f"approval {code} was already used; plan again and ask the owner" if used else
                         f"no pending request has code {code}; run owner-plan first") from None
    except (OSError, ValueError):
        raise ValueError("the pending request cannot be read; plan again") from None
    pool.require(isinstance(request, dict) and request.get("v") == 1 and request.get("action") in APPROVABLE
                 and isinstance(request.get("args"), dict) and isinstance(request.get("at"), (int, float)),
                 "the pending request is malformed; plan again")
    if repo is not None:
        pool.require(request["repo"] is not None and os.path.normcase(os.path.realpath(repo))
                     == os.path.normcase(os.path.realpath(request["repo"])), "--repo differs from the planned request")
    now = time.time() if now is None else now
    pool.require(0 <= now - request["at"] <= limit,
                 f"approval {code} expired (over {limit} seconds); plan again and ask the owner")
    pool.require(code_for(request.get("digest", ""), request.get("nonce", "")) == code
                 and digest(request) == request.get("digest"), "the pending request was changed; plan again")
    pool.require(_files(request) == request["files"],
                 "a file the action reads changed after the owner was asked; plan again and ask the owner")
    sid, path = _where(env, **sources)
    pool.require(path is not None, _no_transcript(request))
    pool.require(_key(sid) == request.get("session"),
                 "the request was planned in another Claude Code session; plan again in this one")
    prompt = latest_prompt(path, sid, config.get("headless_human") is True)
    pool.require(prompt is not None and hook.approval_code(_typed_text(prompt)) == code,
                 f"the owner's latest message is not 同意 {code}; relay the summary and ask the owner to type it")
    typed = _stamp(prompt)
    pool.require(typed is not None and request["at"] < typed <= now + 5 and now - typed <= limit,
                 f"同意 {code} must be typed after the request was planned and within {limit} seconds")
    ledger = _ledger(root, sid, prompt, code)
    # Used once: moving the request out of pending/ is the claim; a second run finds nothing to run.
    claimed = root / "used" / f"{code}.json"
    claimed.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(pending, claimed)
    except FileNotFoundError:
        raise ValueError(f"approval {code} was already used; plan again and ask the owner") from None
    audit = {"at": now, "code": code, "action": request["action"], "digest": request["digest"],
             "prompt": prompt.get("promptId"), "session": request["session"], "ledger": ledger}
    repo_path = Path(request["repo"]) if request["repo"] else None
    try:
        result = cli.dispatch(request["action"], repo_path, _context(request), dict(request["args"]))
        result = cli.push_queued(result, repo_path)
        status = "ok" if not (isinstance(result, dict) and result.get("ok") is False) else "failed"
    except Exception as exc:
        _audit(root, dict(audit, status="error", error=type(exc).__name__))
        raise
    _audit(root, dict(audit, status=status))
    return {"code": code, "action": request["action"], "summary": request["summary"],
            "approved_by": {"prompt": _key(str(prompt.get("promptId"))), "ledger": ledger},
            "ok": status == "ok", "result": result}


def _audit(root, row):
    root.mkdir(parents=True, exist_ok=True)
    with open(root / "audit.jsonl", "a", encoding="utf-8") as stream:
        stream.write(_canonical(row) + "\n")


def hooks_mode(args):
    """Set hooks.json mode to probe or capture, keeping every other field; hooks.json is written as adapter-apply
    writes it (sorted keys, two-space indent)."""
    pool.require(set(args) <= {"config", "mode"} and args.get("mode") in MODES,
                 "hooks-mode takes mode: probe or capture")
    path = Path(args["config"])
    pool.require(path.is_file(), "hooks.json not found; install the Claude Code hooks first (adapter-apply)")
    current = hook._config(str(path))
    before = current["mode"]
    if before == args["mode"]:
        return {"config": str(path), "mode": before, "before": before, "changed": False}
    data = dict(current, mode=args["mode"])
    temp = path.with_name(f"{path.name}.{os.urandom(3).hex()}.tmp")
    temp.write_bytes((json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    os.replace(temp, path)
    return {"config": str(path), "mode": args["mode"], "before": before, "changed": True}


def dispatch(action, repo, context, args):
    if action == "owner-plan":
        return plan(args, repo, context)
    if action == "owner-run":
        return run(args, repo)
    if action == "hooks-mode":
        pool.require(context.get("actor") == "owner", "hooks-mode requires the owner")
        return hooks_mode(args)
    raise ValueError("unknown approval action")

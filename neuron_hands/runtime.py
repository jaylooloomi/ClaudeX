"""Runtime install from a reviewed commit: product snapshot, dedicated venv and neuron_hands.pth (design 4.1)."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import tempfile

from . import repository
from .layout import reserved_name
from .session import within

COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
NAME = re.compile(r'[^\x00-\x1f<>:"\\|?*]*[^\x00-\x1f<>:"\\|?* .]\Z')
ORIGIN = "_origin.json"
RECEIPT = "neuron-hands-runtime.json"
PROBE = "import neuron_hands,sys;sys.stdout.buffer.write(neuron_hands.__file__.encode())"
READY = ("ready", "upgrade", "satisfied")
DIFFERS = "the archive differs from git ls-tree -r; check export-ignore and export-subst attributes"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _json(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _read(path):
    return path.read_bytes() if path.is_file() else None


def _write(path, data):
    """Atomic replace through a temporary file in the same folder."""
    fd, temp = tempfile.mkstemp(prefix=".neuron-hands-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def _restore(path, data):
    if data is None:
        path.unlink(missing_ok=True)
    else:
        _write(path, data)


def _env():
    # A venv launcher hands its path to the interpreter through this variable; the children pick their own.
    return {k: v for k, v in os.environ.items() if k != "__PYVENV_LAUNCHER__"}


def default_root(env=None):
    """The Agents Neuron Hands root: NEURON_HANDS_HOME on every OS when set; otherwise %USERPROFILE%/.neuron-hands on Windows, which MSIX
    apps such as Claude Desktop do not redirect for the processes they start (they do %LOCALAPPDATA%), and
    XDG_STATE_HOME/neuron-hands or ~/.local/state/neuron-hands elsewhere (design 4.1)."""
    env = os.environ if env is None else env
    if env.get("NEURON_HANDS_HOME"):
        root = Path(env["NEURON_HANDS_HOME"])
        require(root.is_absolute(), "set NEURON_HANDS_HOME to an absolute folder")
        return root
    if os.name == "nt":
        root = (Path(env["USERPROFILE"]) if env.get("USERPROFILE") else Path.home()) / ".neuron-hands"
        require(root.is_absolute(), "set USERPROFILE to an absolute folder")
        return root
    base = env.get("XDG_STATE_HOME")
    root = Path(base) if base else Path.home() / ".local" / "state"
    require(root.is_absolute(), "set XDG_STATE_HOME to an absolute folder")
    return root / "neuron-hands"


def root_warnings(root, env=None):
    """Design 4.1: refuse a root inside %LOCALAPPDATA%/Packages, the MSIX apps' own redirected folders. On Windows
    any other root under %LOCALAPPDATA% gets a warning: Claude Desktop's Code tab, its hooks and its Bash tools
    would see another folder there than the owner's terminal does."""
    env = os.environ if env is None else env
    local = env.get("LOCALAPPDATA")
    if not local or not os.path.isabs(local):
        return []
    require(not within(root, Path(local) / "Packages"),
            "keep the Agents Neuron Hands root out of %LOCALAPPDATA%/Packages, which MSIX apps such as Claude Desktop virtualize")
    if os.name == "nt" and within(root, local):
        return [f"the root {root} is under %LOCALAPPDATA% and may be virtualized for MSIX apps such as Claude Desktop;"
                " prefer %USERPROFILE%/.neuron-hands or set NEURON_HANDS_HOME"]
    return []


def product_roots(product=None):
    """The running product, plus the checkout that neuron_hands/_origin.json records when it is a runtime snapshot.
    Checks that keep state, targets and memory out of the product cover every returned folder (design 4.1)."""
    product = Path(repository.PRODUCT if product is None else product).resolve()
    origin = product / "neuron_hands" / ORIGIN
    if not origin.exists() and not origin.is_symlink():
        return [product]
    try:
        data = None if origin.is_symlink() else json.loads(origin.read_bytes())
    except (OSError, ValueError):
        data = None
    require(isinstance(data, dict) and set(data) == {"checkout", "commit"} and isinstance(data["checkout"], str)
            and os.path.isabs(data["checkout"]) and data["commit"] == product.name,
            "invalid product origin in neuron_hands/" + ORIGIN + "; reinstall the runtime")
    return [product, Path(data["checkout"]).resolve()]


def _folder(value, name):
    require(isinstance(value, (str, Path)) and Path(value).is_absolute() and ".." not in Path(value).parts,
            f"give the {name} as an absolute folder")
    return Path(value).resolve()


def _places(args, repo):
    """The checkout and the install root; the root stays apart from the product, checkout and memory, outside Git."""
    checkout = _folder(args.get("checkout", repository.PRODUCT), "checkout")
    root = _folder(args["root"], "root") if "root" in args else default_root()
    guarded = [(checkout, "the checkout"), *((place, "the running Agents Neuron Hands product") for place in product_roots()),
               *([(repo, "the memory repository")] if repo is not None else [])]
    for place, name in guarded:
        # FU-65: name the place and how they collide, never either path.
        how = "is inside" if within(root, place) else "contains" if within(place, root) else None
        require(how is None, f"keep the runtime root apart from the product, the checkout and the memory repository: "
                             f"the root {how} {name}; choose another --root")
    require(not any((place / ".git").exists() for place in (root, *root.parents)), "keep the runtime root outside Git")
    root_warnings(root)
    return checkout, root


def _layout(root, commit):
    runtime = root / "runtime"
    purelib = sysconfig.get_path("purelib", "venv", vars={"base": str(runtime), "platbase": str(runtime)})
    python = runtime / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return root / "product" / commit, runtime, python, Path(purelib) / "neuron_hands.pth"


def _portable(path):
    return all(NAME.match(part) and not reserved_name(part.split(".")[0]) for part in path.split("/"))


def _tree(checkout, commit):
    """{path: (mode, blob ID)} from git ls-tree -r: regular files with names Windows can hold."""
    files = {}
    for record in repository.git_bytes(checkout, "--no-replace-objects", "ls-tree", "-r", "-z", "--full-tree",
                                       commit).split(b"\0"):
        if record:
            meta, name = record.split(b"\t", 1)
            mode, kind, oid = meta.decode("ascii").split()
            path = name.decode("utf-8")
            require(mode in ("100644", "100755") and kind == "blob", "the reviewed commit may hold regular files only")
            require(_portable(path), "the reviewed commit has a path Windows cannot hold: " + path)
            files[path] = (mode, oid)
    return files


def _blob_id(data, oid):
    """Git's blob ID for data, in the repository's hash (SHA-1 or SHA-256 by ID length)."""
    return hashlib.new("sha1" if len(oid) == 40 else "sha256", b"blob %d\0" % len(data) + data).hexdigest()


def _verify(folder, files, origin):
    """Per-file sha256 when folder holds exactly the commit's files plus neuron_hands/_origin.json, else None.
    Python writes __pycache__ folders on import; they are not part of the snapshot."""
    found = {}
    for top, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            path = Path(top, name)
            found[path.relative_to(folder).as_posix()] = None if path.is_symlink() else path.read_bytes()
    if found.pop("neuron_hands/" + ORIGIN, None) != origin or found.keys() != files.keys():
        return None
    if any(data is None or _blob_id(data, files[path][1]) != files[path][1] for path, data in found.items()):
        return None
    return {path: _digest(data) for path, data in found.items()}


def _extract(data, staging, files):
    """Write the archive's regular files; a member outside git ls-tree -r or with other bytes is refused."""
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            if member.isdir():
                continue
            require(member.isfile() and member.name in files, DIFFERS)
            blob = archive.extractfile(member).read()
            mode, oid = files[member.name]
            require(_blob_id(blob, oid) == oid, DIFFERS)
            target = staging.joinpath(*member.name.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob)
            if mode == "100755":
                target.chmod(0o755)


def _snapshot(checkout, commit, files, product, origin):
    """git archive into a staging folder beside product/<commit>; add _origin.json, verify on disk, rename."""
    staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=product.parent))
    try:
        # Line-ending conversion off, so the files keep the committed bytes.
        data = repository.git_bytes(checkout, "--no-replace-objects", "-c", "core.autocrlf=false",
                                    "archive", "--format=tar", commit)
        _extract(data, staging, files)
        (staging / "neuron_hands" / ORIGIN).write_bytes(origin)
        # Read back from disk: a missing file or names that collide on a case-insensitive volume differ here.
        digests = _verify(staging, files, origin)
        require(digests is not None, DIFFERS)
        os.rename(staging, product)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return digests


def _venv(runtime, cwd):
    try:
        run = subprocess.run([sys.executable, "-I", "-m", "venv", "--without-pip", str(runtime)], cwd=cwd,
                             env=_env(), stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        require(run.returncode == 0, "python -m venv failed; inspect the runtime folder")
    except BaseException:
        shutil.rmtree(runtime, ignore_errors=True)  # The plan said ready: the folder was absent or empty.
        raise


def _probe(python, cwd):
    """Import Agents Neuron Hands the way hooks will: isolated mode, from the state folder."""
    run = subprocess.run([str(python), "-I", "-c", PROBE], cwd=cwd, env=_env(), stdin=subprocess.DEVNULL,
                         capture_output=True, timeout=60)
    require(run.returncode == 0 and run.stdout, "the runtime cannot import Agents Neuron Hands in isolated mode")
    return run.stdout.decode("utf-8")


@contextlib.contextmanager
def _locked(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / ".lock", "a+b") as stream:
        if stream.seek(0, os.SEEK_END) == 0:
            stream.write(b"\0")
            stream.flush()
        try:
            repository._try_lock(stream)
        except OSError as exc:
            raise ValueError("another runtime change holds the lock; retry") from exc
        yield


def _receipt(runtime):
    try:
        data = json.loads(_read(runtime / RECEIPT) or b"{}")
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def _plan(args, repo):
    commit = args.get("commit")
    require(isinstance(commit, str) and COMMIT.match(commit), "select the full reviewed commit SHA")
    checkout, root = _places(args, repo)
    try:
        top = repository.git(checkout, "rev-parse", "--show-toplevel")
    except ValueError as exc:
        raise ValueError("give the top folder of the Agents Neuron Hands checkout") from exc
    require(within(top, checkout) and within(checkout, top), "give the top folder of the Agents Neuron Hands checkout")
    require(repository.git(checkout, "cat-file", "-t", commit) == "commit", "the SHA must identify a commit")
    files = _tree(checkout, commit)
    require("neuron_hands/__init__.py" in files and "neuron_hands/" + ORIGIN not in files,
            "the reviewed commit must hold the neuron_hands package and no neuron_hands/" + ORIGIN)
    product, runtime, python, pth = _layout(root, commit)
    require(not within(sys.executable, runtime), "run runtime-plan with the base Python, not the runtime")
    origin = _json({"checkout": str(checkout), "commit": commit})
    digests = _verify(product, files, origin) if product.exists() else None
    receipt, config = _receipt(runtime), _read(runtime / "pyvenv.cfg")
    empty = not runtime.exists() or (runtime.is_dir() and not any(runtime.iterdir()))
    wanted = (str(product) + "\n").encode("utf-8")
    before = _read(pth)
    linked = None if before is None else _digest(before)
    items = [
        {"id": "product", "destination": str(product),
         "status": "ready" if not product.exists() else "satisfied" if digests is not None else "local-changes"},
        {"id": "runtime", "destination": str(runtime), "before": None if config is None else _digest(config),
         "status": "satisfied" if config is not None and python.is_file() else "ready" if empty else "local-changes"},
        {"id": "pth", "destination": str(pth), "before": linked, "sha256": _digest(wanted),
         "requires": ["product", "runtime"],
         "status": "ready" if linked is None else "satisfied" if linked == _digest(wanted)
         else "upgrade" if linked in (receipt.get("pth"), receipt.get("pending")) else "local-changes"},
    ]
    plan = {"commit": commit, "tree": repository.git(checkout, "rev-parse", commit + "^{tree}"),
            "checkout": str(checkout), "root": str(root), "python": sys.executable, "interpreter": str(python),
            "files": len(files), "items": items}
    warnings = root_warnings(root)
    if warnings:
        plan["warnings"] = warnings
    plan["plan_id"] = _digest(_json(plan))
    plan["ok"] = all(item["status"] in READY for item in items)
    return plan, {"files": files, "origin": origin, "pth": wanted, "digests": digests,
                  "receipt": receipt, "paths": (checkout, root, product, runtime, python, pth)}


def runtime_plan(args, repo=None):
    """Read-only preview of runtime-apply: the snapshot, the venv and neuron_hands.pth with their statuses."""
    return _plan(args, repo)[0]


def runtime_apply(args, repo=None):
    """Recheck the reviewed plan under the runtime lock, install what it lists, probe, then write the receipt."""
    _, root = _places(args, repo)
    with _locked(root / "product"):
        plan, work = _plan(args, repo)
        require(plan["plan_id"] == args.get("plan_id"), "review a fresh plan; inputs or destination changed")
        if not plan["ok"]:
            return plan
        checkout, root, product, runtime, python, pth = work["paths"]
        rows = {item["id"]: item for item in plan["items"]}
        kept = (_read(pth), _read(runtime / RECEIPT))
        digests, stage, plan["installed"] = work["digests"], "product", []

        def done(key):
            rows[key]["status"] = "installed"
            plan["installed"].append(key)

        try:
            if rows["product"]["status"] == "ready":
                digests = _snapshot(checkout, plan["commit"], work["files"], product, work["origin"])
                done("product")
            stage = "runtime"
            if rows["runtime"]["status"] == "ready":
                _venv(runtime, root)
                done("runtime")
            stage = "pth"  # The probe below checks what neuron_hands.pth now points at.
            if rows["pth"]["status"] != "satisfied":
                # Intent first: after a crash before the final receipt, a later plan still knows this digest.
                _write(runtime / RECEIPT, _json(dict(work["receipt"], pending=rows["pth"]["sha256"])))
                _write(pth, work["pth"])
                done("pth")
            module = _probe(python, root)
            require(within(module, product), "the runtime imports Agents Neuron Hands from outside product/" + plan["commit"])
        except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as exc:
            if stage == "pth":  # Put the previous neuron_hands.pth and receipt back; the runtime keeps its last snapshot.
                _restore(pth, kept[0])
                _restore(runtime / RECEIPT, kept[1])
                plan["installed"] = [key for key in plan["installed"] if key != "pth"]
            rows[stage].update(status="failed", reason=str(exc))
            plan["ok"] = False
            return plan
        receipt = _json({"commit": plan["commit"], "tree": plan["tree"], "checkout": plan["checkout"],
                         "product": str(product), "python": str(python), "base_python": sys.executable,
                         "module": module, "pth": rows["pth"]["sha256"], "origin": _digest(work["origin"]),
                         "files": digests})
        if _read(runtime / RECEIPT) != receipt:
            _write(runtime / RECEIPT, receipt)
        plan.update(module=module, receipt=str(runtime / RECEIPT))
        return plan


def dispatch(action, repo, context, args):
    """Owner CLI entry for runtime-plan (read-only) and runtime-apply; repo only joins the overlap check."""
    require(context.get("actor", "owner") == "owner", "environment management requires the owner CLI")
    require(action in ("runtime-plan", "runtime-apply"), "unknown runtime action")
    return (runtime_apply if action == "runtime-apply" else runtime_plan)(args, repo)

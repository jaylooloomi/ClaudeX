"""Install or update Agents Neuron Hands with one owner approval.

See agent-skills/neuron-hands-install/SKILL.md (INSTALL-AGENT.md points there) and docs/install.md#one-step-install.

Run it with the system Python from this clone, without -I:

    python install.py plan --project D:/projects/my-app=project:my-app
    python install.py run --code K7QM        # only after the owner typed 同意 K7QM
"""
import sys

if sys.version_info < (3, 11):
    sys.stdout.write("Python version %s is too old: Agents Neuron Hands needs Python 3.11 or newer. "
                     "需要 Python 3.11 以上，請先安裝新版 Python，再完全關掉 Claude app 重開。\n"
                     % sys.version.split()[0])
    raise SystemExit(1)

from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from neuron_hands import setup  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(setup.main())

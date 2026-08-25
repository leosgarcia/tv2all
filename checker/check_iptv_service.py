from __future__ import annotations

import sys
from pathlib import Path

CHECKER_DIR = Path(__file__).resolve().parent
REPO_ROOT = CHECKER_DIR.parent
for p in [str(CHECKER_DIR), str(REPO_ROOT / "shared" / "src"), str(REPO_ROOT / "apps" / "legacy-qt" / "src")]:
    if p not in sys.path:
        sys.path.insert(0, p)

from checker import cli as _cli

sys.modules[__name__] = _cli


if __name__ == "__main__":
    try:
        raise SystemExit(_cli.main(sys.argv[1:]))
    except KeyboardInterrupt:
        print("\nExecução interrompida pelo usuário.", file=sys.stderr)
        raise SystemExit(130)

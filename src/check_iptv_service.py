from __future__ import annotations

import sys

from checker import cli as _cli

sys.modules[__name__] = _cli


if __name__ == "__main__":
    try:
        raise SystemExit(_cli.main(sys.argv[1:]))
    except KeyboardInterrupt:
        print("\nExecução interrompida pelo usuário.", file=sys.stderr)
        raise SystemExit(130)

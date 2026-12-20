#!/usr/bin/env python3
"""Print the desktop session's environment, as Selkies 2 wrote it (selkies-session-env.json), for svc-ahi-inbox.

    ahi_session_env.py <selkies-session-env.json>

Writes NAME NUL VALUE NUL for each variable with an upper-case name and a text value, leaving out the shell's own
(PWD, SHLVL, OLDPWD, _). Exits 1, printing nothing, when the file cannot be read or is not an object.
"""

from __future__ import annotations

import json
import re
import sys

SKIP = frozenset({"PWD", "SHLVL", "OLDPWD", "_"})


def pairs(path: str) -> list[tuple[str, str]]:
    with open(path, encoding="utf-8") as f:
        env = json.load(f)
    if not isinstance(env, dict):
        raise ValueError("not an object")
    return [(k, v) for k, v in env.items()
            if isinstance(k, str) and isinstance(v, str) and re.fullmatch(r"[A-Z_][A-Z0-9_]*", k)
            and k not in SKIP and "\0" not in v]


def main(argv: list[str]) -> int:
    try:
        found = pairs(argv[1])
    except (IndexError, OSError, ValueError):
        return 1
    sys.stdout.write("".join(f"{k}\0{v}\0" for k, v in found))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

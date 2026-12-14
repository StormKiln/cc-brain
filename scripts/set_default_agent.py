#!/usr/bin/env python3
"""Set (or with --unset, remove) the "agent" key in ~/.claude/settings.json.

Keeps every other setting as is and writes a timestamped backup first.
Usage: set_default_agent.py <agent-name> | --unset
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    home = Path(os.environ.get("BRAIN_HOME", str(Path.home())))
    settings = home / ".claude" / "settings.json"
    agent = sys.argv[1]
    if agent != "--unset" and not (home / ".claude" / "agents" / f"{agent}.md").exists():
        print(f"error: no installed agent '{agent}' in {home / '.claude' / 'agents'}; run `make install` first",
              file=sys.stderr)
        return 1
    data = json.loads(settings.read_text()) if settings.exists() else {}
    if settings.exists():
        backup = settings.with_name(f"settings.json.bak-{datetime.now():%Y%m%d-%H%M%S-%f}")
        if backup.exists():
            print(f"error: backup {backup} already exists", file=sys.stderr)
            return 1
        shutil.copy2(settings, backup)
        print(f"backup: {backup}")
    if agent == "--unset":
        data.pop("agent", None)
        print("removed 'agent' from settings")
    else:
        data["agent"] = agent
        print(f"set agent = {agent!r}")
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, indent=2) + "\n")
    print(f"wrote {settings}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

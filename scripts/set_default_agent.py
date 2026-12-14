#!/usr/bin/env python3
"""Set (or with --unset, remove) the "agent" key in ~/.claude/settings.json.

Also adds the work-packet folder (~/.cc-brain/tasks) to
permissions.additionalDirectories, so the Orchestrator can use it without the
`cc-brain` launcher; --unset removes it again. Keeps every other setting as
is and writes a timestamped backup first.
Usage: set_default_agent.py <agent-name> | --unset
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brain import tasks_dir  # noqa: E402  (one definition of the folder)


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
    permissions = data.get("permissions", {})
    dirs = permissions.get("additionalDirectories", []) if isinstance(permissions, dict) else None
    if not isinstance(data, dict) or not isinstance(dirs, list):
        print(f"error: {settings} must be a JSON object whose 'permissions' is an object and whose "
              "'permissions.additionalDirectories' is a list; fix it by hand, nothing was changed",
              file=sys.stderr)
        return 1
    if settings.exists():
        backup = settings.with_name(f"settings.json.bak-{datetime.now():%Y%m%d-%H%M%S-%f}")
        if backup.exists():
            print(f"error: backup {backup} already exists", file=sys.stderr)
            return 1
        shutil.copy2(settings, backup)
        print(f"backup: {backup}")
    tasks = str(tasks_dir())
    if agent == "--unset":
        if data.get("agent") == "orchestrator":
            data.pop("agent")
            print("removed 'agent'")
        else:
            print("no 'agent' was set" if "agent" not in data else f"left 'agent' = {data['agent']!r} (not ours)")
        if tasks in dirs:
            dirs.remove(tasks)
            print(f"removed {tasks} from permissions.additionalDirectories")
            # Drop only the containers this removal emptied.
            if not dirs:
                permissions.pop("additionalDirectories")
                if not permissions:
                    data.pop("permissions")
    else:
        data["agent"] = agent
        print(f"set agent = {agent!r}")
        if tasks not in dirs:
            dirs.append(tasks)
            permissions["additionalDirectories"] = dirs
            data["permissions"] = permissions
            print(f"added {tasks} to permissions.additionalDirectories")
        tasks_dir().mkdir(parents=True, exist_ok=True)
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, indent=2) + "\n")
    print(f"wrote {settings}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

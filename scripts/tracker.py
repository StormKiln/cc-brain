#!/usr/bin/env python3
"""Show or set the default issue tracker in ~/.cc-brain/config.json (key "tracker").

  tracker.py                                     show the current default
  tracker.py --kind github
  tracker.py --kind jira --project ABC [--site example.atlassian.net]
  tracker.py --kind markdown [--dir docs/issues]  (--dir is relative to each repo)

Keeps every other key in config.json and writes it atomically. On invalid
input it exits 1 and changes nothing.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brain import tasks_dir  # noqa: E402  (one definition of ~/.cc-brain)

KINDS = ("github", "jira", "markdown")
DEFAULT_DIR = "docs/issues"
PROJECT = re.compile(r"[A-Z][A-Z0-9_]+")
SITE_LABEL = re.compile(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?")


class TrackerError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message: str):
        print(f"error: {message}", file=sys.stderr)
        sys.exit(1)


def config_path() -> Path:
    return tasks_dir().parent / "config.json"


def read_config(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        raise TrackerError(f"cannot read {path} ({e}); nothing was changed") from None
    except json.JSONDecodeError as e:
        raise TrackerError(f"{path} is not valid JSON ({e}); fix it by hand, nothing was changed") from None
    if not isinstance(data, dict):
        raise TrackerError(f"{path} must be a JSON object; fix it by hand, nothing was changed")
    return data


def write_config(path: Path, data: dict) -> None:
    """Replace config.json atomically, keeping its permissions and following a symlink to it."""
    path = path.resolve()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".config.json.")
    except OSError as e:
        raise TrackerError(f"cannot write {path} ({e})") from None
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException as e:
        Path(tmp).unlink(missing_ok=True)
        if isinstance(e, OSError):
            raise TrackerError(f"cannot write {path} ({e}); nothing was changed") from None
        raise


def build_tracker(kind: str, project: str | None, site: str | None, directory: str | None) -> dict:
    """Validate the arguments for `kind` and return the value to store."""
    given = {"--project": project, "--site": site, "--dir": directory}
    allowed = {"jira": ("--project", "--site"), "markdown": ("--dir",)}.get(kind, ())
    stray = [flag for flag, value in given.items() if value is not None and flag not in allowed]
    if stray:
        raise TrackerError(f"{', '.join(stray)} does not apply to --kind {kind}")
    if kind == "github":
        return {"kind": kind}
    if kind == "jira":
        if not project:
            raise TrackerError("--kind jira needs --project (the Jira project key, e.g. ABC)")
        if not PROJECT.fullmatch(project):
            raise TrackerError(f"--project {project!r} must match [A-Z][A-Z0-9_]+, e.g. ABC")
        if site is not None and not all(SITE_LABEL.fullmatch(label) for label in site.split(".")):
            raise TrackerError(f"--site {site!r} must be a host name such as example.atlassian.net")
        return {"kind": kind, "project": project, **({"site": site} if site else {})}
    directory = DEFAULT_DIR if directory is None else directory
    path = PurePosixPath(directory)
    if not directory or path.is_absolute() or directory.startswith("~") or ".." in path.parts:
        raise TrackerError(f"--dir {directory!r} must be a relative path, inside the repo, with no '..'")
    return {"kind": kind, "dir": directory}


def current() -> dict | None:
    """The stored default tracker, or None if none is set or config.json can't be read."""
    try:
        tracker = read_config(config_path()).get("tracker")
    except TrackerError:
        return None
    return tracker if isinstance(tracker, dict) else None


def forget() -> None:
    """Remove the default tracker (uninstall), and config.json too if nothing else is in it."""
    path = config_path()
    try:
        config = read_config(path)
    except TrackerError:
        return
    if "tracker" not in config:
        return
    config.pop("tracker")
    if config:
        write_config(path, config)
    else:
        path.unlink()
    print(f"removed the default tracker from {path}")


def prompt(ask=input, say=print) -> dict | None:
    """Ask which tracker to use and store it. Enter skips; returns what was stored."""
    say("\nWhere do your work items live? The team files and reads them there.")
    say("  1) GitHub issues   2) Jira   3) Markdown files in each repo")
    say("  Enter) skip: use GitHub issues for repos on GitHub, Markdown files otherwise")
    while True:
        choice = ask("Tracker [1-3, Enter to skip]: ").strip().lower()
        if not choice:
            say("Skipped. Set it any time with `make tracker KIND=github|jira|markdown`.")
            return None
        kind = {"1": "github", "2": "jira", "3": "markdown"}.get(choice, choice)
        if kind not in KINDS:
            say("Please answer 1, 2 or 3, or press Enter to skip.")
            continue
        project = site = directory = None
        if kind == "jira":
            project = ask("Jira project key (e.g. ABC): ").strip() or None
            site = ask("Jira site, optional (e.g. example.atlassian.net): ").strip() or None
        elif kind == "markdown":
            directory = ask(f"Folder in each repo [{DEFAULT_DIR}]: ").strip() or None
        try:
            tracker = build_tracker(kind, project, site, directory)
            path = config_path()
            config = read_config(path)
            config["tracker"] = tracker
            write_config(path, config)
        except TrackerError as e:
            say(f"error: {e}")
            continue
        say(f"Saved tracker = {json.dumps(tracker)} in {path}. A repo can override it with a "
            "`Tracker:` line in its CLAUDE.md; change it with `make tracker`.")
        return tracker


def main(argv: list[str]) -> int:
    parser = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kind", choices=KINDS)
    parser.add_argument("--project")
    parser.add_argument("--site")
    parser.add_argument("--dir")
    args = parser.parse_args(argv)
    path = config_path()
    try:
        config = read_config(path)
        if args.kind is None:
            if any(v is not None for v in (args.project, args.site, args.dir)):
                raise TrackerError("--project, --site and --dir need --kind")
            print(json.dumps(config["tracker"]) if "tracker" in config else "none set")
            return 0
        config["tracker"] = build_tracker(args.kind, args.project, args.site, args.dir)
        write_config(path, config)
    except TrackerError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"set tracker = {json.dumps(config['tracker'])} in {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

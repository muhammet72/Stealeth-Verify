#!/usr/bin/env python3
"""Keep a read-only reference checkout of the SeleniumBase repository.

stealth-verify is built on top of SeleniumBase. SeleniumBase is consumed as a PyPI
dependency (never forked or copied), and this script keeps the upstream repository
checked out at .reference/seleniumbase/ on the tag that matches the installed version,
so agents can read the real source, examples and docs while planning and coding.

The reference is gitignored, read-only, and must never be imported or edited.

Usage:
  python scripts/sync_sb_reference.py                  # match installed version
  python scripts/sync_sb_reference.py --version 4.60.4 # a specific version
  python scripts/sync_sb_reference.py --latest         # newest 4.x tag
  python scripts/sync_sb_reference.py --check          # exit 1 on mismatch
  python scripts/sync_sb_reference.py --check --allow-missing  # allow missing

Standard library only. Python >= 3.10. Needs git and access to github.com.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / ".reference" / "seleniumbase"
REPO_URL = "https://github.com/seleniumbase/SeleniumBase.git"
MAJOR = 4  # keep in step with the `seleniumbase>=4.60,<5` bound in pyproject.toml
TAG_RE = re.compile(rf"^v({MAJOR}\.\d+\.\d+)$")


def git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed:\n{result.stderr.strip()}")
    return result.stdout.strip()


def installed_version() -> str | None:
    try:
        return metadata.version("seleniumbase")
    except metadata.PackageNotFoundError:
        return None


def latest_version() -> str:
    out = git("ls-remote", "--tags", "--refs", REPO_URL, f"v{MAJOR}.*")
    versions = [
        m.group(1)
        for line in out.splitlines()
        if (m := TAG_RE.match(line.rsplit("/", 1)[-1]))
    ]
    if not versions:
        raise SystemExit(f"no v{MAJOR}.x.y tags found at {REPO_URL}")
    return max(versions, key=lambda v: tuple(int(p) for p in v.split(".")))


def current_tag() -> str | None:
    if not (DEST / ".git").exists():
        return None
    result = subprocess.run(
        ["git", "describe", "--tags", "--exact-match", "HEAD"],
        cwd=DEST,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() or None


def is_modified() -> bool:
    return bool(git("status", "--porcelain", cwd=DEST))


def checkout(version: str) -> None:
    tag = f"v{version}"
    if not (DEST / ".git").exists():
        DEST.parent.mkdir(parents=True, exist_ok=True)
        # Blobless clone: full tag history for `git diff vA vB`,
        # with file contents fetched on demand.
        git("clone", "--filter=blob:none", "--no-checkout", REPO_URL, str(DEST))
    elif is_modified():
        raise SystemExit(
            f"{DEST} has local changes; the reference is read-only. Discard them first."
        )
    else:
        git("fetch", "--tags", "--filter=blob:none", "origin", cwd=DEST)
    git("-c", "advice.detachedHead=false", "checkout", "--detach", tag, cwd=DEST)
    print(f"reference: .reference/seleniumbase at {tag}")


def check(allow_missing: bool) -> int:
    installed = installed_version()
    tag = current_tag()
    if tag is None:
        if allow_missing:
            print("reference: not present (allowed)")
            return 0
        print("reference: missing; run scripts/sync_sb_reference.py", file=sys.stderr)
        return 1
    problems = []
    if is_modified():
        problems.append("has local changes (it must stay read-only)")
    if installed is not None and tag != f"v{installed}":
        problems.append(f"is at {tag} but seleniumbase {installed} is installed")
    if problems:
        for p in problems:
            print(f"reference: {p}; run scripts/sync_sb_reference.py", file=sys.stderr)
        return 1
    print(
        f"reference: OK at {tag}"
        + (
            f" (installed {installed})"
            if installed
            else " (seleniumbase not installed)"
        )
    )
    return 0


def warn_if_not_ignored() -> None:
    gitignore = ROOT / ".gitignore"
    if (
        not gitignore.exists()
        or ".reference/" not in gitignore.read_text(encoding="utf-8").splitlines()
    ):
        print(
            "warning: add '.reference/' to .gitignore; "
            "the reference must never be committed",
            file=sys.stderr,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--version", help="SeleniumBase version to check out, e.g. 4.60.4"
    )
    group.add_argument("--latest", action="store_true", help=f"newest v{MAJOR}.x.y tag")
    group.add_argument(
        "--check", action="store_true", help="only check; exit 1 on a problem"
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="with --check: a missing reference passes",
    )
    args = parser.parse_args(argv)

    warn_if_not_ignored()
    if args.check:
        return check(args.allow_missing)

    version = args.version or (latest_version() if args.latest else installed_version())
    if version is None:
        print(
            "seleniumbase is not installed; pass --version X or --latest",
            file=sys.stderr,
        )
        return 1
    if not re.fullmatch(rf"{MAJOR}\.\d+\.\d+", version):
        print(
            f"version {version!r} is outside the supported {MAJOR}.x range",
            file=sys.stderr,
        )
        return 1
    checkout(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

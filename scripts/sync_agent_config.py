#!/usr/bin/env python3
"""Keep Claude Code and Antigravity agent config in sync.

Canonical sources:
  - AGENTS.md (root and per section)  -> read by Antigravity (root) and
                                          Claude Code (via CLAUDE.md imports)
  - .agents/rules/*.md                -> Antigravity glob rules that inline
                                          the section AGENTS.md files
  - .agents/skills/<name>/SKILL.md    -> Antigravity skills; copied to
                                          .claude/skills/ for Claude Code

Usage:
  python scripts/sync_agent_config.py          # copy skills, then run checks
  python scripts/sync_agent_config.py --check  # check only; exit 1 on error

Standard library only. Python >= 3.10.
"""

from __future__ import annotations

import argparse
import filecmp
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_SRC = ROOT / ".agents" / "skills"
SKILLS_DST = ROOT / ".claude" / "skills"
RULES_DIR = ROOT / ".agents" / "rules"

SECTION_AGENTS = [
    "src/stealth_verify/contracts/AGENTS.md",
    "src/stealth_verify/core/AGENTS.md",
    "src/stealth_verify/adapters/seleniumbase/AGENTS.md",
    "src/stealth_verify/providers/AGENTS.md",
    "src/stealth_verify/plugins/AGENTS.md",
    "tests/AGENTS.md",
    ".github/AGENTS.md",
]

VALID_TRIGGERS = {"always_on", "model_decision", "glob", "manual"}
RULE_MAX_BYTES = 24_000  # Antigravity per-rule limit, measured after includes expand
SKILL_MAX_LINES = 500  # Claude Code recommendation for SKILL.md
SKILL_MAX_BYTES = 24_000  # Antigravity warns above this body size
INCLUDE_RE = re.compile(r"@\[[^\]]*\]\(([^)]+)\)")
SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def parse_frontmatter(text: str) -> dict[str, str] | None:
    """Return simple `key: value` frontmatter, or None if the file has none."""
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end == -1:
        return None
    data: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if sep:
            data[key.strip()] = value.strip()
    return data


def tree_files(base: Path) -> set[Path]:
    return {p.relative_to(base) for p in base.rglob("*") if p.is_file()}


# --------------------------------------------------------------------------- sync


def sync_skills() -> None:
    SKILLS_DST.mkdir(parents=True, exist_ok=True)
    src_names = {p.name for p in SKILLS_SRC.iterdir() if p.is_dir()}
    for stale in [
        p for p in SKILLS_DST.iterdir() if p.is_dir() and p.name not in src_names
    ]:
        shutil.rmtree(stale)
        print(f"removed  .claude/skills/{stale.name}")
    for name in sorted(src_names):
        dst = SKILLS_DST / name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(SKILLS_SRC / name, dst)
        print(f"synced   .claude/skills/{name}")


# --------------------------------------------------------------------------- checks


def check_skills_mirror(problems: list[str]) -> None:
    if not SKILLS_DST.exists():
        problems.append(".claude/skills/ is missing; run scripts/sync_agent_config.py")
        return
    src = tree_files(SKILLS_SRC)
    dst = tree_files(SKILLS_DST)
    for rel in sorted(src - dst):
        problems.append(f".claude/skills/{rel} missing (source: .agents/skills/{rel})")
    for rel in sorted(dst - src):
        problems.append(f".claude/skills/{rel} has no source in .agents/skills/")
    for rel in sorted(src & dst):
        if not filecmp.cmp(SKILLS_SRC / rel, SKILLS_DST / rel, shallow=False):
            problems.append(f".claude/skills/{rel} differs from .agents/skills/{rel}")


def check_skill_manifests(problems: list[str]) -> None:
    for skill_dir in sorted(p for p in SKILLS_SRC.iterdir() if p.is_dir()):
        manifest = skill_dir / "SKILL.md"
        label = f".agents/skills/{skill_dir.name}/SKILL.md"
        if not manifest.exists():
            problems.append(f"{label} is missing")
            continue
        text = manifest.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        if fm is None:
            problems.append(f"{label}: no YAML frontmatter")
            continue
        name = fm.get("name", "")
        if name != skill_dir.name:
            problems.append(
                f"{label}: name '{name}' must equal folder name '{skill_dir.name}'"
            )
        if not SKILL_NAME_RE.match(name):
            problems.append(
                f"{label}: name '{name}' must be lowercase letters, digits and hyphens"
            )
        if not fm.get("description"):
            problems.append(f"{label}: description is empty")
        if len(text.splitlines()) > SKILL_MAX_LINES:
            problems.append(f"{label}: over {SKILL_MAX_LINES} lines")
        if len(text.encode("utf-8")) > SKILL_MAX_BYTES:
            problems.append(f"{label}: over {SKILL_MAX_BYTES} bytes")


def check_claude_imports(problems: list[str]) -> None:
    root_claude = ROOT / "CLAUDE.md"
    if not (ROOT / "AGENTS.md").exists():
        problems.append("AGENTS.md is missing at the repository root")
    if not root_claude.exists() or "@AGENTS.md" not in root_claude.read_text(
        encoding="utf-8"
    ):
        problems.append("CLAUDE.md at the root must import @AGENTS.md")
    for rel in SECTION_AGENTS:
        agents = ROOT / rel
        if not agents.exists():
            problems.append(f"{rel} is missing")
            continue
        shim = agents.with_name("CLAUDE.md")
        if not shim.exists():
            problems.append(
                f"{shim.relative_to(ROOT)} is missing "
                f"(Claude Code would not load {rel})"
            )
        elif "@AGENTS.md" not in shim.read_text(encoding="utf-8").splitlines():
            problems.append(
                f"{shim.relative_to(ROOT)} must contain a line '@AGENTS.md'"
            )


def check_antigravity_rules(problems: list[str]) -> None:
    included: set[Path] = set()
    for rule in sorted(RULES_DIR.glob("*.md")):
        label = f".agents/rules/{rule.name}"
        text = rule.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        if fm is None:
            problems.append(
                f"{label}: no YAML frontmatter (Antigravity silently drops it)"
            )
            continue
        trigger = fm.get("trigger", "")
        if trigger not in VALID_TRIGGERS:
            problems.append(
                f"{label}: trigger '{trigger}' must be one of {sorted(VALID_TRIGGERS)}"
            )
        if trigger == "glob" and not (fm.get("globs") or fm.get("glob")):
            problems.append(f"{label}: trigger 'glob' needs 'globs'")
        if trigger == "model_decision" and not fm.get("description"):
            problems.append(f"{label}: trigger 'model_decision' needs 'description'")
        expanded = len(text.encode("utf-8"))
        for target in INCLUDE_RE.findall(text):
            path = (rule.parent / target).resolve()
            if not path.exists():
                problems.append(f"{label}: include target '{target}' does not exist")
                continue
            included.add(path)
            expanded += path.stat().st_size
        if expanded > RULE_MAX_BYTES:
            problems.append(
                f"{label}: {expanded} bytes after includes, limit {RULE_MAX_BYTES}"
            )
    for rel in SECTION_AGENTS:
        path = (ROOT / rel).resolve()
        if path.exists() and path not in included:
            problems.append(
                f"{rel} is not included by any .agents/rules/*.md "
                "(Antigravity would not load it)"
            )


def run_checks() -> list[str]:
    problems: list[str] = []
    check_skill_manifests(problems)
    check_skills_mirror(problems)
    check_claude_imports(problems)
    check_antigravity_rules(problems)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--check", action="store_true", help="only check, do not copy")
    args = parser.parse_args(argv)

    if not SKILLS_SRC.exists():
        print("error: .agents/skills/ not found", file=sys.stderr)
        return 1
    if not args.check:
        sync_skills()

    problems = run_checks()
    if problems:
        print(f"\n{len(problems)} problem(s):", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    print("agent config OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

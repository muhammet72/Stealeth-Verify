"""Static AST layering tests complementing .importlinter."""

from __future__ import annotations

import ast
from pathlib import Path

_SRC_ROOT = Path(__file__).resolve().parents[2] / "src"

_CORE_FORBIDDEN = (
    "pydantic",
    "pydantic_settings",
    "stealth_verify.config",
    "stealth_verify.verifier",
    "seleniumbase",
    "google",
    "PIL",
    "httpx",
)

_CONTRACTS_FORBIDDEN = (
    "pydantic_settings",
    "stealth_verify.config",
    "stealth_verify.core",
)


def _module_name_for(path: Path) -> str:
    rel = path.relative_to(_SRC_ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _imported_targets(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    module_parts = _module_name_for(path).split(".")
    package_parts = module_parts if path.name == "__init__.py" else module_parts[:-1]
    targets: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                targets.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    targets.add(node.module)
                    for alias in node.names:
                        targets.add(f"{node.module}.{alias.name}")
            else:
                up = node.level - 1
                base = package_parts[: len(package_parts) - up] if up else package_parts
                prefix = ".".join(base)
                if node.module:
                    full = f"{prefix}.{node.module}" if prefix else node.module
                    targets.add(full)
                    for alias in node.names:
                        targets.add(f"{full}.{alias.name}")
                else:
                    for alias in node.names:
                        full = f"{prefix}.{alias.name}" if prefix else alias.name
                        targets.add(full)
    return targets


def _matches_forbidden(target: str, forbidden: str) -> bool:
    return target == forbidden or target.startswith(f"{forbidden}.")


def _find_violations(folder: Path, forbidden: tuple[str, ...]) -> list[str]:
    files = sorted(folder.rglob("*.py"))
    assert files, f"No Python files found under {folder}"
    violations: list[str] = []
    for path in files:
        for target in sorted(_imported_targets(path)):
            for rule in forbidden:
                if _matches_forbidden(target, rule):
                    rel = path.relative_to(_SRC_ROOT)
                    violations.append(f"{rel}: imports forbidden module {target!r}")
    return violations


def test_core_layer_has_no_forbidden_imports() -> None:
    core_dir = _SRC_ROOT / "stealth_verify" / "core"
    violations = _find_violations(core_dir, _CORE_FORBIDDEN)
    assert not violations, "\n".join(violations)


def test_contracts_layer_has_no_forbidden_imports() -> None:
    contracts_dir = _SRC_ROOT / "stealth_verify" / "contracts"
    violations = _find_violations(contracts_dir, _CONTRACTS_FORBIDDEN)
    assert not violations, "\n".join(violations)

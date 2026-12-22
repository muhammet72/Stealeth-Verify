"""Policy tests for renovate.json, GitHub Actions workflows, and pytest addopts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
RENOVATE_PATH = ROOT / "renovate.json"
WORKFLOWS_DIR = ROOT / ".github" / "workflows"
WORKFLOW_FILES = sorted(WORKFLOWS_DIR.glob("*.yml"))
PYPROJECT_PATH = ROOT / "pyproject.toml"

PINNED_ACTION_RE = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}")

SECRET_VALUE_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    re.compile(r"pypi-[A-Za-z0-9_-]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
)
SECRET_KEY_LINE_RE = re.compile(
    r"(?im)^\s*(?:-\s*)?(?:password|api-key|token)\s*:\s*(.+)$"
)
SECRET_EXPR_RE = re.compile(
    r"""^\s*['"]?\$\{\{\s*secrets\.[A-Za-z0-9_]+\s*\}\}['"]?\s*$"""
)

UNTRUSTED_RUN_EXPR_RE = re.compile(
    r"\$\{\{\s*(?:inputs\.|github\.event\.|github\.head_ref\b)"
)

CI_FORBIDDEN_TOKENS = (
    "tests/canary",
    "tests/live",
    "-m canary",
    "-m live",
    "SV_LIVE",
    "GEMINI",
)

# Per (workflow_filename, job_name) allowlist beyond default contents: read.
JOB_PERMISSION_ALLOWLIST: dict[tuple[str, str], dict[str, str]] = {
    ("canary.yml", "report-failure"): {"issues": "write"},
    ("release.yml", "publish"): {"id-token": "write"},
}


def _load_renovate() -> dict[str, Any]:
    data = json.loads(RENOVATE_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _load_workflow(path: Path) -> tuple[str, dict[str, Any]]:
    raw = path.read_text(encoding="utf-8")
    doc = yaml.safe_load(raw)
    assert isinstance(doc, dict), f"{path.name} did not parse as a YAML mapping"
    return raw, doc


def _triggers(doc: dict[str, Any]) -> Any:
    """Return workflow triggers (PyYAML parses the unquoted ``on`` key as True)."""
    return doc.get("on", doc.get(True))


def _iter_jobs(doc: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    jobs = doc.get("jobs") or {}
    assert isinstance(jobs, dict)
    return [(name, job) for name, job in jobs.items() if isinstance(job, dict)]


def _iter_steps(doc: dict[str, Any]) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    for _, job in _iter_jobs(doc):
        for step in job.get("steps") or []:
            if isinstance(step, dict):
                steps.append(step)
    return steps


def _effective_automerge(
    config: dict[str, Any], manager: str, package: str, update_type: str
) -> bool:
    """Apply Renovate packageRules in order to compute effective automerge."""
    effective = bool(config.get("automerge", False))
    for rule in config.get("packageRules", []):
        if "matchManagers" in rule and manager not in rule["matchManagers"]:
            continue
        if "matchPackageNames" in rule:
            names = rule["matchPackageNames"]
            if "*" not in names and package not in names:
                continue
        if "matchUpdateTypes" in rule and update_type not in rule["matchUpdateTypes"]:
            continue
        if "automerge" in rule:
            effective = bool(rule["automerge"])
    return effective


def test_renovate_config_defaults_and_schema() -> None:
    config = _load_renovate()

    assert config.get("$schema") == "https://docs.renovatebot.com/renovate-schema.json"
    extends = config.get("extends", [])
    assert isinstance(extends, list)
    for entry in extends:
        assert "automerge" not in str(entry).lower(), (
            f"Unexpected automerge preset in extends: {entry}"
        )
    assert config.get("automerge") is False

    for rule in config.get("packageRules", []):
        if rule.get("automerge") is True:
            assert rule.get("automergeType") == "pr", (
                f"automerge rule must set automergeType='pr': {rule}"
            )


@pytest.mark.parametrize(
    ("manager", "package", "update_type", "expected"),
    [
        ("pep621", "seleniumbase", "minor", True),
        ("pep621", "seleniumbase", "patch", True),
        ("pep621", "seleniumbase", "major", False),
        ("pep621", "google-genai", "minor", True),
        ("pep621", "google-genai", "patch", True),
        ("pep621", "google-genai", "major", False),
        ("pep621", "pillow", "minor", False),
        ("pep621", "pillow", "patch", False),
        ("pep621", "pillow", "major", False),
        ("pep621", "pydantic", "minor", False),
        ("pep621", "pydantic", "patch", False),
        ("pep621", "pydantic", "major", False),
        ("pep621", "httpx", "minor", False),
        ("pep621", "httpx", "patch", False),
        ("pep621", "httpx", "major", False),
        ("pep621", "pytest", "minor", False),
        ("pep621", "pytest", "patch", False),
        ("pep621", "pytest", "major", False),
        ("github-actions", "actions/checkout", "minor", False),
        ("github-actions", "actions/checkout", "patch", False),
        ("github-actions", "actions/checkout", "major", False),
    ],
)
def test_renovate_effective_automerge(
    manager: str, package: str, update_type: str, expected: bool
) -> None:
    config = _load_renovate()
    assert _effective_automerge(config, manager, package, update_type) is expected


def test_workflows_exist() -> None:
    assert WORKFLOW_FILES, f"No workflow files found under {WORKFLOWS_DIR}"


@pytest.mark.parametrize("workflow_path", WORKFLOW_FILES, ids=lambda p: p.name)
def test_workflow_policy(workflow_path: Path) -> None:
    raw, doc = _load_workflow(workflow_path)

    # (a) Every step uses: value must be pinned to a full 40-char lowercase hex SHA.
    for step in _iter_steps(doc):
        uses = step.get("uses")
        if uses is not None:
            assert isinstance(uses, str) and PINNED_ACTION_RE.fullmatch(uses), (
                f"{workflow_path.name}: unpinned action reference {uses!r}"
            )

    # (b) Top-level permissions must be least-privilege contents: read.
    assert doc.get("permissions") == {"contents": "read"}, (
        f"{workflow_path.name}: top-level permissions must be {{'contents': 'read'}}"
    )

    # (c) Job-level permissions must stay within the explicit allowlist.
    for job_name, job in _iter_jobs(doc):
        if "permissions" not in job:
            continue
        perms = job["permissions"]
        assert isinstance(perms, dict), (
            f"{workflow_path.name}:{job_name}: "
            f"permissions must be a mapping, got {perms!r}"
        )
        assert perms.get("pull-requests") != "write", (
            f"{workflow_path.name}:{job_name}: pull-requests: write is forbidden"
        )
        allowed = JOB_PERMISSION_ALLOWLIST.get((workflow_path.name, job_name), {})
        for scope, level in perms.items():
            assert level not in ("write-all", "read-all")
            is_default = scope == "contents" and level == "read"
            is_allowed = allowed.get(scope) == level
            assert is_default or is_allowed, (
                f"{workflow_path.name}:{job_name}: "
                f"permission {scope}: {level} not allowlisted"
            )

    # (d) pull_request_target is forbidden.
    triggers = _triggers(doc)
    if isinstance(triggers, str):
        assert triggers != "pull_request_target"
    elif isinstance(triggers, (list, dict)):
        assert "pull_request_target" not in triggers, (
            f"{workflow_path.name}: pull_request_target trigger is forbidden"
        )

    # (e) No job or step may hide failures with truthy continue-on-error.
    for job_name, job in _iter_jobs(doc):
        assert not job.get("continue-on-error"), (
            f"{workflow_path.name}:{job_name}: continue-on-error is forbidden"
        )
    for step in _iter_steps(doc):
        assert not step.get("continue-on-error"), (
            f"{workflow_path.name}: step {step.get('name')!r} sets continue-on-error"
        )

    # (f) No plain-text secrets.
    for pattern in SECRET_VALUE_PATTERNS:
        assert pattern.search(raw) is None, (
            f"{workflow_path.name}: "
            f"matched forbidden secret pattern {pattern.pattern!r}"
        )
    for match in SECRET_KEY_LINE_RE.finditer(raw):
        value = re.sub(r"\s+#.*$", "", match.group(1)).strip()
        assert SECRET_EXPR_RE.fullmatch(value), (
            f"{workflow_path.name}: secret-like key must use a secrets.* expression: "
            f"{match.group(0).strip()!r}"
        )

    # (g) No direct interpolation of untrusted inputs/event/head_ref in run scripts.
    for step in _iter_steps(doc):
        run_script = step.get("run")
        if isinstance(run_script, str):
            assert UNTRUSTED_RUN_EXPR_RE.search(run_script) is None, (
                f"{workflow_path.name}: untrusted expression interpolated in run script"
            )

    # (h) Every actions/checkout step must set persist-credentials: false.
    for step in _iter_steps(doc):
        uses = step.get("uses")
        if isinstance(uses, str) and uses.startswith("actions/checkout@"):
            step_with = step.get("with")
            assert (
                isinstance(step_with, dict)
                and step_with.get("persist-credentials") is False
            ), (
                f"{workflow_path.name}: "
                "actions/checkout must set persist-credentials: false"
            )

    # (i) GEMINI_API_KEY is allowed only in live-eval.yml inside environment: live.
    if workflow_path.name != "live-eval.yml":
        assert "GEMINI_API_KEY" not in raw, (
            f"{workflow_path.name}: GEMINI_API_KEY is allowed only in live-eval.yml"
        )
    else:
        assert "GEMINI_API_KEY" not in yaml.safe_dump(doc.get("env") or {}), (
            f"{workflow_path.name}: GEMINI_API_KEY must not be set at workflow scope"
        )
        for job_name, job in _iter_jobs(doc):
            env_value = job.get("environment")
            env_name = (
                env_value.get("name") if isinstance(env_value, dict) else env_value
            )
            if "GEMINI_API_KEY" in yaml.safe_dump(job):
                assert env_name == "live", (
                    f"{workflow_path.name}:{job_name}: "
                    "GEMINI_API_KEY requires environment: live"
                )


def test_ci_workflow_excludes_canary_and_live_and_uses_verify_script() -> None:
    raw, doc = _load_workflow(WORKFLOWS_DIR / "ci.yml")
    for token in CI_FORBIDDEN_TOKENS:
        assert token not in raw, f"ci.yml must not contain {token!r}"

    for step in _iter_steps(doc):
        run_script = step.get("run")
        if not isinstance(run_script, str):
            continue
        for line in run_script.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if re.search(r"\bpytest\b", stripped):
                assert "scripts/verify.py" in stripped and "-m" not in stripped, (
                    "ci.yml must invoke pytest only via scripts/verify.py: "
                    f"{stripped!r}"
                )


def test_ci_workflow_doctor_steps_run_always() -> None:
    _, doc = _load_workflow(WORKFLOWS_DIR / "ci.yml")
    doctor_steps = {
        step.get("name"): step
        for step in _iter_steps(doc)
        if step.get("name") in {"Generate doctor report", "Upload doctor report"}
    }
    assert set(doctor_steps) == {"Generate doctor report", "Upload doctor report"}
    for name, step in doctor_steps.items():
        assert step.get("if") == "always()", f"{name!r} must set if: always()"


def test_pyproject_addopts_excludes_canary_and_live() -> None:
    text = PYPROJECT_PATH.read_text(encoding="utf-8")
    match = re.search(r"""(?m)^\s*addopts\s*=\s*(?:'([^']*)'|"([^"]*)")\s*$""", text)
    assert match is not None, "addopts entry not found in pyproject.toml"
    addopts = match.group(1) if match.group(1) is not None else match.group(2)
    assert '-m "not canary and not live"' in addopts


def test_canary_workflow_policy() -> None:
    raw, doc = _load_workflow(WORKFLOWS_DIR / "canary.yml")

    triggers = _triggers(doc)
    assert isinstance(triggers, dict)
    assert set(triggers.keys()) == {"schedule", "workflow_dispatch"}

    assert "secrets." not in raw, "canary.yml must not reference secrets"

    canary_job = doc["jobs"]["canary"]
    assert canary_job["timeout-minutes"] == 30
    assert canary_job["strategy"]["fail-fast"] is False
    assert canary_job["strategy"]["matrix"]["target"] == [
        "locked",
        "latest-pypi",
        "sb-master",
    ]

    run_commands = [
        step["run"]
        for step in canary_job.get("steps", [])
        if isinstance(step, dict) and isinstance(step.get("run"), str)
    ]
    assert any(
        "git diff --exit-code -- uv.lock pyproject.toml" in cmd for cmd in run_commands
    ), "canary.yml must guard uv.lock and pyproject.toml against mutation"
    assert any("pytest" in cmd and "tests/canary" in cmd for cmd in run_commands), (
        "canary.yml pytest step must include tests/canary"
    )

    report_job = doc["jobs"]["report-failure"]
    assert report_job.get("if") == "failure()"
    assert report_job.get("permissions") == {
        "contents": "read",
        "issues": "write",
    }

    script_steps = [
        step
        for step in report_job.get("steps", [])
        if isinstance(step, dict)
        and isinstance(step.get("uses"), str)
        and step["uses"].startswith("actions/github-script@")
    ]
    assert len(script_steps) == 1
    script_text = script_steps[0]["with"]["script"]
    assert "issues.create" in script_text
    for forbidden in ("pulls.", "merge", "createPullRequest"):
        assert forbidden not in script_text, (
            f"canary report-failure script must not contain {forbidden!r}"
        )


def test_live_eval_workflow_policy() -> None:
    raw, doc = _load_workflow(WORKFLOWS_DIR / "live-eval.yml")

    triggers = _triggers(doc)
    assert isinstance(triggers, dict)
    assert set(triggers.keys()) == {"schedule", "workflow_dispatch"}

    jobs = _iter_jobs(doc)
    assert jobs, "live-eval.yml must define at least one job"
    for job_name, job in jobs:
        env_value = job.get("environment")
        env_name = env_value.get("name") if isinstance(env_value, dict) else env_value
        assert env_name == "live", (
            f"live-eval.yml:{job_name}: environment must be 'live'"
        )
        assert "GEMINI_API_KEY" not in yaml.safe_dump(job.get("env") or {}), (
            f"live-eval.yml:{job_name}: GEMINI_API_KEY must be in step env only"
        )

    assert "test_record_golden.py" not in raw, (
        "live-eval.yml must not run tests/live/test_record_golden.py"
    )

    secret_refs = 0
    pytest_targets: list[str] = []
    artifact_paths: list[str] = []
    sv_live_values: list[Any] = []
    for step in _iter_steps(doc):
        step_env = step.get("env") if isinstance(step.get("env"), dict) else {}
        for key, value in step_env.items():
            if "GEMINI_API_KEY" in str(value):
                assert key == "SV_GEMINI_API_KEY", (
                    f"secrets.GEMINI_API_KEY must map to SV_GEMINI_API_KEY, got {key!r}"
                )
                assert SECRET_EXPR_RE.fullmatch(str(value)) and (
                    "secrets.GEMINI_API_KEY" in str(value)
                )
                secret_refs += 1
        if "SV_LIVE" in step_env:
            sv_live_values.append(step_env["SV_LIVE"])

        run_script = step.get("run")
        if isinstance(run_script, str):
            assert "GEMINI_API_KEY" not in run_script
            match = re.search(r"\bpytest\s+(\S+)", run_script)
            if match:
                pytest_targets.append(match.group(1))

        uses = step.get("uses")
        if isinstance(uses, str) and uses.startswith("actions/upload-artifact@"):
            step_with = step.get("with") or {}
            if isinstance(step_with, dict) and isinstance(step_with.get("path"), str):
                artifact_paths.append(step_with["path"].strip())

    assert secret_refs == 1, "Expected exactly one SV_GEMINI_API_KEY step env mapping"
    assert raw.count("secrets.GEMINI_API_KEY") == 1, (
        "secrets.GEMINI_API_KEY must appear exactly once in live-eval.yml"
    )
    assert sv_live_values == ["1"], (
        f"Expected SV_LIVE == '1' on eval step, got {sv_live_values!r}"
    )
    assert pytest_targets == ["tests/live/test_vision_eval.py"], (
        f"Unexpected pytest targets in live-eval.yml: {pytest_targets!r}"
    )
    assert artifact_paths == ["eval-report.json"], (
        f"Unexpected artifact paths in live-eval.yml: {artifact_paths!r}"
    )


def test_release_workflow_policy() -> None:
    raw, doc = _load_workflow(WORKFLOWS_DIR / "release.yml")

    assert _triggers(doc) == {"push": {"tags": ["v*"]}}
    assert "secrets." not in raw, "release.yml must not reference secrets"

    for job_name, job in _iter_jobs(doc):
        perms = job.get("permissions")
        if isinstance(perms, dict):
            assert perms.get("contents") != "write", (
                f"release.yml:{job_name}: contents: write is forbidden"
            )

    build_job = doc["jobs"]["build-and-verify"]
    build_steps = [s for s in build_job.get("steps") or [] if isinstance(s, dict)]
    build_runs = [s["run"] for s in build_steps if isinstance(s.get("run"), str)]
    assert any("scripts/verify.py" in cmd for cmd in build_runs), (
        "release.yml build-and-verify must run scripts/verify.py"
    )
    assert any("uv build" in cmd for cmd in build_runs), (
        "release.yml build-and-verify must run uv build"
    )
    for cmd in build_runs:
        assert "github.ref_name" not in cmd, (
            "release.yml must reference github.ref_name only through env"
        )
    assert any(
        isinstance(s.get("env"), dict)
        and any("github.ref_name" in str(v) for v in s["env"].values())
        for s in build_steps
    ), "release.yml build-and-verify must pass github.ref_name through env"

    publish_job = doc["jobs"]["publish"]
    needs = publish_job.get("needs")
    needs_list = [needs] if isinstance(needs, str) else list(needs or [])
    assert "build-and-verify" in needs_list

    env_value = publish_job.get("environment")
    env_name = env_value.get("name") if isinstance(env_value, dict) else env_value
    assert env_name == "pypi"
    assert publish_job.get("permissions") == {"id-token": "write"}

    publish_steps = [
        s
        for s in publish_job.get("steps") or []
        if isinstance(s, dict)
        and isinstance(s.get("uses"), str)
        and s["uses"].startswith("pypa/gh-action-pypi-publish@")
    ]
    assert len(publish_steps) == 1
    publish_with = publish_steps[0].get("with") or {}
    assert isinstance(publish_with, dict)
    for forbidden_key in ("password", "user", "token"):
        assert forbidden_key not in publish_with, (
            f"release.yml publish step must not set {forbidden_key!r}"
        )

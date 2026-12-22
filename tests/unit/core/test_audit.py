"""Unit tests for JSONL audit records and pluggable sinks."""

from __future__ import annotations

import dataclasses
import json
import logging
from pathlib import Path

import pytest

from stealth_verify.contracts import SessionMode, Status
from stealth_verify.core.audit import (
    AuditRecord,
    CallbackAuditSink,
    FileAuditSink,
    LoggingAuditSink,
    write_all,
)
from stealth_verify.core.redaction import hash_answer

_REQUIRED_FIELDS = {
    "timestamp",
    "audit_id",
    "domain",
    "plugin",
    "policy_decision",
    "policy_reason",
    "status",
    "error_code",
    "attempts",
    "vision_calls",
    "model",
    "sb_version",
    "session_mode",
    "answer_hashes",
    "ambiguous_plugins",
}

_FORBIDDEN_FIELD_TOKENS = ("image", "cookie", "url", "screenshot", "secret", "key")


def _make_record(**overrides: object) -> AuditRecord:
    base: dict[str, object] = {
        "timestamp": "2026-12-22T08:30:00.123456Z",
        "audit_id": "audit-12345",
        "domain": "portal.example.com",
        "plugin": "visual_qa",
        "policy_decision": "allowed",
        "policy_reason": "Allowed plugin visual_qa on domain portal.example.com",
        "status": Status.SOLVED,
        "error_code": None,
        "attempts": 1,
        "vision_calls": 1,
        "model": "dummy-vision-model",
        "sb_version": "4.60.4",
        "session_mode": SessionMode.CDP,
        "answer_hashes": (hash_answer("Mavi99214"),),
        "ambiguous_plugins": ("other_plugin",),
    }
    base.update(overrides)
    return AuditRecord(**base)  # type: ignore[arg-type]


def test_record_has_required_fields_and_no_sensitive_fields() -> None:
    field_names = {field.name for field in dataclasses.fields(AuditRecord)}
    assert _REQUIRED_FIELDS.issubset(field_names)
    for name in field_names:
        assert not any(token in name for token in _FORBIDDEN_FIELD_TOKENS)
        assert name != "answer" and name != "answers"


def test_to_json_is_single_line_deterministic_sorted_and_utf8() -> None:
    record = _make_record(policy_reason="doğrulama izni verildi")
    first = record.to_json()
    second = record.to_json()

    assert first == second
    assert "\n" not in first
    assert "\r" not in first
    assert "doğrulama izni verildi" in first
    assert ": " not in first
    assert ", " not in first

    parsed = json.loads(first)
    assert list(parsed.keys()) == sorted(parsed.keys())
    assert set(parsed.keys()) == _REQUIRED_FIELDS


def test_to_json_serializes_enum_values_as_strings() -> None:
    solved = json.loads(_make_record().to_json())
    assert solved["status"] == "solved"
    assert solved["session_mode"] == "cdp"

    none_mode = json.loads(
        _make_record(status=Status.BLOCKED, session_mode=None).to_json()
    )
    assert none_mode["status"] == "blocked"
    assert none_mode["session_mode"] is None


def test_record_with_hashed_answer_contains_no_raw_answer() -> None:
    raw_answer = "SuperSecretAnswer99214"
    digest = hash_answer(raw_answer)
    record = _make_record(answer_hashes=(digest,))
    serialized = record.to_json()

    assert raw_answer not in serialized
    assert digest in serialized


def test_file_audit_sink_appends_valid_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "audit.jsonl"
    sink = FileAuditSink(log_path)
    first = _make_record(audit_id="audit-1")
    second = _make_record(audit_id="audit-2", status=Status.FAILED)

    sink.write(first)
    sink.write(second)

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["audit_id"] == "audit-1"
    assert json.loads(lines[1])["audit_id"] == "audit-2"
    assert json.loads(lines[1])["status"] == "failed"


def test_file_audit_sink_mkdir_parents_flag(tmp_path: Path) -> None:
    nested = tmp_path / "missing" / "sub" / "audit.jsonl"
    no_mkdir_sink = FileAuditSink(nested)
    with pytest.raises(FileNotFoundError):
        no_mkdir_sink.write(_make_record())

    mkdir_sink = FileAuditSink(nested, mkdir_parents=True)
    mkdir_sink.write(_make_record())
    assert nested.exists()
    assert len(nested.read_text(encoding="utf-8").splitlines()) == 1


def test_logging_audit_sink_emits_via_caplog(caplog: pytest.LogCaptureFixture) -> None:
    record = _make_record(audit_id="audit-log-1")
    sink = LoggingAuditSink(logger_name="stealth_verify.audit.test", level=logging.INFO)

    with caplog.at_level(logging.INFO, logger="stealth_verify.audit.test"):
        sink.write(record)

    assert len(caplog.records) == 1
    assert caplog.records[0].levelno == logging.INFO
    assert caplog.records[0].getMessage() == record.to_json()


def test_callback_audit_sink_receives_record() -> None:
    received: list[AuditRecord] = []
    sink = CallbackAuditSink(received.append)
    record = _make_record(audit_id="audit-cb-1")

    sink.write(record)

    assert received == [record]


def test_write_all_survives_raising_sink_without_logging_record_contents(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_reason = "sensitive-reason-token-xyz"
    record = _make_record(
        audit_id="audit-unique-secret-id",
        domain="secret-portal.internal",
        policy_reason=secret_reason,
        answer_hashes=("sha256:deadbeef",),
    )

    class ExplodingSink:
        def write(self, rec: AuditRecord) -> None:
            raise RuntimeError(f"boom {rec.audit_id} {rec.domain}")

    received: list[AuditRecord] = []
    sinks = [ExplodingSink(), CallbackAuditSink(received.append)]

    with caplog.at_level(logging.WARNING, logger="stealth_verify.core.audit"):
        write_all(sinks, record)

    assert received == [record]
    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert "ExplodingSink" in message
    assert "RuntimeError" in message
    assert "audit-unique-secret-id" not in message
    assert "secret-portal.internal" not in message
    assert secret_reason not in message
    assert "sha256:deadbeef" not in message
    assert "boom" not in message

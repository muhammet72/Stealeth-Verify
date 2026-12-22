"""JSONL audit record and pluggable audit sinks."""

from __future__ import annotations

import json
import logging
import os
import threading
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path
from typing import Literal, Protocol

from stealth_verify.contracts import SessionMode, Status

logger = logging.getLogger(__name__)

PolicyDecisionLabel = Literal["allowed", "denied", "not_evaluated"]


@dataclass(frozen=True)
class AuditRecord:
    """Single-line JSONL audit record emitted for every ``verify()`` call.

    Stores no image bytes, raw answer text, cookies, or full URLs. Answers are
    recorded only as hashes produced by ``core.redaction.hash_answer``.
    """

    timestamp: str
    audit_id: str
    domain: str
    plugin: str | None
    policy_decision: PolicyDecisionLabel
    policy_reason: str | None
    status: Status
    error_code: str | None
    attempts: int
    vision_calls: int
    model: str | None
    sb_version: str
    session_mode: SessionMode | None
    answer_hashes: tuple[str, ...] = ()
    ambiguous_plugins: tuple[str, ...] = ()

    def to_json(self) -> str:
        """Serialize the record as a deterministic single-line JSON string."""
        payload = {
            key: (value.value if isinstance(value, Enum) else value)
            for key, value in asdict(self).items()
        }
        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )


class AuditSink(Protocol):
    """Protocol implemented by audit log destinations."""

    def write(self, record: AuditRecord) -> None:
        """Write a single ``AuditRecord``."""
        ...


class FileAuditSink:
    """Append JSONL audit records to a UTF-8 file with a per-instance lock."""

    def __init__(
        self,
        path: str | os.PathLike[str],
        mkdir_parents: bool = False,
    ) -> None:
        self._path = Path(path)
        self._mkdir_parents = mkdir_parents
        self._lock = threading.Lock()

    def write(self, record: AuditRecord) -> None:
        """Append ``record.to_json()`` followed by a newline."""
        line = record.to_json() + "\n"
        with self._lock:
            if self._mkdir_parents:
                self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(line)


class LoggingAuditSink:
    """Emit each JSONL audit record via stdlib ``logging``."""

    def __init__(
        self,
        logger_name: str = "stealth_verify.audit",
        level: int = logging.INFO,
    ) -> None:
        self._logger = logging.getLogger(logger_name)
        self._level = level

    def write(self, record: AuditRecord) -> None:
        """Log ``record.to_json()`` at the configured level."""
        self._logger.log(self._level, "%s", record.to_json())


class CallbackAuditSink:
    """Forward each ``AuditRecord`` to a host-supplied callable."""

    def __init__(self, fn: Callable[[AuditRecord], None]) -> None:
        self._fn = fn

    def write(self, record: AuditRecord) -> None:
        """Invoke the configured callback with ``record``."""
        self._fn(record)


def write_all(sinks: Iterable[AuditSink], record: AuditRecord) -> None:
    """Write ``record`` to every sink without letting a failing sink stop others.

    Logs only the sink class name and exception type on failure, never record
    contents or exception message text.
    """
    for sink in sinks:
        try:
            sink.write(record)
        except Exception as exc:
            logger.warning(
                "Audit sink %s failed with %s",
                type(sink).__name__,
                type(exc).__name__,
            )


__all__ = [
    "AuditRecord",
    "AuditSink",
    "CallbackAuditSink",
    "FileAuditSink",
    "LoggingAuditSink",
    "PolicyDecisionLabel",
    "write_all",
]

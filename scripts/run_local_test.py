#!/usr/bin/env python3
"""Manual interactive runner for multi-layer verification tests on https://ekapv2.kik.gov.tr/ekap/search .

This script is intended to be run manually by the user from a https://ekapv2.kik.gov.tr/ekap/search terminal
against a user-owned  web application (default: ``https://ekapv2.kik.gov.tr/ekap/search``).
It performs zero-hint auto-discovery (``hint=None``) in a loop until
``Status.NOT_DETECTED`` is returned for each step, and then pauses so the user
can advance to Step 2, Step 3, etc. inside the open browser window.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

from stealth_verify import (
    FileAuditSink,
    LoggingAuditSink,
    Settings,
    Status,
    StealthVerifier,
    VerificationResult,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options for the manual  test runner."""
    parser = argparse.ArgumentParser(
        description=(
            "Run StealthVerifier interactively against a  test server "
            "with consecutive multi-layer detection."
        )
    )
    parser.add_argument(
        "--url",
        default="https://ekapv2.kik.gov.tr/ekap/search",
        help="Target  URL to open (default: https://ekapv2.kik.gov.tr/ekap/search).",
    )
    parser.add_argument(
        "--max-layers",
        type=int,
        default=5,
        help="Maximum consecutive verification layers per step (default: 5).",
    )
    parser.add_argument(
        "--settle",
        type=float,
        default=1.5,
        help=(
            "Seconds to wait after page load and after each SOLVED layer "
            "before re-scanning (default: 1.5)."
        ),
    )
    parser.add_argument(
        "--audit-file",
        type=Path,
        default=Path("logs/localhost_audit.jsonl"),
        help=(
            "Path for JSONL audit logs (default: logs/localhost_audit.jsonl, "
            "gitignored)."
        ),
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run Chrome in headless mode (default: visible browser window).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run Step 1 only and exit instead of waiting for further steps.",
    )
    return parser.parse_args(argv)


def verify_all_layers(
    verifier: StealthVerifier,
    sb: Any,
    *,
    step_name: str,
    max_layers: int,
    settle_seconds: float,
) -> tuple[bool, list[VerificationResult]]:
    """Run zero-hint verification repeatedly until no challenge remains.

    Returns ``(ok, results)`` where ``ok`` is ``True`` only when
    ``Status.NOT_DETECTED`` is reached within ``max_layers``.
    """
    results: list[VerificationResult] = []

    for layer in range(1, max_layers + 1):
        result = verifier.verify(sb)
        results.append(result)

        print(
            f"[{step_name} | Layer {layer}] "
            f"status={result.status.value} "
            f"type={result.challenge_type.value} "
            f"plugin={result.plugin} "
            f"attempts={result.attempts} "
            f"elapsed={result.elapsed_time:.2f}s "
            f"vision_calls={result.vision_calls} "
            f"error={result.error_code} "
            f"audit_id={result.audit_id}"
        )

        if result.status is Status.NOT_DETECTED:
            print(f"[{step_name}] Clear: no further challenge detected.")
            return (True, results)

        if result.status is Status.SOLVED:
            if settle_seconds > 0:
                sb.sleep(settle_seconds)
            continue

        print(
            f"[{step_name}] Stopped on layer {layer}: "
            f"{result.status.value} ({result.error_code}) - {result.error_message} "
            f"[audit_id={result.audit_id}]"
        )
        return (False, results)

    print(
        f"[{step_name}] Warning: still detecting a challenge after {max_layers} layers."
    )
    return (False, results)


def main(argv: list[str] | None = None) -> int:
    """Launch Chrome via SeleniumBase and run interactive multi-layer checks."""
    args = parse_args(argv)
    if args.max_layers < 1:
        print("Error: --max-layers must be >= 1.", file=sys.stderr)
        return 2
    if args.settle < 0:
        print("Error: --settle must be >= 0.", file=sys.stderr)
        return 2

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    from seleniumbase import SB

    verifier = StealthVerifier(
        settings=Settings(),
        audit_sinks=(
            LoggingAuditSink(),
            FileAuditSink(args.audit_file, mkdir_parents=True),
        ),
    )

    print(f"Opening {args.url} (headless={args.headless})")
    print(f"Audit log: {args.audit_file}")

    with SB(uc=True, headless=args.headless) as sb:
        sb.open(args.url)
        if args.settle > 0:
            sb.sleep(args.settle)

        step_number = 1
        ok, _ = verify_all_layers(
            verifier,
            sb,
            step_name=f"Step-{step_number}",
            max_layers=args.max_layers,
            settle_seconds=args.settle,
        )

        if args.once:
            return 0 if ok else 1

        # Optional scripted flow example (replace interactive loop if desired):
        #   sb.click("#next-step-button")
        #   sb.sleep(args.settle)
        #   verify_all_layers(
        #       verifier,
        #       sb,
        #       step_name="Step-2",
        #       max_layers=args.max_layers,
        #       settle_seconds=args.settle,
        #   )
        while True:
            step_number += 1
            try:
                user_input = input(
                    f"\nPerform your next action in Chrome, then press Enter "
                    f"to run Step-{step_number} (or type 'q' to quit): "
                )
            except (EOFError, KeyboardInterrupt):
                print("\nExiting interactive runner.")
                break

            if user_input.strip().lower() in {"q", "quit", "exit"}:
                print("Exiting interactive runner.")
                break

            if args.settle > 0:
                sb.sleep(args.settle)

            ok, _ = verify_all_layers(
                verifier,
                sb,
                step_name=f"Step-{step_number}",
                max_layers=args.max_layers,
                settle_seconds=args.settle,
            )

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

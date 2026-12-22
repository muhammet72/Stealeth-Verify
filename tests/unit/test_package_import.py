"""Smoke tests verifying the package and all layer subpackages import cleanly."""

from __future__ import annotations

import importlib

import pytest

PACKAGES = (
    "stealth_verify",
    "stealth_verify.contracts",
    "stealth_verify.core",
    "stealth_verify.adapters",
    "stealth_verify.adapters.seleniumbase",
    "stealth_verify.providers",
    "stealth_verify.plugins",
)


@pytest.mark.parametrize("package_name", PACKAGES)
def test_package_imports_with_docstring(package_name: str) -> None:
    module = importlib.import_module(package_name)
    assert module.__doc__ is not None
    assert module.__doc__.strip() != ""

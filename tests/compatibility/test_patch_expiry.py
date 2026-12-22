"""Patch expiry and metadata contract tests for ``patches.ACTIVE_PATCHES``."""

from __future__ import annotations

import pytest

from stealth_verify.adapters.seleniumbase import patches

pytestmark = pytest.mark.compat


def test_active_patches_metadata_and_expiry_tests() -> None:
    assert isinstance(patches.ACTIVE_PATCHES, tuple)
    for patch in patches.ACTIVE_PATCHES:
        assert isinstance(patch, patches.Patch)
        assert patch.name.strip() != ""
        assert patch.upstream_url.startswith(patches.UPSTREAM_URL_PREFIX)
        # Validate that applies_to is a parseable version range spec.
        patches.version_in_range("0.0.0", patch.applies_to)
        expiry_name = f"test_expiry_{patch.name}"
        assert callable(globals().get(expiry_name)), (
            f"Missing expiry test function {expiry_name!r} for patch {patch.name!r}"
        )

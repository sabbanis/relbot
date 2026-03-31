"""Tests for version bump logic."""

import pytest

from relbot.config import VersioningConfig
from relbot.release.versioning import full_tag, next_version


def _cfg(**kwargs) -> VersioningConfig:  # type: ignore[no-untyped-def]
    return VersioningConfig(**kwargs)


def test_semver_patch_from_empty():
    cfg = _cfg(strategy="semver", bump="patch", tag_prefix="v")
    assert next_version(cfg, []) == "0.1.0"


def test_semver_patch_bump():
    cfg = _cfg(strategy="semver", bump="patch", tag_prefix="v")
    assert next_version(cfg, ["v1.2.3", "v1.0.0"]) == "1.2.4"


def test_semver_minor_bump():
    cfg = _cfg(strategy="semver", bump="minor", tag_prefix="v")
    assert next_version(cfg, ["v2.3.1"]) == "2.4.0"


def test_semver_major_bump():
    cfg = _cfg(strategy="semver", bump="major", tag_prefix="v")
    assert next_version(cfg, ["v1.0.0"]) == "2.0.0"


def test_semver_ignores_non_semver_tags():
    cfg = _cfg(strategy="semver", bump="patch", tag_prefix="v")
    assert next_version(cfg, ["not-a-version", "v1.2.3"]) == "1.2.4"


def test_version_override():
    cfg = _cfg(strategy="semver", bump="patch", tag_prefix="v")
    assert next_version(cfg, ["v1.2.3"], override="2.0.0") == "2.0.0"


def test_version_override_strips_prefix():
    cfg = _cfg(strategy="semver", bump="patch", tag_prefix="v")
    assert next_version(cfg, [], override="v3.0.0") == "3.0.0"


def test_calver_format():
    from unittest.mock import patch
    from datetime import datetime, timezone

    cfg = _cfg(strategy="calver", calver_format="%Y.%m.%d", tag_prefix="")
    fixed = datetime(2026, 3, 30, tzinfo=timezone.utc)
    with patch("relbot.release.versioning.datetime") as mock_dt:
        mock_dt.now.return_value = fixed
        result = next_version(cfg, [])
    assert result == "2026.03.30"


def test_full_tag():
    cfg = _cfg(tag_prefix="v")
    assert full_tag(cfg, "1.2.3") == "v1.2.3"


def test_manual_requires_override():
    cfg = _cfg(strategy="manual")
    with pytest.raises(ValueError, match="manual"):
        next_version(cfg, [])

"""Version bump logic supporting semver, calver, and manual strategies."""

from __future__ import annotations

from datetime import datetime, timezone

import semver

from relbot.config import VersioningConfig


def latest_tag_version(tags: list[str], prefix: str) -> semver.Version | None:
    """Return the highest semver from a list of tag strings, stripping *prefix*."""
    best: semver.Version | None = None
    for tag in tags:
        raw = tag.removeprefix(prefix)
        try:
            v = semver.Version.parse(raw)
        except ValueError:
            continue
        if best is None or v > best:
            best = v
    return best


def next_version(
    cfg: VersioningConfig,
    current_tags: list[str],
    override: str | None = None,
) -> str:
    """Compute the next version string based on strategy.

    Args:
        cfg: VersioningConfig from relbot.yaml.
        current_tags: All existing git tags on the repo.
        override: If provided, use this exact version (manual strategy or ad-hoc).

    Returns:
        Version string *without* the tag prefix, e.g. "1.2.3".
    """
    if override:
        return override.removeprefix(cfg.tag_prefix)

    if cfg.strategy == "manual":
        raise ValueError(
            "strategy=manual requires an explicit version override via --version"
        )

    if cfg.strategy == "calver":
        return datetime.now(tz=timezone.utc).strftime(cfg.calver_format)

    # semver
    current = latest_tag_version(current_tags, cfg.tag_prefix)
    if current is None:
        return "0.1.0"

    match cfg.bump:
        case "major":
            return str(current.bump_major())
        case "minor":
            return str(current.bump_minor())
        case _:
            return str(current.bump_patch())


def full_tag(cfg: VersioningConfig, version: str) -> str:
    """Return the full tag string, e.g. 'v1.2.3'."""
    return f"{cfg.tag_prefix}{version}"

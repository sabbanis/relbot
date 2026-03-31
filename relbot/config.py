"""Configuration loading and validation for relbot."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Trigger models
# ---------------------------------------------------------------------------


class ScheduleTrigger(BaseModel):
    """Cron-based or fixed-date schedule trigger."""

    type: Literal["schedule"] = "schedule"
    cron: str | None = None  # e.g. "0 9 * * 1"  (every Monday 09:00)
    date: str | None = None  # ISO-8601 one-shot date, e.g. "2026-04-01T09:00:00Z"
    timezone: str = "UTC"

    @field_validator("cron", "date", mode="before")
    @classmethod
    def at_least_one(cls, v: Any, info: Any) -> Any:  # noqa: ANN401
        return v


class IssueTrigger(BaseModel):
    """Fire a release when a GitHub issue matching criteria is closed/labeled."""

    type: Literal["issue"] = "issue"
    # All conditions below are ANDed together
    label: str | None = None          # issue must carry this label
    title_contains: str | None = None  # issue title must contain this string
    event: Literal["closed", "labeled"] = "closed"
    # If set, only issues in this list (by number) are considered
    issue_numbers: list[int] = Field(default_factory=list)


class ManualTrigger(BaseModel):
    """Ad-hoc release triggered via CLI or webhook POST."""

    type: Literal["manual"] = "manual"


TriggerConfig = ScheduleTrigger | IssueTrigger | ManualTrigger


# ---------------------------------------------------------------------------
# Versioning
# ---------------------------------------------------------------------------


class VersioningConfig(BaseModel):
    strategy: Literal["semver", "calver", "manual"] = "semver"
    # For semver: which component to bump by default
    bump: Literal["major", "minor", "patch"] = "patch"
    # For calver: format string, e.g. "%Y.%m.%d"
    calver_format: str = "%Y.%m.%d"
    # Prefix prepended to tag names, e.g. "v"
    tag_prefix: str = "v"


# ---------------------------------------------------------------------------
# Changelog
# ---------------------------------------------------------------------------


class ChangelogConfig(BaseModel):
    # Include commit messages in the changelog
    include_commits: bool = True
    # Enrich changelog by pulling PR body + comments
    include_pr_bodies: bool = True
    # Enrich changelog by fetching linked GitHub issues
    include_linked_issues: bool = True
    # Conventional-commit sections to group by (empty = flat list)
    sections: dict[str, str] = Field(
        default_factory=lambda: {
            "feat": "Features",
            "fix": "Bug Fixes",
            "perf": "Performance",
            "refactor": "Refactoring",
            "docs": "Documentation",
            "chore": "Chores",
            "ci": "CI/CD",
        }
    )
    # Jinja2 template path (relative to config file) or None for built-in
    template: str | None = None


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------


class SlackNotificationConfig(BaseModel):
    type: Literal["slack"] = "slack"
    webhook_url: str  # $ENV_VAR references are resolved at runtime
    channel: str | None = None
    mention_users: list[str] = Field(default_factory=list)


class EmailNotificationConfig(BaseModel):
    type: Literal["email"] = "email"
    smtp_host: str
    smtp_port: int = 587
    from_address: str
    to_addresses: list[str]
    use_tls: bool = True


class GitHubNotificationConfig(BaseModel):
    type: Literal["github"] = "github"
    # Post a comment on the triggering issue (if applicable)
    comment_on_trigger_issue: bool = True
    # Create a GitHub discussion announcing the release
    create_discussion: bool = False
    discussion_category: str = "Announcements"


NotificationConfig = SlackNotificationConfig | EmailNotificationConfig | GitHubNotificationConfig


# ---------------------------------------------------------------------------
# Top-level repo rule
# ---------------------------------------------------------------------------


class RepoRule(BaseModel):
    """A single release rule for one repository."""

    # "owner/repo"
    repo: str
    # Branch to release from
    branch: str = "main"
    triggers: list[TriggerConfig] = Field(default_factory=list)
    versioning: VersioningConfig = Field(default_factory=VersioningConfig)
    changelog: ChangelogConfig = Field(default_factory=ChangelogConfig)
    notifications: list[NotificationConfig] = Field(default_factory=list)
    # If True, create a GitHub pre-release
    prerelease: bool = False
    # Draft the release instead of publishing immediately
    draft: bool = False


# ---------------------------------------------------------------------------
# Root config
# ---------------------------------------------------------------------------


class RelBotConfig(BaseModel):
    github_token: str = Field(
        default="",
        description="GitHub PAT or App token. Can be set via RELBOT_GITHUB_TOKEN env var.",
    )
    # Webhook secret for validating incoming GitHub webhooks
    webhook_secret: str = Field(default="", description="RELBOT_WEBHOOK_SECRET")
    # Port for the webhook / API server
    server_port: int = 8080
    rules: list[RepoRule] = Field(default_factory=list)

    @classmethod
    def from_file(cls, path: Path) -> "RelBotConfig":
        raw = yaml.safe_load(path.read_text())
        return cls.model_validate(raw)

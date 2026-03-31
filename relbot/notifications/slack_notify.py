"""Slack webhook notification."""

from __future__ import annotations

import os

import httpx

from relbot.config import SlackNotificationConfig
from relbot.release.publisher import ReleaseResult


def notify_slack(cfg: SlackNotificationConfig, result: ReleaseResult) -> None:
    webhook_url = _resolve_env(cfg.webhook_url)

    mentions = " ".join(f"<@{u}>" for u in cfg.mention_users) if cfg.mention_users else ""
    text = (
        f"{mentions} 🚀 *{result.repo}* released *<{result.url}|{result.tag}>*"
        + (" _(draft)_" if result.draft else "")
        + (" _(pre-release)_" if result.prerelease else "")
    )

    blocks = [
        {"type": "section", "text": {"type": "mrkdwn", "text": text}},
        {"type": "divider"},
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Changelog*\n```{result.changelog[:2800]}```",
            },
        },
    ]

    payload: dict = {"blocks": blocks}
    if cfg.channel:
        payload["channel"] = cfg.channel

    resp = httpx.post(webhook_url, json=payload, timeout=10)
    resp.raise_for_status()


def _resolve_env(value: str) -> str:
    """If value looks like $VAR_NAME, resolve from environment."""
    if value.startswith("$"):
        return os.environ[value[1:]]
    return value

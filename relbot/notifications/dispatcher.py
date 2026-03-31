"""Dispatch notifications to all configured channels after a release."""

from __future__ import annotations

from github import Github
from rich.console import Console

from relbot.config import (
    EmailNotificationConfig,
    GitHubNotificationConfig,
    SlackNotificationConfig,
)
from relbot.release.publisher import ReleaseResult

console = Console(stderr=True)


def dispatch_notifications(
    gh: Github,
    result: ReleaseResult,
    notifications: list,  # list[NotificationConfig]
    trigger_issue_number: int | None = None,
) -> None:
    for cfg in notifications:
        try:
            if isinstance(cfg, SlackNotificationConfig):
                from relbot.notifications.slack_notify import notify_slack
                notify_slack(cfg, result)
                console.print("  [green]✓[/] Slack notification sent")

            elif isinstance(cfg, EmailNotificationConfig):
                from relbot.notifications.email_notify import notify_email
                notify_email(cfg, result)
                console.print("  [green]✓[/] Email notification sent")

            elif isinstance(cfg, GitHubNotificationConfig):
                from relbot.notifications.github_notify import notify_github
                notify_github(gh, cfg, result, trigger_issue_number)
                console.print("  [green]✓[/] GitHub notification sent")

        except Exception as exc:  # noqa: BLE001
            console.print(f"  [red]✗[/] Notification failed ({type(cfg).__name__}): {exc}")

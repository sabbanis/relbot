"""RelBot orchestrator: wires triggers → publisher → notifications."""

from __future__ import annotations

from collections.abc import Callable

from apscheduler.schedulers.background import BackgroundScheduler
from github import Github
from rich.console import Console

from relbot.config import IssueTrigger, ManualTrigger, RelBotConfig, RepoRule, ScheduleTrigger
from relbot.notifications.dispatcher import dispatch_notifications
from relbot.release.publisher import publish_release
from relbot.triggers.base import TriggerContext
from relbot.triggers.issue_trigger import IssueReleaseTrigger
from relbot.triggers.schedule_trigger import ScheduleReleaseTrigger

console = Console()


class RelBot:
    """Main bot that manages all rules and their triggers."""

    def __init__(self, cfg: RelBotConfig) -> None:
        self.cfg = cfg
        self.gh = Github(cfg.github_token)
        self._scheduler = BackgroundScheduler()
        # repo_full_name → list of IssueReleaseTrigger
        self._issue_triggers: dict[str, list[IssueReleaseTrigger]] = {}
        self._schedule_triggers: list[ScheduleReleaseTrigger] = []

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Register all triggers and start the scheduler."""
        console.print("[bold cyan]relbot[/] Starting…")
        for rule in self.cfg.rules:
            self._register_rule(rule)
        self._scheduler.start()
        console.print("[bold cyan]relbot[/] Ready.")

    def stop(self) -> None:
        self._scheduler.shutdown(wait=False)
        for triggers in self._issue_triggers.values():
            for t in triggers:
                t.teardown()
        console.print("[bold cyan]relbot[/] Stopped.")

    # ------------------------------------------------------------------
    # Webhook entry point (called by webhook server)
    # ------------------------------------------------------------------

    def handle_github_event(self, event: str, payload: dict) -> None:  # type: ignore[type-arg]
        if event != "issues":
            return
        repo_name = payload.get("repository", {}).get("full_name", "")
        for trigger in self._issue_triggers.get(repo_name, []):
            trigger.evaluate(payload)

    # ------------------------------------------------------------------
    # Ad-hoc / manual release
    # ------------------------------------------------------------------

    def release_now(
        self,
        repo_name: str,
        version_override: str | None = None,
        dry_run: bool = False,
    ) -> None:
        """Trigger an immediate release for *repo_name*."""
        rule = self._find_rule(repo_name)
        if rule is None:
            raise ValueError(f"No rule configured for repo: {repo_name}")
        ctx = TriggerContext(
            rule=rule,
            trigger_type="manual",
            version_override=version_override,
            dry_run=dry_run,
        )
        self._fire_release(ctx)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _register_rule(self, rule: RepoRule) -> None:
        callback: Callable[[TriggerContext], None] = self._fire_release

        for trigger_cfg in rule.triggers:
            if isinstance(trigger_cfg, ScheduleTrigger):
                t = ScheduleReleaseTrigger(self.gh, rule, trigger_cfg, self._scheduler)
                t.register(callback)
                self._schedule_triggers.append(t)

            elif isinstance(trigger_cfg, IssueTrigger):
                t2 = IssueReleaseTrigger(self.gh, rule, trigger_cfg)
                t2.register(callback)
                self._issue_triggers.setdefault(rule.repo, []).append(t2)

            elif isinstance(trigger_cfg, ManualTrigger):
                # Manual triggers are satisfied by explicit CLI/API calls
                pass

    def _fire_release(self, ctx: TriggerContext) -> None:
        try:
            result = publish_release(
                self.gh,
                ctx.rule,
                version_override=ctx.version_override,
                dry_run=ctx.dry_run,
            )
            dispatch_notifications(
                self.gh,
                result,
                ctx.rule.notifications,
                trigger_issue_number=ctx.issue_number,
            )
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]Release failed for {ctx.rule.repo}:[/] {exc}")
            raise

    def _find_rule(self, repo_name: str) -> RepoRule | None:
        for rule in self.cfg.rules:
            if rule.repo == repo_name:
                return rule
        return None

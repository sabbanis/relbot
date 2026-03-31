"""APScheduler-backed schedule trigger (cron or one-shot date)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from rich.console import Console

from relbot.config import RepoRule, ScheduleTrigger
from relbot.triggers.base import BaseTrigger, TriggerContext

console = Console(stderr=True)


class ScheduleReleaseTrigger(BaseTrigger):
    """Fires based on a cron expression or a fixed ISO-8601 datetime."""

    def __init__(
        self,
        gh,  # type: ignore[no-untyped-def]
        rule: RepoRule,
        trigger_cfg: ScheduleTrigger,
        scheduler: BackgroundScheduler,
    ) -> None:
        super().__init__(gh, rule)
        self._cfg = trigger_cfg
        self._scheduler = scheduler
        self._job_id: str | None = None

    def register(self, on_fire: Callable[[TriggerContext], None]) -> None:
        def _fire() -> None:
            console.print(
                f"[bold cyan]relbot[/] Schedule trigger fired for [bold]{self.rule.repo}[/]"
            )
            on_fire(
                TriggerContext(
                    rule=self.rule,
                    trigger_type="schedule",
                )
            )

        if self._cfg.cron:
            apscheduler_trigger = CronTrigger.from_crontab(
                self._cfg.cron,
                timezone=self._cfg.timezone,
            )
            job = self._scheduler.add_job(_fire, apscheduler_trigger)
            self._job_id = job.id
            console.print(
                f"  [dim]Registered cron trigger [{self._cfg.cron}] for {self.rule.repo}[/]"
            )
        elif self._cfg.date:
            run_date = datetime.fromisoformat(self._cfg.date).astimezone(timezone.utc)
            apscheduler_trigger = DateTrigger(run_date=run_date)
            job = self._scheduler.add_job(_fire, apscheduler_trigger)
            self._job_id = job.id
            console.print(
                f"  [dim]Registered one-shot trigger [{self._cfg.date}] for {self.rule.repo}[/]"
            )
        else:
            console.print(
                f"  [yellow]ScheduleTrigger for {self.rule.repo} has neither cron nor date — skipping[/]"
            )

    def teardown(self) -> None:
        if self._job_id:
            try:
                self._scheduler.remove_job(self._job_id)
            except Exception:  # noqa: BLE001
                pass

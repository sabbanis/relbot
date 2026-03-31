"""Issue-based trigger: fires when a matching GitHub issue is closed or labeled."""

from __future__ import annotations

from collections.abc import Callable

from relbot.config import IssueTrigger, RepoRule
from relbot.triggers.base import BaseTrigger, TriggerContext


class IssueReleaseTrigger(BaseTrigger):
    """Evaluated when the webhook server receives an 'issues' event."""

    def __init__(self, gh, rule: RepoRule, trigger_cfg: IssueTrigger) -> None:  # type: ignore[no-untyped-def]
        super().__init__(gh, rule)
        self._cfg = trigger_cfg
        self._callback: Callable[[TriggerContext], None] | None = None

    def register(self, on_fire: Callable[[TriggerContext], None]) -> None:
        # The callback is stored; the webhook handler calls evaluate() on events.
        self._callback = on_fire

    def teardown(self) -> None:
        self._callback = None

    def evaluate(self, payload: dict) -> None:  # type: ignore[type-arg]
        """Called by the webhook server with a raw GitHub issues event payload."""
        if self._callback is None:
            return

        action = payload.get("action", "")
        issue = payload.get("issue", {})

        # Check event type matches
        if self._cfg.event == "closed" and action != "closed":
            return
        if self._cfg.event == "labeled" and action != "labeled":
            return

        issue_number: int = issue.get("number", 0)

        # Filter by explicit issue numbers if configured
        if self._cfg.issue_numbers and issue_number not in self._cfg.issue_numbers:
            return

        # Filter by label
        if self._cfg.label:
            labels = [lb["name"] for lb in issue.get("labels", [])]
            if self._cfg.label not in labels:
                return

        # Filter by title substring
        if self._cfg.title_contains:
            title: str = issue.get("title", "")
            if self._cfg.title_contains.lower() not in title.lower():
                return

        # All conditions met — fire
        self._callback(
            TriggerContext(
                rule=self.rule,
                trigger_type="issue",
                issue_number=issue_number,
            )
        )

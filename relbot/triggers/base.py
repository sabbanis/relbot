"""Abstract base class for release triggers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from github import Github

from relbot.config import RepoRule


@dataclass
class TriggerContext:
    """Contextual data passed when a trigger fires."""

    rule: RepoRule
    trigger_type: str
    # For issue triggers: the issue number that caused the fire
    issue_number: int | None = None
    # Explicit version override (for ad-hoc releases)
    version_override: str | None = None
    dry_run: bool = False


class BaseTrigger(ABC):
    """Base class for all triggers."""

    def __init__(self, gh: Github, rule: RepoRule) -> None:
        self.gh = gh
        self.rule = rule

    @abstractmethod
    def register(self, on_fire: "TriggerCallback") -> None:
        """Register this trigger.  Calls *on_fire* when the trigger fires."""

    @abstractmethod
    def teardown(self) -> None:
        """Clean up any resources (jobs, listeners, …)."""


TriggerCallback = "Callable[[TriggerContext], None]"

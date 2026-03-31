"""Tests for IssueTrigger evaluation logic."""

from unittest.mock import MagicMock

import pytest

from relbot.config import IssueTrigger, RepoRule
from relbot.triggers.issue_trigger import IssueReleaseTrigger


def _make_trigger(event="closed", label=None, title_contains=None, issue_numbers=None):
    cfg = IssueTrigger(
        event=event,
        label=label,
        title_contains=title_contains,
        issue_numbers=issue_numbers or [],
    )
    rule = RepoRule(repo="myorg/myrepo")
    gh = MagicMock()
    trigger = IssueReleaseTrigger(gh, rule, cfg)
    callback = MagicMock()
    trigger.register(callback)
    return trigger, callback


def _payload(action="closed", number=42, title="Release 1.0", labels=None):
    return {
        "action": action,
        "issue": {
            "number": number,
            "title": title,
            "labels": [{"name": lb} for lb in (labels or [])],
        },
    }


def test_fires_on_close():
    trigger, cb = _make_trigger(event="closed")
    trigger.evaluate(_payload(action="closed"))
    cb.assert_called_once()


def test_does_not_fire_on_open():
    trigger, cb = _make_trigger(event="closed")
    trigger.evaluate(_payload(action="opened"))
    cb.assert_not_called()


def test_label_filter_matches():
    trigger, cb = _make_trigger(label="release-approved")
    trigger.evaluate(_payload(action="closed", labels=["release-approved", "bug"]))
    cb.assert_called_once()


def test_label_filter_rejects():
    trigger, cb = _make_trigger(label="release-approved")
    trigger.evaluate(_payload(action="closed", labels=["bug"]))
    cb.assert_not_called()


def test_title_filter_matches():
    trigger, cb = _make_trigger(title_contains="Release")
    trigger.evaluate(_payload(title="Release 2.0"))
    cb.assert_called_once()


def test_title_filter_rejects():
    trigger, cb = _make_trigger(title_contains="Release")
    trigger.evaluate(_payload(title="Fix typo in README"))
    cb.assert_not_called()


def test_issue_number_filter():
    trigger, cb = _make_trigger(issue_numbers=[10, 20])
    trigger.evaluate(_payload(number=10))
    cb.assert_called_once()
    cb.reset_mock()
    trigger.evaluate(_payload(number=99))
    cb.assert_not_called()


def test_labeled_event():
    trigger, cb = _make_trigger(event="labeled", label="release-approved")
    trigger.evaluate(_payload(action="labeled", labels=["release-approved"]))
    cb.assert_called_once()

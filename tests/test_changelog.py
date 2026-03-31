"""Tests for changelog entry extraction utilities."""

from relbot.release.changelog import _extract_issue_numbers, _parse_cc_type


def test_extract_closes():
    nums = _extract_issue_numbers("Closes #42 and fixes #100")
    assert 42 in nums
    assert 100 in nums


def test_extract_plain_ref():
    nums = _extract_issue_numbers("See #7 for context")
    assert 7 in nums


def test_no_duplicates():
    nums = _extract_issue_numbers("Fixes #10, closes #10")
    assert nums.count(10) == 1


def test_cc_type_feat():
    assert _parse_cc_type("feat(auth): add OAuth support") == "feat"


def test_cc_type_fix():
    assert _parse_cc_type("fix: correct null pointer") == "fix"


def test_cc_type_none():
    assert _parse_cc_type("Update README") is None


def test_cc_type_breaking():
    assert _parse_cc_type("feat!: drop Python 3.9") == "feat"

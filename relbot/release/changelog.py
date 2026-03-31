"""Changelog generation: commits → PRs → linked issues → rendered markdown."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from github import Github
from github.GithubException import UnknownObjectException
from rich.console import Console

from relbot.config import ChangelogConfig

if TYPE_CHECKING:
    from github.Repository import Repository

console = Console(stderr=True)

# Matches "Fixes #123", "Closes #456", "Resolves #789" etc. in PR bodies / commits
_ISSUE_REF_RE = re.compile(
    r"(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*#(\d+)", re.IGNORECASE
)
# Also plain "#123" references
_PLAIN_REF_RE = re.compile(r"(?<![/\w])#(\d+)")

# Conventional-commit prefix: "feat(scope): description"
_CC_RE = re.compile(r"^(\w+)(?:\([^)]+\))?!?:\s*(.+)")


@dataclass
class ChangeEntry:
    sha: str
    message: str
    pr_number: int | None = None
    pr_title: str | None = None
    pr_body: str | None = None
    pr_url: str | None = None
    author: str | None = None
    linked_issue_numbers: list[int] = field(default_factory=list)
    linked_issue_titles: dict[int, str] = field(default_factory=dict)
    cc_type: str | None = None  # "feat", "fix", …


def _extract_issue_numbers(text: str) -> list[int]:
    closing = [int(m) for m in _ISSUE_REF_RE.findall(text)]
    plain = [int(m) for m in _PLAIN_REF_RE.findall(text)]
    seen: set[int] = set()
    result: list[int] = []
    for n in closing + plain:
        if n not in seen:
            seen.add(n)
            result.append(n)
    return result


def _parse_cc_type(message: str) -> str | None:
    m = _CC_RE.match(message.split("\n")[0].strip())
    return m.group(1).lower() if m else None


def build_changelog(
    gh: Github,
    repo_name: str,
    since_tag: str | None,
    cfg: ChangelogConfig,
) -> tuple[str, list[ChangeEntry]]:
    """Build changelog markdown between *since_tag* and HEAD.

    Returns (markdown_text, list_of_entries).
    """
    repo: Repository = gh.get_repo(repo_name)

    # --- Collect commits since last tag ---
    if since_tag:
        try:
            comparison = repo.compare(since_tag, repo.default_branch)
            commits = list(comparison.commits)
        except UnknownObjectException:
            console.print(f"[yellow]Tag {since_tag!r} not found, using all commits[/]")
            commits = list(repo.get_commits())
    else:
        commits = list(repo.get_commits())

    console.print(f"[dim]Processing {len(commits)} commits…[/]")

    entries: list[ChangeEntry] = []

    for commit in commits:
        msg = commit.commit.message.strip()
        author = (
            commit.author.login
            if commit.author
            else commit.commit.author.name
        )
        entry = ChangeEntry(
            sha=commit.sha[:8],
            message=msg.split("\n")[0],
            author=author,
            cc_type=_parse_cc_type(msg),
        )

        # Resolve PR associated with this commit
        if cfg.include_pr_bodies or cfg.include_linked_issues:
            prs = list(commit.get_pulls())
            if prs:
                pr = prs[0]
                entry.pr_number = pr.number
                entry.pr_title = pr.title
                entry.pr_url = pr.html_url
                if cfg.include_pr_bodies:
                    entry.pr_body = pr.body or ""

                issue_numbers = _extract_issue_numbers(pr.body or "")
                # Also scan PR comments
                for comment in pr.get_issue_comments():
                    issue_numbers += _extract_issue_numbers(comment.body or "")
                entry.linked_issue_numbers = list(dict.fromkeys(issue_numbers))

        # Also pull issue refs directly from the commit message
        if cfg.include_linked_issues:
            extra = _extract_issue_numbers(msg)
            all_nums = list(
                dict.fromkeys(entry.linked_issue_numbers + extra)
            )
            entry.linked_issue_numbers = all_nums

        # Fetch issue titles
        if cfg.include_linked_issues and entry.linked_issue_numbers:
            for num in entry.linked_issue_numbers:
                try:
                    issue = repo.get_issue(num)
                    entry.linked_issue_titles[num] = issue.title
                except UnknownObjectException:
                    pass

        entries.append(entry)

    markdown = _render_markdown(entries, cfg, repo_name)
    return markdown, entries


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

_DEFAULT_TEMPLATE = """\
## What's Changed

{% for section_key, section_title in sections.items() %}
{% set group = entries | selectattr("cc_type", "equalto", section_key) | list %}
{% if group %}
### {{ section_title }}
{% for e in group %}
{{ entry_line(e) }}
{% endfor %}
{% endif %}
{% endfor %}
{% set uncategorized = entries | rejectattr("cc_type") | list %}
{% if uncategorized %}
### Other Changes
{% for e in uncategorized %}
{{ entry_line(e) }}
{% endfor %}
{% endif %}
"""


def _render_markdown(
    entries: list[ChangeEntry],
    cfg: ChangelogConfig,
    repo_name: str,
) -> str:
    from jinja2 import Environment, BaseLoader

    def entry_line(e: ChangeEntry) -> str:
        base = e.pr_title or e.message
        line = f"- {base}"
        if e.pr_number and e.pr_url:
            line += f" ([#{e.pr_number}]({e.pr_url}))"
        if e.author:
            line += f" — @{e.author}"
        if e.linked_issue_numbers:
            refs = []
            for num in e.linked_issue_numbers:
                title = e.linked_issue_titles.get(num, "")
                ref = f"[#{num}](https://github.com/{repo_name}/issues/{num})"
                if title:
                    ref += f" _{title}_"
                refs.append(ref)
            line += "\n  - Related issues: " + ", ".join(refs)
        return line

    if cfg.sections:
        sections = cfg.sections
    else:
        sections = {}

    env = Environment(loader=BaseLoader())  # type: ignore[call-arg]
    env.globals["entry_line"] = entry_line
    env.filters["selectattr"] = _selectattr
    env.filters["rejectattr"] = _rejectattr

    template_src = _DEFAULT_TEMPLATE
    if cfg.template:
        from pathlib import Path

        template_src = Path(cfg.template).read_text()

    tmpl = env.from_string(template_src)
    return tmpl.render(entries=entries, sections=sections).strip()


def _selectattr(iterable: list[ChangeEntry], attr: str, equalto: str) -> list[ChangeEntry]:  # type: ignore[misc]
    return [e for e in iterable if getattr(e, attr, None) == equalto]


def _rejectattr(iterable: list[ChangeEntry], attr: str) -> list[ChangeEntry]:  # type: ignore[misc]
    return [e for e in iterable if not getattr(e, attr, None)]

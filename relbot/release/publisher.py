"""Core release publisher: tag → GitHub release → notify."""

from __future__ import annotations

from dataclasses import dataclass

from github import Github
from github.GithubException import GithubException
from rich.console import Console

from relbot.config import RepoRule, VersioningConfig
from relbot.release.changelog import build_changelog
from relbot.release.versioning import full_tag, next_version

console = Console()


@dataclass
class ReleaseResult:
    repo: str
    tag: str
    version: str
    url: str
    changelog: str
    draft: bool
    prerelease: bool


def publish_release(
    gh: Github,
    rule: RepoRule,
    version_override: str | None = None,
    dry_run: bool = False,
) -> ReleaseResult:
    """Create a GitHub release for *rule.repo*.

    Steps:
    1. Determine next version.
    2. Build changelog since last release tag.
    3. Create tag + GitHub release.
    4. Return result (caller is responsible for notifications).
    """
    repo = gh.get_repo(rule.repo)

    # Existing tags
    tags = [t.name for t in repo.get_tags()]

    version = next_version(rule.versioning, tags, override=version_override)
    tag = full_tag(rule.versioning, version)

    console.print(f"[bold cyan]relbot[/] Publishing [bold]{rule.repo}[/] → [green]{tag}[/]")

    # Find previous tag for changelog range
    previous_tag: str | None = tags[0] if tags else None

    changelog_md, _entries = build_changelog(
        gh,
        repo_name=rule.repo,
        since_tag=previous_tag,
        cfg=rule.changelog,
    )

    release_name = f"Release {tag}"

    if dry_run:
        console.print("[yellow]Dry-run mode — skipping GitHub API write calls.[/]")
        console.print(f"\n[dim]{changelog_md}[/]")
        return ReleaseResult(
            repo=rule.repo,
            tag=tag,
            version=version,
            url=f"https://github.com/{rule.repo}/releases/tag/{tag}",
            changelog=changelog_md,
            draft=rule.draft,
            prerelease=rule.prerelease,
        )

    try:
        # Create a lightweight tag on the default branch HEAD
        branch_ref = repo.get_branch(rule.branch)
        sha = branch_ref.commit.sha
        repo.create_git_ref(ref=f"refs/tags/{tag}", sha=sha)
        console.print(f"  [dim]Created tag {tag} @ {sha[:8]}[/]")
    except GithubException as exc:
        if exc.status == 422:  # tag already exists
            console.print(f"  [yellow]Tag {tag} already exists, skipping tag creation[/]")
        else:
            raise

    release = repo.create_git_release(
        tag=tag,
        name=release_name,
        message=changelog_md,
        draft=rule.draft,
        prerelease=rule.prerelease,
    )

    console.print(f"  [green]Release created:[/] {release.html_url}")

    return ReleaseResult(
        repo=rule.repo,
        tag=tag,
        version=version,
        url=release.html_url,
        changelog=changelog_md,
        draft=rule.draft,
        prerelease=rule.prerelease,
    )

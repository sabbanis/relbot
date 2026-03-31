"""GitHub-native notifications: issue comments, discussions."""

from __future__ import annotations

from github import Github

from relbot.config import GitHubNotificationConfig
from relbot.release.publisher import ReleaseResult


def notify_github(
    gh: Github,
    cfg: GitHubNotificationConfig,
    result: ReleaseResult,
    trigger_issue_number: int | None = None,
) -> None:
    repo = gh.get_repo(result.repo)

    if cfg.comment_on_trigger_issue and trigger_issue_number:
        issue = repo.get_issue(trigger_issue_number)
        body = (
            f"🚀 **Release [{result.tag}]({result.url}) has been published!**\n\n"
            f"This release was triggered by this issue being {('closed' if not result.draft else 'updated')}.\n\n"
            f"### Changelog\n\n{result.changelog}"
        )
        issue.create_comment(body)

    if cfg.create_discussion:
        # GitHub Discussions API requires GraphQL — use httpx
        import httpx

        token = gh.get_user().login  # just to validate; token is in auth header
        _create_discussion(gh, repo.full_name, cfg, result)


def _create_discussion(gh: Github, repo_name: str, cfg: GitHubNotificationConfig, result: ReleaseResult) -> None:
    import httpx

    # Resolve repo/category node IDs via GraphQL
    headers = {
        "Authorization": f"Bearer {gh._Github__requester._Requester__authorizationHeader.split(' ')[1]}",
        "Content-Type": "application/json",
    }

    query = """
    query($owner: String!, $name: String!) {
      repository(owner: $owner, name: $name) {
        id
        discussionCategories(first: 20) {
          nodes { id name }
        }
      }
    }
    """
    owner, name = repo_name.split("/", 1)
    resp = httpx.post(
        "https://api.github.com/graphql",
        headers=headers,
        json={"query": query, "variables": {"owner": owner, "name": name}},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()["data"]["repository"]
    repo_id = data["id"]
    category_id = next(
        (c["id"] for c in data["discussionCategories"]["nodes"] if c["name"] == cfg.discussion_category),
        None,
    )
    if not category_id:
        return

    mutation = """
    mutation($repoId: ID!, $categoryId: ID!, $title: String!, $body: String!) {
      createDiscussion(input: {
        repositoryId: $repoId
        categoryId: $categoryId
        title: $title
        body: $body
      }) {
        discussion { url }
      }
    }
    """
    httpx.post(
        "https://api.github.com/graphql",
        headers=headers,
        json={
            "query": mutation,
            "variables": {
                "repoId": repo_id,
                "categoryId": category_id,
                "title": f"Released: {result.tag}",
                "body": f"[View release]({result.url})\n\n{result.changelog}",
            },
        },
        timeout=15,
    ).raise_for_status()

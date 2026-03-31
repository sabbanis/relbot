# relbot

Automated GitHub release bot with flexible triggers, rich changelog generation, and multi-channel notifications.

## Features

| Capability | Details |
|---|---|
| **Scheduled releases** | Cron expressions (`0 9 * * 1`) or one-shot ISO-8601 dates |
| **Issue-based triggers** | Fire a release when a labeled issue is closed or labeled |
| **Ad-hoc releases** | CLI (`relbot release owner/repo`) or REST API |
| **Changelog generation** | Pulls commit messages, PR bodies/comments, and all linked GitHub issues |
| **Versioning** | SemVer (major/minor/patch auto-bump), CalVer (`%Y.%m.%d`), or manual |
| **Notifications** | Slack webhook, SMTP email, GitHub issue comments, GitHub Discussions |

## Quick start

```bash
# Install
pip install -e .

# Copy and fill in config
cp config/relbot.yaml relbot.yaml
export RELBOT_GITHUB_TOKEN=ghp_...

# Validate config
relbot validate

# Preview changelog without publishing
relbot changelog owner/repo

# Publish immediately (ad-hoc)
relbot release owner/repo --version 1.2.3

# Dry run
relbot release owner/repo --dry-run

# Start webhook server + scheduler
relbot serve
```

## Configuration

`relbot.yaml` drives everything. See [`config/relbot.yaml`](config/relbot.yaml) for a fully annotated example with all three rule types.

### Trigger types

#### `schedule` — cron or one-shot date

```yaml
triggers:
  - type: schedule
    cron: "0 9 * * 1"   # every Monday 09:00 UTC
    timezone: "America/Los_Angeles"
```

```yaml
triggers:
  - type: schedule
    date: "2026-06-01T09:00:00Z"   # one-shot
```

#### `issue` — GitHub issue event

```yaml
triggers:
  - type: issue
    event: closed          # or "labeled"
    label: release-approved
    title_contains: Release   # optional substring match
    issue_numbers: [42]        # optional allowlist
```

To receive issue events, configure a GitHub webhook pointing at:
```
http://your-host:8080/webhook/github
```
with content type `application/json` and the `Issues` event checked.

#### `manual` — CLI / REST API

```yaml
triggers:
  - type: manual
```

```bash
# CLI
relbot release owner/repo

# REST
curl -X POST http://localhost:8080/release/owner/repo?version=1.2.4
```

### Versioning strategies

| Strategy | Config | Result |
|---|---|---|
| `semver` | `bump: patch` | `1.2.3` → `1.2.4` |
| `semver` | `bump: minor` | `1.2.3` → `1.3.0` |
| `semver` | `bump: major` | `1.2.3` → `2.0.0` |
| `calver` | `calver_format: "%Y.%m.%d"` | `2026.03.30` |
| `manual` | — | Requires `--version` flag |

### Changelog enrichment

relbot builds a structured changelog by:

1. Listing commits between the last tag and `HEAD`
2. For each commit, finding the associated PR
3. Extracting `Fixes #N` / `Closes #N` / `#N` references from PR bodies and comments
4. Fetching the title of each linked issue
5. Rendering everything into grouped markdown (conventional-commit sections)

### Notifications

```yaml
notifications:
  - type: slack
    webhook_url: "$SLACK_WEBHOOK_URL"
    channel: "#releases"
    mention_users: ["U012AB3CD"]

  - type: email
    smtp_host: smtp.example.com
    from_address: relbot@example.com
    to_addresses: [team@example.com]

  - type: github
    comment_on_trigger_issue: true   # posts changelog on the triggering issue
    create_discussion: true
    discussion_category: Announcements
```

## Running with Docker

```bash
docker build -t relbot .
docker run -e RELBOT_GITHUB_TOKEN=ghp_... \
           -e RELBOT_WEBHOOK_SECRET=secret \
           -p 8080:8080 \
           -v $(pwd)/relbot.yaml:/app/config/relbot.yaml \
           relbot
```

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check relbot tests
mypy relbot
```

## API reference

| Endpoint | Method | Description |
|---|---|---|
| `/healthz` | GET | Health check |
| `/webhook/github` | POST | GitHub webhook receiver |
| `/release/{owner}/{repo}` | POST | Trigger ad-hoc release |

Query params for `/release`: `version` (string), `dry_run` (bool).

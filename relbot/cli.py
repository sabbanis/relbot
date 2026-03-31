"""relbot CLI — manage releases from the command line."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console

app = typer.Typer(
    name="relbot",
    help="Automated GitHub release bot",
    no_args_is_help=True,
)
console = Console()

_DEFAULT_CONFIG = Path("relbot.yaml")


def _load_bot(config: Path) -> "RelBot":  # type: ignore[name-defined]  # noqa: F821
    from relbot.bot import RelBot
    from relbot.config import RelBotConfig

    cfg = RelBotConfig.from_file(config)
    # Token can also come from env
    if not cfg.github_token:
        cfg.github_token = os.environ.get("RELBOT_GITHUB_TOKEN", "")
    if not cfg.webhook_secret:
        cfg.webhook_secret = os.environ.get("RELBOT_WEBHOOK_SECRET", "")
    return RelBot(cfg)


@app.command()
def serve(
    config: Path = typer.Option(_DEFAULT_CONFIG, "--config", "-c", help="Path to relbot.yaml"),
    port: int = typer.Option(0, "--port", "-p", help="Override server port (0 = use config)"),
    host: str = typer.Option("0.0.0.0", "--host", help="Bind host"),
) -> None:
    """Start the webhook server and scheduler."""
    bot = _load_bot(config)
    bot.start()

    from relbot.webhook import init_app

    web_app = init_app(bot)
    actual_port = port or bot.cfg.server_port

    console.print(f"[bold cyan]relbot[/] Webhook server on [bold]http://{host}:{actual_port}[/]")
    try:
        uvicorn.run(web_app, host=host, port=actual_port, log_level="warning")
    finally:
        bot.stop()


@app.command()
def release(
    repo: str = typer.Argument(..., help="Repository in owner/repo format"),
    config: Path = typer.Option(_DEFAULT_CONFIG, "--config", "-c"),
    version: Optional[str] = typer.Option(None, "--version", "-v", help="Explicit version to publish"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview release without creating it"),
) -> None:
    """Trigger an ad-hoc release immediately."""
    bot = _load_bot(config)
    bot.release_now(repo, version_override=version, dry_run=dry_run)


@app.command()
def changelog(
    repo: str = typer.Argument(..., help="Repository in owner/repo format"),
    since: Optional[str] = typer.Option(None, "--since", help="Since tag (default: latest tag)"),
    config: Path = typer.Option(_DEFAULT_CONFIG, "--config", "-c"),
) -> None:
    """Print the changelog that would be generated for the next release."""
    from relbot.bot import RelBot
    from relbot.config import RelBotConfig
    from relbot.release.changelog import build_changelog

    cfg = RelBotConfig.from_file(config)
    if not cfg.github_token:
        cfg.github_token = os.environ.get("RELBOT_GITHUB_TOKEN", "")

    bot = RelBot(cfg)
    rule = bot._find_rule(repo)
    if rule is None:
        console.print(f"[red]No rule configured for {repo}[/]")
        raise typer.Exit(1)

    md, entries = build_changelog(bot.gh, repo, since, rule.changelog)
    console.print(md)
    console.print(f"\n[dim]{len(entries)} entries[/]")


@app.command()
def validate(
    config: Path = typer.Option(_DEFAULT_CONFIG, "--config", "-c"),
) -> None:
    """Validate relbot.yaml and print a summary."""
    from relbot.config import RelBotConfig

    cfg = RelBotConfig.from_file(config)
    console.print(f"[green]✓[/] Config valid — {len(cfg.rules)} rule(s):")
    for rule in cfg.rules:
        console.print(f"  • [bold]{rule.repo}[/] ({len(rule.triggers)} trigger(s))")

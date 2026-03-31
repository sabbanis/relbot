"""FastAPI webhook server that receives GitHub events and drives triggers."""

from __future__ import annotations

import hashlib
import hmac
from typing import TYPE_CHECKING

from fastapi import FastAPI, Header, HTTPException, Request, status
from rich.console import Console

if TYPE_CHECKING:
    from relbot.bot import RelBot

console = Console(stderr=True)

app = FastAPI(title="relbot webhook server", version="0.1.0")

_bot: "RelBot | None" = None


def init_app(bot: "RelBot") -> FastAPI:
    """Bind a RelBot instance to the webhook app."""
    global _bot  # noqa: PLW0603
    _bot = bot
    return app


@app.get("/healthz")
async def health() -> dict:  # type: ignore[type-arg]
    return {"status": "ok"}


@app.post("/webhook/github")
async def github_webhook(
    request: Request,
    x_github_event: str = Header(...),
    x_hub_signature_256: str = Header(default=""),
) -> dict:  # type: ignore[type-arg]
    body = await request.body()

    # Validate HMAC signature if a secret is configured
    if _bot and _bot.cfg.webhook_secret:
        _verify_signature(body, x_hub_signature_256, _bot.cfg.webhook_secret)

    payload: dict = await request.json()  # type: ignore[type-arg]

    if _bot:
        try:
            _bot.handle_github_event(x_github_event, payload)
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]Error handling event {x_github_event}:[/] {exc}")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {"accepted": True, "event": x_github_event}


@app.post("/release/{repo_owner}/{repo_name}")
async def trigger_manual_release(
    repo_owner: str,
    repo_name: str,
    version: str | None = None,
    dry_run: bool = False,
) -> dict:  # type: ignore[type-arg]
    """Ad-hoc release endpoint. POST /release/owner/repo?version=1.2.3"""
    if _bot is None:
        raise HTTPException(status_code=503, detail="Bot not initialised")
    full_name = f"{repo_owner}/{repo_name}"
    try:
        _bot.release_now(full_name, version_override=version, dry_run=dry_run)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"triggered": True, "repo": full_name, "version": version}


def _verify_signature(body: bytes, signature_header: str, secret: str) -> None:
    if not signature_header.startswith("sha256="):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed X-Hub-Signature-256",
        )
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    received = signature_header.removeprefix("sha256=")
    if not hmac.compare_digest(expected, received):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

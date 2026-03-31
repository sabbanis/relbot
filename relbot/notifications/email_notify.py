"""SMTP email notification."""

from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from relbot.config import EmailNotificationConfig
from relbot.release.publisher import ReleaseResult


def notify_email(cfg: EmailNotificationConfig, result: ReleaseResult) -> None:
    subject = f"[relbot] {result.repo} → {result.tag} released"

    html_body = f"""
<h2>Release <a href="{result.url}">{result.tag}</a> published for {result.repo}</h2>
{"<p><em>Draft</em></p>" if result.draft else ""}
{"<p><em>Pre-release</em></p>" if result.prerelease else ""}
<hr>
<pre style="font-family:monospace;font-size:13px">{result.changelog}</pre>
"""
    text_body = f"Release {result.tag} published: {result.url}\n\n{result.changelog}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = cfg.from_address
    msg["To"] = ", ".join(cfg.to_addresses)
    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    if cfg.use_tls:
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port) as smtp:
            smtp.starttls()
            smtp.sendmail(cfg.from_address, cfg.to_addresses, msg.as_string())
    else:
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port) as smtp:
            smtp.sendmail(cfg.from_address, cfg.to_addresses, msg.as_string())

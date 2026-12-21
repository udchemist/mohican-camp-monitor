"""Notification delivery. Discord today; add SMS/email by writing another
Notifier subclass — the rest of the system only builds `Message` objects."""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field

import requests

log = logging.getLogger(__name__)


@dataclass
class Message:
    title: str
    lines: list[str] = field(default_factory=list)
    url: str | None = None
    color: int = 0x2E7D32         # green
    footer: str | None = None

    def text(self) -> str:
        return "\n".join(self.lines)


class NotifyError(Exception):
    pass


class Notifier:
    name = "base"

    def send(self, messages: list[Message]) -> None:
        raise NotImplementedError


class ConsoleNotifier(Notifier):
    """Prints messages instead of sending them (dry runs / local testing)."""
    name = "console"

    def __init__(self, out=print, delivers: bool = True):
        self.out = out
        self.sent: list[Message] = []
        # delivers=False: nobody actually receives these (Discord not set up
        # yet), so alerts stay pending and are sent once Discord works.
        self.delivers = delivers

    def send(self, messages):
        for m in messages:
            self.sent.append(m)
            self.out(f"\n=== {m.title} ===" + (f"\n{m.url}" if m.url else ""))
            self.out(m.text())
            if m.footer:
                self.out(f"-- {m.footer}")


DISCORD_DESC_LIMIT = 4000
DISCORD_TOTAL_LIMIT = 5800


def _chunks(lines: list[str], limit: int) -> list[list[str]]:
    out, cur, size = [], [], 0
    for ln in lines:
        ln = ln[: limit - 10]
        if cur and size + len(ln) + 1 > limit:
            out.append(cur)
            cur, size = [], 0
        cur.append(ln)
        size += len(ln) + 1
    if cur:
        out.append(cur)
    return out or [[]]


class DiscordNotifier(Notifier):
    """Posts to a Discord channel through a webhook. Never @mentions anyone."""
    name = "discord"

    def __init__(self, webhook_url: str, session: requests.Session | None = None,
                 username: str = "Mohican Campsite Monitor", sleep=time.sleep):
        if not webhook_url or not webhook_url.startswith("https://"):
            raise NotifyError(
                "The Discord webhook address is missing or invalid. Add it as the GitHub "
                "secret DISCORD_WEBHOOK_URL (see docs/SETUP.md, step 4)."
            )
        self.url = webhook_url
        self.session = session or requests.Session()
        self.username = username
        self._sleep = sleep

    @classmethod
    def from_env(cls) -> "DiscordNotifier":
        return cls(os.environ.get("DISCORD_WEBHOOK_URL", "").strip())

    def _embeds(self, m: Message) -> list[dict]:
        parts = _chunks(m.lines, DISCORD_DESC_LIMIT)
        embeds = []
        for i, part in enumerate(parts):
            e = {"description": "\n".join(part), "color": m.color}
            if i == 0:
                e["title"] = m.title[:250]
                if m.url:
                    e["url"] = m.url
            if i == len(parts) - 1 and m.footer:
                e["footer"] = {"text": m.footer[:2000]}
            embeds.append(e)
        return embeds

    def send(self, messages: list[Message]) -> None:
        embeds = [e for m in messages for e in self._embeds(m)]
        batch, size = [], 0
        batches = []
        for e in embeds:
            esize = len(e.get("description", "")) + len(e.get("title", "")) + len(e.get("footer", {}).get("text", ""))
            if batch and (len(batch) >= 10 or size + esize > DISCORD_TOTAL_LIMIT):
                batches.append(batch)
                batch, size = [], 0
            batch.append(e)
            size += esize
        if batch:
            batches.append(batch)
        for b in batches:
            self._post({"username": self.username, "embeds": b,
                        "allowed_mentions": {"parse": []}})   # never ping anyone

    def _post(self, payload: dict, attempts: int = 4) -> None:
        for attempt in range(1, attempts + 1):
            try:
                r = self.session.post(self.url, json=payload, timeout=30)
            except requests.RequestException as e:
                log.warning("Discord send failed (attempt %d): %s", attempt, e)
                self._sleep(3 * attempt)
                continue
            if r.status_code in (200, 204):
                self._sleep(1.0)  # stay well under Discord's rate limit
                return
            if r.status_code == 429:
                try:
                    wait = float(r.json().get("retry_after", 2))
                except ValueError:
                    wait = 2.0
                self._sleep(min(wait, 30) + 0.5)
                continue
            if r.status_code in (401, 403, 404):
                raise NotifyError(
                    f"Discord rejected the webhook (HTTP {r.status_code}). It may have been deleted — "
                    "create a new one and update the DISCORD_WEBHOOK_URL secret."
                )
            if r.status_code == 400:
                raise NotifyError(f"Discord refused the message (HTTP 400): {r.text[:300]}")
            log.warning("Discord HTTP %s (attempt %d)", r.status_code, attempt)
            self._sleep(3 * attempt)
        raise NotifyError("Could not deliver Discord message after several tries.")

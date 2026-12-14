"""Reminder bot for overdue security findings.

Finds overdue findings with no active extension and drafts reminders to owners on a fixed cadence.
Safe by default: dry-run unless --send is passed, never reminds the same finding twice within the
cadence, escalates tone over time, and stops at a per-finding cap so owners are not spammed.

Delivery is pluggable. The included senders print to stdout or POST to a webhook URL read from
an environment variable (never from code or config files in the repo).
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

log = logging.getLogger(__name__)

TONES = [
    "Friendly reminder: {id} ({title}) was due {days} day(s) ago. Please fix it or request an extension.",
    "Second notice: {id} ({title}) is {days} day(s) overdue. Please reply with a fix date.",
    "Escalation: {id} ({title}) is {days} day(s) overdue. Your manager ({manager}) is copied.",
]


@dataclass
class Finding:
    id: str
    title: str
    owner: str
    manager: str
    due: date
    status: str
    extension_until: date | None = None


@dataclass
class Reminder:
    finding_id: str
    to: str
    cc: str | None
    level: int
    text: str


def load_findings(path: str | Path) -> list[Finding]:
    out = []
    for r in json.loads(Path(path).read_text(encoding="utf-8")):
        out.append(Finding(r["id"], r["title"], r["owner"], r.get("manager", ""),
                           date.fromisoformat(r["due"]), r["status"].lower(),
                           date.fromisoformat(r["extension_until"]) if r.get("extension_until") else None))
    return out


class State:
    """Send history kept in a small JSON file: {finding_id: [iso dates sent]}."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data: dict[str, list[str]] = (json.loads(self.path.read_text())
                                           if self.path.exists() else {})

    def sent(self, fid: str) -> list[date]:
        return [date.fromisoformat(d) for d in self.data.get(fid, [])]

    def record(self, fid: str, day: date) -> None:
        self.data.setdefault(fid, []).append(day.isoformat())

    def save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=2))


def plan(findings: list[Finding], state: State, today: date,
         cadence_days: int = 2, max_reminders: int = 3) -> list[Reminder]:
    out = []
    for f in findings:
        if f.status in ("fixed", "closed", "risk_accepted"):
            continue
        if f.due >= today:
            continue
        if f.extension_until and f.extension_until >= today:
            continue
        history = state.sent(f.id)
        if len(history) >= max_reminders:
            log.info("%s reached cap of %d reminders; needs human follow-up", f.id, max_reminders)
            continue
        if history and (today - max(history)) < timedelta(days=cadence_days):
            continue
        level = min(len(history), len(TONES) - 1)
        text = TONES[level].format(id=f.id, title=f.title, days=(today - f.due).days,
                                   manager=f.manager or "n/a")
        out.append(Reminder(f.id, f.owner, f.manager if level == 2 and f.manager else None, level, text))
    return out


def send_stdout(r: Reminder) -> None:
    print(f"TO {r.to}{' CC ' + r.cc if r.cc else ''}: {r.text}")


def send_webhook(r: Reminder) -> None:
    url = os.environ.get("REMINDER_WEBHOOK_URL")
    if not url:
        raise RuntimeError("REMINDER_WEBHOOK_URL is not set")
    body = json.dumps({"text": f"<{r.to}> {r.text}"}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - URL comes from operator env
        if resp.status >= 300:
            raise RuntimeError(f"webhook returned {resp.status}")


def run(findings, state: State, today: date, send: bool, sender=send_stdout, **kw) -> list[Reminder]:
    reminders = plan(findings, state, today, **kw)
    for r in reminders:
        if not send:
            print(f"[dry-run] {r.to}: {r.text}")
            continue
        try:
            sender(r)
            state.record(r.finding_id, today)
        except Exception as exc:  # keep going; record nothing so it retries next run
            log.error("failed to send %s: %s", r.finding_id, exc)
    if send:
        state.save()
    return reminders

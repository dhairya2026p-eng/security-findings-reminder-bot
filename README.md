# security-findings-reminder-bot

Reminds owners about overdue security findings without spamming them: dry-run by default, fixed cadence, de-duplication, escalating tone, a per-finding cap, and retry on delivery failure.

> Representative portfolio project, written independently with synthetic findings. It is not, and is not derived from, any employer's or client's code.

## Business problem

Security findings go overdue quietly. Manual chasing doesn't scale, and naive automation floods owners until they mute it. This bot only contacts owners when a finding is overdue and has no active extension, then escalates in steps and stops so a person can take over.

## Behavior

| Rule | Default |
|---|---|
| Skip findings that are fixed, closed, risk-accepted, not yet due, or under an active extension | always |
| Minimum days between reminders for one finding | 2 |
| Tone | 1st friendly, 2nd firm, 3rd escalation with manager copied |
| Maximum reminders per finding | 3, then logged for human follow-up |
| Sending | dry-run unless `--send` |
| Failed delivery | not recorded, so it retries next run |

## Run it

```bash
python -m reminder.cli data/sample_findings.json --today 2026-12-01            # dry-run
python -m reminder.cli data/sample_findings.json --today 2026-12-01 --send     # prints "sent" reminders, records state
REMINDER_WEBHOOK_URL=https://hooks.example.com/... python -m reminder.cli data/sample_findings.json --send --webhook
```

```
[dry-run] team-payments: Friendly reminder: SEC-1001 (Over-permissive IAM role) was due 11 day(s) ago. ...
[dry-run] team-search: Friendly reminder: SEC-1005 (Shared admin account in use) was due 30 day(s) ago. ...
```

Schedule it daily with cron or a CI scheduled workflow.

## Tests

```bash
pip install pytest && pytest -q
```

## Security considerations

- The webhook URL is read only from the `REMINDER_WEBHOOK_URL` environment variable. Never commit it.
- Send history (`.reminder_state.json`) is git-ignored.
- Reminder text includes finding IDs and titles only, no asset details.

## Limitations and next steps

- State is a local JSON file; for multiple runners use a database or ticketing-system comments.
- Next: Jira / ServiceNow adapters, Slack Block Kit formatting, quiet hours.

## License

MIT

"""python -m reminder.cli data/sample_findings.json [--send] [--webhook]"""
import argparse, logging, sys
from datetime import date
from .bot import State, load_findings, run, send_stdout, send_webhook

def main(argv=None):
    p = argparse.ArgumentParser(description="Remind owners about overdue security findings (dry-run by default).")
    p.add_argument("findings"); p.add_argument("--state", default=".reminder_state.json")
    p.add_argument("--today", default=date.today().isoformat())
    p.add_argument("--send", action="store_true", help="actually send (default is dry-run)")
    p.add_argument("--webhook", action="store_true", help="send via REMINDER_WEBHOOK_URL instead of stdout")
    p.add_argument("--cadence-days", type=int, default=2); p.add_argument("--max-reminders", type=int, default=3)
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    rs = run(load_findings(a.findings), State(a.state), date.fromisoformat(a.today), a.send,
             send_webhook if a.webhook else send_stdout,
             cadence_days=a.cadence_days, max_reminders=a.max_reminders)
    logging.info("%d reminder(s) %s", len(rs), "sent" if a.send else "planned")
    return 0

if __name__ == "__main__":
    sys.exit(main())

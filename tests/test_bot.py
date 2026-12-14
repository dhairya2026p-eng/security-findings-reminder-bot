import pathlib
from datetime import date, timedelta
from reminder.bot import State, load_findings, plan, run
F = load_findings(pathlib.Path(__file__).parent.parent / "data" / "sample_findings.json")
D = date(2026, 12, 1)

def test_only_overdue_unextended_open_findings(tmp_path):
    ids = [r.finding_id for r in plan(F, State(tmp_path / "s.json"), D)]
    assert ids == ["SEC-1001", "SEC-1005"]

def test_dry_run_records_nothing(tmp_path):
    s = State(tmp_path / "s.json"); run(F, s, D, send=False)
    assert s.data == {} and not (tmp_path / "s.json").exists()

def test_cadence_dedup_escalation_and_cap(tmp_path):
    s = State(tmp_path / "s.json"); sent = []
    for d in range(0, 12):
        rs = run(F, s, D + timedelta(days=d), send=True, sender=sent.append)
    mine = [r for r in sent if r.finding_id == "SEC-1001"]
    assert [r.level for r in mine] == [0, 1, 2]
    assert mine[2].cc == "mgr-payments"
    assert State(tmp_path / "s.json").sent("SEC-1001")[1] - State(tmp_path / "s.json").sent("SEC-1001")[0] == timedelta(days=2)

def test_failed_send_is_retried(tmp_path):
    s = State(tmp_path / "s.json")
    def boom(r): raise RuntimeError("down")
    run(F, s, D, send=True, sender=boom)
    assert s.data == {}
    assert len(plan(F, s, D)) == 2

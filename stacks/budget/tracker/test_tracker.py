import sqlite3
import tarfile
from datetime import date, datetime
from decimal import Decimal as D

import pytest

import tracker
from ledger import LedgerError
from money import Bill, Plan

ENV = {"ACTUAL_PASSWORD": "x", "PAYDAY": "2027-01-08", "PAY_EVERY_DAYS": "7", "NTFY_TOPIC": "t", "BUFFER": "100"}
TODAY = date(2027, 1, 4)  # a Monday


def at(day, h, m):
    return datetime(2027, 1, day, h, m, tzinfo=tracker.TZ)


def test_jobs_fire_once_at_their_time():
    assert tracker.due(at(4, 8, 44), at(4, 8, 45)) == ["morning"]
    assert tracker.due(at(4, 8, 45), at(4, 8, 46)) == []


def test_summary_is_sundays_only():
    assert tracker.due(at(3, 18, 39), at(3, 18, 40)) == ["sunday"]
    assert tracker.due(at(4, 18, 39), at(4, 18, 40)) == []


def test_a_job_more_than_an_hour_late_is_dropped():
    assert tracker.due(at(4, 8, 0), at(4, 9, 30)) == ["morning"]
    assert tracker.due(at(4, 8, 0), at(4, 12, 0)) == []


def test_config_names_what_is_missing():
    with pytest.raises(LedgerError, match="PAYDAY, NTFY_TOPIC"):
        tracker.load_config({"ACTUAL_PASSWORD": "x"})
    with pytest.raises(LedgerError, match="2027-01-08"):
        tracker.load_config(ENV | {"PAYDAY": "1/8/27"})


def safe(left, until=date(2027, 1, 8), held=0, **kw):
    return tracker.Safe(Plan(D(left), until, D(held)), date(2027, 1, 8), D(500), kw.get("bills", []), kw.get("pay", D(1000)),
                        D(kw.get("save", 0)), kw.get("newest", TODAY))


def test_headline():
    assert tracker.headline(safe(320), TODAY) == "Safe to spend until Friday: $320"
    assert tracker.headline(safe(-38), TODAY) == "Short $38 by Friday"
    assert tracker.headline(safe(-38, date(2027, 1, 15)), TODAY) == "Short $38 by Fri Jan 15"


BILLS = [Bill("Phone", date(2027, 1, 6), D(80)), Bill("Rent", date(2027, 1, 9), D(750)), Bill("Gym", date(2027, 1, 20), D(20))]


def test_morning_text():
    text = tracker.morning_text(tracker.load_config(ENV), safe(120, held=100, save=100, bills=BILLS), [], TODAY)
    assert text == ("About $30 a day.\nChecking has $500.\nDue before Friday: Phone $80 (Jan 6).\n"
                    "Held for later bills: $100. Next: Rent $750 (Jan 9).\nMove to savings: $100.\nBuffer: $100.\n"
                    "Counts on $1,000 each payday.")


def test_morning_text_names_what_makes_it_short_later():
    text = tracker.morning_text(tracker.load_config(ENV), safe(-50, date(2027, 1, 15), bills=BILLS), [], TODAY)
    assert "Then: Rent $750 (Jan 9)." in text and "a day" not in text


def test_no_paycheck_found_is_said():
    assert "No recent paycheck" in tracker.morning_text(tracker.load_config(ENV), safe(5, pay=None), [], TODAY)


def test_savings_setting():
    assert tracker.load_config(ENV).save is None
    assert tracker.load_config(ENV | {"SAVE_PER_PAYDAY": "0"}).save == 0


def test_says_when_the_number_may_be_old():
    text = tracker.morning_text(tracker.load_config(ENV), safe(320, newest=date(2026, 12, 28)), ["Checking"], TODAY)
    assert "Bank sync failed for Checking" in text and "Nothing new in checking since Dec 28" in text


def test_backup_restores_and_keeps_two_weeks(tmp_path):
    data, out = tmp_path / "data", tmp_path / "out"
    (data / "server-files").mkdir(parents=True), (data / "user-files").mkdir(), out.mkdir()
    with sqlite3.connect(data / "server-files" / "account.sqlite") as db:
        db.execute("create table t (x)"), db.execute("insert into t values (7)")
    (data / "user-files" / "a.blob").write_bytes(b"blob")
    for d in range(1, 21):
        tracker.backup(None, date(2027, 1, d), False, data, out)
    left = sorted(p.name for p in out.iterdir())
    assert (len(left), left[0], left[-1]) == (14, "actual-2027-01-07.tar.gz", "actual-2027-01-20.tar.gz")
    with tarfile.open(out / left[-1]) as tar:
        tar.extractall(tmp_path / "back", filter="data")
    back = tmp_path / "back" / "data"
    assert (back / "user-files" / "a.blob").read_bytes() == b"blob"
    assert sqlite3.connect(back / "server-files" / "account.sqlite").execute("select x from t").fetchall() == [(7,)]


def test_backup_refuses_an_empty_folder(tmp_path):
    with pytest.raises(LedgerError, match="empty"):
        tracker.backup(None, TODAY, False, tmp_path, tmp_path)


def test_spending_leaves_out_the_skipped_category():
    from datetime import date
    from decimal import Decimal
    from types import SimpleNamespace as NS

    from ledger import Ledger

    def tx(amount, category):
        return NS(amount=amount, account=NS(offbudget=0), transferred_id=None, payee=None,
                  category=NS(name=category, is_income=0))

    led = Ledger(NS(session=None), date(2027, 1, 3))
    led.transactions = lambda since=None: [tx(-2500, "Theirs"), tx(-1000, "Food")]
    assert led.spending(date(2027, 1, 1), "theirs") == {"Food": Decimal(10)}
    assert led.spending(date(2027, 1, 1)) == {"Food": Decimal(10), "Theirs": Decimal(25)}


def test_a_broken_review_still_sends_the_summary(monkeypatch):
    from collections import Counter
    from contextlib import nullcontext
    from types import SimpleNamespace as NS

    sent = []
    led = NS(spending=lambda *a: Counter(Food=D(10)))
    monkeypatch.setattr(tracker, "open_ledger", lambda cfg, today: nullcontext(led))
    monkeypatch.setattr(tracker, "find_safe", lambda *a: safe(320))
    monkeypatch.setattr(tracker, "get_numbers", lambda cfg: None)
    monkeypatch.setattr(tracker, "weekly_review", lambda *a: 1 / 0)
    monkeypatch.setattr(tracker, "push", lambda cfg, title, message, dry=False: sent.append(title))
    tracker.sunday(tracker.load_config(ENV), TODAY, True)
    assert sent == ["This week: $10 spent", "Budget tracker: review failed"]


@pytest.mark.parametrize("payee, amount, due", [("p2", -9873, []), ("p2", -2000, ["SoFi"]), ("p3", -9873, ["SoFi"])])
def test_a_bill_paid_while_pending_is_not_due_again(payee, amount, due):
    import json
    from types import SimpleNamespace as NS

    import ledger

    conditions = json.dumps([{"field": "description", "value": "p1"}, {"field": "amount", "value": -10110},
                             {"field": "date", "value": "2027-01-03"}])
    sch = NS(id="s1", name="SoFi", rule=NS(conditions=conditions))
    led = ledger.Ledger(NS(session=NS(exec=lambda q: NS(all=lambda: [sch]))), TODAY)
    led.transactions = lambda account, since: [NS(get_date=lambda: TODAY, amount=amount, payee_id=payee, schedule_id=None)]
    payees = [NS(id="p1", name="Sofi Achpayment", transfer_acct=None), NS(id="p2", name="Sofi Achpayment Post", transfer_acct=None),
              NS(id="p3", name="Gym Post", transfer_acct=None)]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(ledger, "get_payees", lambda s: payees)
        assert [b.name for b in led.bills(NS(id="chk"), date(2027, 1, 8))] == due

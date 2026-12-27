import sqlite3
import tarfile
from datetime import date, datetime
from decimal import Decimal as D

import pytest

import tracker
from ledger import LedgerError
from money import Bill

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


def safe(left, payday=date(2027, 1, 8), **kw):
    return tracker.Safe(D(left), payday, D(500), kw.get("bills", []), D(0), kw.get("newest", TODAY))


def test_headline():
    assert tracker.headline(safe(320), TODAY) == "Safe to spend until Friday: $320"
    assert tracker.headline(safe(-38), TODAY) == "Short $38 until Friday"
    assert tracker.headline(safe(320, date(2027, 1, 15)), TODAY) == "Safe to spend until Fri Jan 15: $320"


def test_morning_text():
    cfg = tracker.load_config(ENV)
    s = safe(320, bills=[Bill("Phone", date(2027, 1, 6), D(80))])
    assert tracker.morning_text(cfg, s, [], TODAY) == (
        "About $80 a day.\nChecking $500, minus Phone $80 (Jan 6), buffer $100.")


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

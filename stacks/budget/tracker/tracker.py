"""Safe-to-spend on the phone, a Sunday summary, the Life OS check-in, and a nightly backup.

python tracker.py            run on schedule (what the container does)
python tracker.py setup      check the settings and add the plan's categories to Actual
python tracker.py morning    send a job's message now: morning, sunday or backup
python tracker.py sunday --dry-run    print it instead of sending it
"""

import logging
import os
import sqlite3
import sys
import tarfile
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import httpx

from ledger import LedgerError, open_ledger
from money import check_in, house_ready, house_target, next_payday, safe_to_spend

log = logging.getLogger("tracker")
TZ = ZoneInfo("America/New_York")
DAILY, SUNDAY = range(7), [6]
JOBS = [("backup", DAILY, 3 * 60 + 30), ("morning", DAILY, 8 * 60 + 45), ("sunday", SUNDAY, 18 * 60 + 40)]
KEEP_BACKUPS = 14


@dataclass
class Config:
    actual_url: str
    actual_password: str
    actual_file: str
    checking: str
    house: str
    emergency: str
    payday: date
    every: int
    house_transfer: Decimal
    buffer: Decimal
    ntfy_url: str
    ntfy_topic: str
    lifeos_url: str
    lifeos_token: str


def load_config(env=os.environ) -> Config:
    get = lambda k, default="": (env.get(k) or default).strip()
    bad = [k for k in ("ACTUAL_PASSWORD", "PAYDAY", "NTFY_TOPIC") if not get(k)]
    if bad:
        raise LedgerError("Missing in .env: " + ", ".join(bad))
    try:
        payday, every = date.fromisoformat(get("PAYDAY")), int(get("PAY_EVERY_DAYS", "14"))
        transfer, buffer = Decimal(get("HOUSE_TRANSFER", "0")), Decimal(get("BUFFER", "0"))
    except (ValueError, InvalidOperation):
        raise LedgerError("In .env, PAYDAY must look like 2027-01-08 and the amounts must be plain numbers.")
    if every < 1:
        raise LedgerError("In .env, PAY_EVERY_DAYS must be 7 or 14.")
    return Config(get("ACTUAL_URL", "http://actual:5006"), get("ACTUAL_PASSWORD"), get("ACTUAL_FILE", "My Finances"),
                  get("CHECKING_ACCOUNT", "Checking"), get("HOUSE_ACCOUNT"), get("EMERGENCY_ACCOUNT"),
                  payday, every, transfer, buffer, get("NTFY_URL", "http://192.168.1.190:8090"), get("NTFY_TOPIC"),
                  get("LIFEOS_URL").rstrip("/"), get("LIFEOS_TOKEN"))


# --- wording ---

def usd(x: Decimal) -> str:
    return f"{'−' if x < 0 else ''}${abs(x):,.0f}"


def day(d: date, today: date) -> str:
    return f"{d:%A}" if (d - today).days < 7 else f"{d:%a %b} {d.day}"


@dataclass
class Safe:
    left: Decimal
    payday: date
    checking: Decimal
    bills: list
    transfer: Decimal  # still to move to the house fund this pay period
    newest: date | None


def find_safe(cfg: Config, led, today: date) -> Safe:
    checking = led.account(cfg.checking)
    house = led.account(cfg.house) if cfg.house else None
    payday = next_payday(today, cfg.payday, cfg.every)
    bills = led.bills(checking, payday, skip_transfers_to=house if cfg.house_transfer else None)
    moved = led.deposits(house, payday - timedelta(days=cfg.every)) if house else Decimal(0)
    transfer = max(Decimal(0), cfg.house_transfer - moved)
    recent, balance = led.transactions(checking), led.balance(checking)
    return Safe(safe_to_spend(balance, bills, payday, transfer, cfg.buffer), payday, balance,
                bills, transfer, recent[0].get_date() if recent else None)


def headline(s: Safe, today: date) -> str:
    until = day(s.payday, today)
    return f"Safe to spend until {until}: {usd(s.left)}" if s.left >= 0 else f"Short {usd(-s.left)} until {until}"


def morning_text(cfg: Config, s: Safe, failed: list[str], today: date) -> str:
    lines = []
    if s.left > 0:
        lines.append(f"About {usd(s.left / (s.payday - today).days)} a day.")
    parts = [f"Checking {usd(s.checking)}"]
    parts += [f"{b.name} {usd(b.amount)} ({b.due:%b} {b.due.day})" for b in s.bills]
    parts += [f"house fund {usd(s.transfer)}"] if s.transfer else []
    parts += [f"buffer {usd(cfg.buffer)}"] if cfg.buffer else []
    lines.append(", minus ".join(parts[:2]) + "".join(", " + p for p in parts[2:]) + ".")
    if s.payday - timedelta(days=cfg.every) == today:
        lines.append("Payday today: this is low until your paycheck shows up in Actual.")
    return "\n".join(lines + warnings(s, failed, today))


def warnings(s: Safe, failed: list[str], today: date) -> list[str]:
    out = [f"Bank sync failed for {', '.join(failed)}, so this may be out of date."] if failed else []
    if s.newest and (today - s.newest).days > 4:
        out.append(f"Nothing new in checking since {s.newest:%b} {s.newest.day}. Import or sync it.")
    return out


# --- Life OS and ntfy ---

def lifeos(cfg: Config, method: str, path: str, **kw) -> dict:
    r = httpx.request(method, cfg.lifeos_url + path, timeout=20,
                      headers={"authorization": "Bearer " + cfg.lifeos_token}, **kw)
    r.raise_for_status()
    return r.json()


def get_numbers(cfg: Config) -> dict | None:
    """“Your numbers” from the Money tab, or None if Life OS isn't set up or can't be reached."""
    if not (cfg.lifeos_url and cfg.lifeos_token):
        return None
    try:
        return (lifeos(cfg, "GET", "/api/state").get("set") or {}).get("money") or {}
    except (httpx.HTTPError, ValueError) as e:
        log.warning("Life OS: %s", e)
        return None


def fill_check_in(cfg: Config, led, numbers: dict | None, today: date, dry: bool) -> str:
    if numbers is None:
        return "Couldn't reach Life OS, so the check-in wasn't filled." if cfg.lifeos_url else ""
    if not numbers.get("debts"):
        return "Check-in not filled: save Your numbers on the Money tab first."
    month, snaps = f"{today:%Y-%m}", numbers.get("snap") or {}
    if month in snaps and not snaps[month].get("auto"):
        return ""  # Ray did this month by hand
    get = lambda name: led.balance(led.account(name)) if name else None
    snap, missing = check_in(numbers, month, get(cfg.emergency), get(cfg.house), led.balances())
    names = ", ".join(missing)
    if snap is None:
        return f"Check-in not filled: no account in Actual named {names}."
    if not dry:
        auto = {k: v for k, v in snaps.items() if v.get("auto")} | {month: snap}
        try:
            lifeos(cfg, "PUT", "/api/doc/state/money", json={"snap": auto})
        except (httpx.HTTPError, ValueError) as e:
            log.warning("Life OS: %s", e)
            return "Couldn't reach Life OS, so the check-in wasn't filled."
    return f"{today:%B}'s check-in is filled in." + (f" {names} kept the last balance." if missing else "")


def push(cfg: Config, title: str, message: str, dry: bool = False) -> None:
    if dry:
        print(title + "\n" + message)
        return
    httpx.post(cfg.ntfy_url, timeout=20,
               json={"topic": cfg.ntfy_topic, "title": title, "message": message}).raise_for_status()


# --- jobs ---

def morning(cfg: Config, today: date, dry: bool) -> None:
    with open_ledger(cfg, today) as led:
        failed = [] if dry else led.sync_banks()
        s = find_safe(cfg, led, today)
        push(cfg, headline(s, today), morning_text(cfg, s, failed, today), dry)


def sunday(cfg: Config, today: date, dry: bool) -> None:
    with open_ledger(cfg, today) as led:
        failed = [] if dry else led.sync_banks()
        s, spent = find_safe(cfg, led, today), led.spending(today - timedelta(days=6))
        numbers = get_numbers(cfg)
        lines = [headline(s, today) + "."]
        if spent:
            lines.append("Most went to " + ", ".join(f"{k} {usd(v)}" for k, v in spent.most_common(4)) + ".")
        if cfg.house:
            lines.append(house_line(led, led.account(cfg.house), numbers, today))
        lines += [fill_check_in(cfg, led, numbers, today, dry)] + warnings(s, failed, today)
        push(cfg, f"This week: {usd(Decimal(sum(spent.values())))} spent", "\n".join(filter(None, lines)), dry)


def house_line(led, house, numbers: dict | None, today: date) -> str:
    saved, grown = led.balance(house), led.growth(house)
    target = house_target(numbers) if numbers else None
    line = f"House fund: {usd(saved)}" + (f" of {usd(target)}" if target else "") + "."
    if not grown:
        return line
    monthly, when = house_ready(saved, target if target else saved + 1, *grown, today)
    line += f" {usd(monthly)} a month lately"
    return line + (f", ready around {when:%b %Y}." if target and when else ".")


def backup(cfg: Config, today: date, dry: bool, data=Path("/data"), out=Path("/backups")) -> None:
    """One .tar.gz of Actual's data folder. SQLite files go through SQLite's own backup, so they're never half-written."""
    name = out / f"actual-{today}.tar.gz"
    with TemporaryDirectory() as tmp:
        for src in (p for p in data.rglob("*") if p.is_file()):
            if src.name.endswith(("-journal", "-wal", "-shm")):
                continue
            dst = Path(tmp) / src.relative_to(data)
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.suffix != ".sqlite":
                dst.write_bytes(src.read_bytes())
                continue
            a, b = sqlite3.connect(f"file:{src}?mode=ro", uri=True), sqlite3.connect(dst)
            a.backup(b)
            ok = b.execute("pragma integrity_check").fetchone()[0]
            a.close(), b.close()
            if ok != "ok":
                raise LedgerError(f"{src.name} is damaged: {ok}")
        if not (Path(tmp) / "server-files" / "account.sqlite").exists():
            raise LedgerError("Actual's data folder is empty.")
        if dry:
            print("would write", name)
            return
        part = name.with_suffix(".part")
        os.umask(0o077)
        with tarfile.open(part, "w:gz") as tar:
            tar.add(tmp, arcname="data")
        part.rename(name)
    for old in sorted(out.glob("actual-*.tar.gz"))[:-KEEP_BACKUPS]:
        old.unlink()
    log.info("backup written: %s", name.name)


RUN = {"morning": morning, "sunday": sunday, "backup": backup}


def run(name: str, cfg: Config, today: date, dry: bool = False) -> bool:
    try:
        RUN[name](cfg, today, dry)
        log.info("%s done", name)
        return True
    except Exception as e:  # say so on the phone: no message looks the same as nothing wrong
        log.exception("%s failed", name)
        why = str(e) if isinstance(e, LedgerError) else f"{type(e).__name__}. See docker logs budget-tracker."
        try:
            push(cfg, f"Budget tracker: {name} failed", why, dry)
        except httpx.HTTPError as e2:
            log.error("couldn't reach ntfy either: %s", e2)
        return False


def due(last: datetime, now: datetime) -> list[str]:
    """Jobs whose time fell in (last, now]. Anything over an hour late is dropped."""
    last = max(last, now - timedelta(hours=1))
    out = []
    for name, days, minute in JOBS:
        at = now.replace(hour=minute // 60, minute=minute % 60, second=0, microsecond=0)
        if now.weekday() in days and last < at <= now:
            out.append(name)
    return out


def serve(cfg: Config) -> None:
    log.info("running: %s", ", ".join(f"{n} {m // 60}:{m % 60:02}" for n, _, m in JOBS))
    last = datetime.now(TZ)
    while True:
        time.sleep(20)
        now = datetime.now(TZ)
        for name in due(last, now):
            run(name, cfg, now.date())
        last = now


def setup(cfg: Config) -> None:
    with open_ledger(cfg, datetime.now(TZ).date()) as led:
        print("Categories added:", ", ".join(led.add_categories()) or "none, they're all there")
        print("Accounts:", ", ".join(led.balances()) or "none yet, add them in Actual")
        for key in ("checking", "house", "emergency"):
            if getattr(cfg, key):
                led.account(getattr(cfg, key))
    n = get_numbers(cfg)
    print("Life OS:", "not connected" if n is None else "connected" if n else "connected, no numbers saved yet")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%Y-%m-%d %H:%M")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv
    try:
        cfg = load_config()
        if not args:
            serve(cfg)
        elif args == ["setup"]:
            setup(cfg)
        elif len(args) == 1 and args[0] in RUN:
            sys.exit(0 if run(args[0], cfg, datetime.now(TZ).date(), dry) else 1)
        else:
            sys.exit(__doc__)
    except LedgerError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()

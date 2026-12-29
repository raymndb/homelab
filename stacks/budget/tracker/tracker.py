"""Safe-to-spend on the phone, a Sunday summary, the Life OS check-in, and a nightly backup.

python tracker.py            run on schedule (what the container does)
python tracker.py setup      check the settings and add the plan's categories to Actual
python tracker.py morning    send a job's message now: morning, sunday, review or backup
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
from money import (Plan, check_in, horizon, house_ready, house_target, next_payday, safe_to_spend,
                   usual_pay)
from review import Goal, Month, Review, month_start, review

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
    savings: str
    house: str
    emergency: str
    payday: date
    every: int
    save: Decimal | None  # per payday. None: a tenth of the paycheck
    paycheck: Decimal | None  # None: worked out from recent deposits
    buffer: Decimal
    ntfy_url: str
    ntfy_topic: str
    lifeos_url: str
    lifeos_token: str
    skip_category: str = ""  # someone else's charges on a shared card
    card: str = ""  # the credit card to pay down


def load_config(env=os.environ) -> Config:
    get = lambda k, default="": (env.get(k) or default).strip()
    bad = [k for k in ("ACTUAL_PASSWORD", "PAYDAY", "NTFY_TOPIC") if not get(k)]
    if bad:
        raise LedgerError("Missing in .env: " + ", ".join(bad))
    try:
        payday, every = date.fromisoformat(get("PAYDAY")), int(get("PAY_EVERY_DAYS", "14"))
        buffer = Decimal(get("BUFFER", "0"))
        save, paycheck = (Decimal(get(k)) if get(k) else None for k in ("SAVE_PER_PAYDAY", "PAYCHECK"))
    except (ValueError, InvalidOperation):
        raise LedgerError("In .env, PAYDAY must look like 2027-01-08 and the amounts must be plain numbers.")
    if every < 1:
        raise LedgerError("In .env, PAY_EVERY_DAYS must be 7 or 14.")
    return Config(get("ACTUAL_URL", "http://actual:5006"), get("ACTUAL_PASSWORD"), get("ACTUAL_FILE", "My Finances"),
                  get("CHECKING_ACCOUNT", "Checking"), get("SAVINGS_ACCOUNT"), get("HOUSE_ACCOUNT"), get("EMERGENCY_ACCOUNT"),
                  payday, every, save, paycheck, buffer, get("NTFY_URL", "http://192.168.1.190:8090"), get("NTFY_TOPIC"),
                  get("LIFEOS_URL").rstrip("/"), get("LIFEOS_TOKEN"), get("SKIP_CATEGORY"),
                  get("CARD_ACCOUNT"))


# --- wording ---

def usd(x: Decimal) -> str:
    return f"{'−' if x < 0 else ''}${abs(x):,.0f}"


def day(d: date, today: date) -> str:
    return f"{d:%A}" if (d - today).days < 7 else f"{d:%a %b} {d.day}"


@dataclass
class Safe:
    plan: Plan
    payday: date
    checking: Decimal
    bills: list  # everything in view, soonest first
    pay: Decimal | None  # the usual paycheck, None if there's no sign of one
    save: Decimal  # still to move to savings this pay period
    newest: date | None


def find_safe(cfg: Config, led, today: date) -> Safe:
    checking = led.account(cfg.checking)
    savings = [led.account(n) for n in dict.fromkeys((cfg.savings, cfg.house, cfg.emergency)) if n]
    payday = next_payday(today, cfg.payday, cfg.every)
    income = led.income(checking, payday - timedelta(days=5 * cfg.every))
    pay = cfg.paycheck if cfg.paycheck is not None else usual_pay(income, today, payday, cfg.every)
    # Without a paycheck to count on, only look as far as the next payday.
    paydays = horizon(today, payday, cfg.every) if pay else [payday]
    save = cfg.save if cfg.save is not None else (pay or Decimal(0)) / 10
    moved = sum((led.deposits(a, payday - timedelta(days=cfg.every)) for a in savings), Decimal(0))
    save_now = max(Decimal(0), save - moved)
    early = bool(pay) and any(on >= payday - timedelta(days=3) and amount >= pay * 4 / 5 for on, amount in income)
    bills = led.bills(checking, paydays[-1], skip_transfers_to=savings if save else ())
    recent, balance = led.transactions(checking), led.balance(checking)
    plan = safe_to_spend(balance, bills, paydays, today, cfg.buffer, pay or Decimal(0), save, save_now, early)
    return Safe(plan, payday, balance, bills, pay, save_now, recent[0].get_date() if recent else None)


def headline(s: Safe, today: date) -> str:
    until = day(s.plan.until, today)
    left = s.plan.left
    return f"Safe to spend until {until}: {usd(left)}" if left >= 0 else f"Short {usd(-left)} by {until}"


def listed(bills: list) -> str:
    return ", ".join(f"{b.name} {usd(b.amount)} ({b.due:%b} {b.due.day})" for b in bills)


def morning_text(cfg: Config, s: Safe, failed: list[str], today: date) -> str:
    now = [b for b in s.bills if b.due < s.payday]
    later = [b for b in s.bills if b.due >= s.payday]
    lines = []
    if s.plan.left > 0:
        lines.append(f"About {usd(s.plan.left / (s.payday - today).days)} a day.")
    lines.append(f"Checking has {usd(s.checking)}.")
    if now:
        lines.append(f"Due before {day(s.payday, today)}: {listed(now)}.")
    if s.plan.left < 0:
        lines += [f"Then: {listed([b for b in later if b.due < s.plan.until])}."] if s.plan.until > s.payday else []
    elif s.plan.held >= 1:
        soon = [b for b in later if b.due < s.payday + timedelta(days=cfg.every)]
        lines.append(f"Held for later bills: {usd(s.plan.held)}" + (f". Next: {listed(soon)}." if soon else "."))
    if s.save >= 1:
        lines.append(f"Move to savings: {usd(s.save)}.")
    if cfg.buffer:
        lines.append(f"Buffer: {usd(cfg.buffer)}.")
    if s.pay:
        lines.append(f"Counts on {usd(s.pay)} each payday.")
    else:
        lines.append("No recent paycheck found, so this only covers bills until payday.")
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
        s, spent = find_safe(cfg, led, today), led.spending(today - timedelta(days=6), cfg.skip_category)
        numbers = get_numbers(cfg)
        lines = [headline(s, today) + "."]
        if spent:
            lines.append("Most went to " + ", ".join(f"{k} {usd(v)}" for k, v in spent.most_common(4)) + ".")
        if cfg.house:
            lines.append(house_line(led, led.account(cfg.house), numbers, today))
        lines += [fill_check_in(cfg, led, numbers, today, dry)] + warnings(s, failed, today)
        push(cfg, f"This week: {usd(Decimal(sum(spent.values())))} spent", "\n".join(filter(None, lines)), dry)
        try:  # its own message, so a problem here can't take the summary with it
            r = weekly_review(cfg, led, s, numbers, today)
            push(cfg, r.title, r.text, dry)
        except Exception:
            log.exception("review failed")
            push(cfg, "Budget tracker: review failed", "The summary is fine. See docker logs budget-tracker.", dry)


def review_only(cfg: Config, today: date, dry: bool) -> None:
    with open_ledger(cfg, today) as led:
        r = weekly_review(cfg, led, find_safe(cfg, led, today), get_numbers(cfg), today)
        push(cfg, r.title, r.text, dry)


def weekly_review(cfg: Config, led, s: Safe, numbers: dict | None, today: date) -> Review:
    """Reads Actual and suggests. It never moves money or changes the budget."""
    first, following = month_start(today), month_start(today, -1)
    checking, numbers = led.account(cfg.checking), numbers or {}
    buys = led.buys(month_start(today, 6), cfg.skip_category)
    funds = [led.account(n) for n in dict.fromkeys((cfg.savings, cfg.house, cfg.emergency)) if n]
    card = led.account(cfg.card) if cfg.card else None
    month = None
    if s.pay:
        ahead = [s.payday + timedelta(days=i * cfg.every) for i in range(31)]
        ahead = [d for d in ahead if d < following]
        behind = [s.payday - timedelta(days=i * cfg.every) for i in range(1, 32)]
        save = cfg.save if cfg.save is not None else s.pay / 10
        month = Month(sum((a for _, a in led.income(checking, first)), Decimal(0)) + s.pay * len(ahead), len(ahead),
                      max(sum((led.deposits(a, first) for a in funds), Decimal(0)),
                          save * (len(ahead) + sum(d >= first for d in behind))))
        if card:
            due = lambda skip=(): sum((b.amount for b in led.bills(checking, following, skip) if b.due >= first), Decimal(0))
            month.card_pay = led.paid_to(card, first) + due() - due([card])
            month.card_spent = sum((b.amount for b in buys if b.on >= first and b.account == card.name), Decimal(0))
    dec = lambda v: Decimal(str(v)) if v not in (None, "") else None
    fund = cfg.emergency or cfg.savings
    debt = next((d for d in numbers.get("debts") or [] if str(d.get("n", "")).strip().lower() == cfg.card.lower()), {})
    goal = Goal(cfg.card, -led.balance(card) if card else Decimal(0), dec(debt.get("apr")), fund,
                led.balance(led.account(fund)) if fund else Decimal(0), dec(numbers.get("starter")))
    return review(buys, led.budgets(first, cfg.skip_category), led.scheduled_payees(), month, goal, today, s.plan.left)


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


RUN = {"morning": morning, "sunday": sunday, "review": review_only, "backup": backup}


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
        for key in ("checking", "savings", "house", "emergency"):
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

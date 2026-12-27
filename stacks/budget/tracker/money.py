"""The math. No network, no database, so every rule here has a test in test_money.py."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

# A bill can post a few days before or after its due date (weekends, slow ACH).
GRACE = timedelta(days=5)


@dataclass(frozen=True)
class Bill:
    name: str
    due: date
    amount: Decimal  # positive: what leaves checking


@dataclass(frozen=True)
class Payment:
    """Money that already left checking."""

    on: date
    amount: Decimal  # positive
    payee: str | None = None
    schedule: str | None = None


def next_payday(today: date, payday: date, every: int) -> date:
    """The first payday after today. On payday itself that's the next one, since today's pay is for now."""
    return today + timedelta(days=every - (today - payday).days % every)


def safe_to_spend(checking: Decimal, bills: list[Bill], payday: date, house_transfer: Decimal, buffer: Decimal) -> Decimal:
    """What's left in checking once everything due before payday is paid. Negative means short.

    A bill due on payday comes out of that paycheck, so it doesn't count.
    """
    return checking - sum(b.amount for b in bills if b.due < payday) - house_transfer - buffer


def unpaid(name: str, amount: Decimal, dates: list[date], payments: list[Payment], today: date,
           schedule: str | None = None, payee: str | None = None) -> list[Bill]:
    """The occurrences of one scheduled bill that haven't been paid yet.

    A payment counts if Actual linked it to the schedule, or if the payee matches and the amount is within 10%.
    Each payment covers one occurrence. Unpaid bills drop off once they're more than GRACE overdue.
    """
    left = sorted((p for p in payments if (schedule and p.schedule == schedule)
                   or (payee and p.payee == payee and abs(p.amount - amount) <= amount / 10)), key=lambda p: p.on)
    out = []
    for due in sorted(dates):
        hit = next((p for p in left if abs(p.on - due) <= GRACE), None)
        if hit:
            left.remove(hit)
        elif due >= today - GRACE:
            out.append(Bill(name, due, amount))
    return out


def house_ready(saved: Decimal, target: Decimal, gained: Decimal, days: int, today: date) -> tuple[Decimal, date | None]:
    """(saved per month, date the fund is full) at the recent pace. No date if it isn't growing or is 30+ years off."""
    monthly = gained * Decimal("30.44") / days
    if saved >= target:
        return monthly, today
    if gained <= 0:
        return monthly, None
    wait = int((target - saved) * days / gained) + 1
    return monthly, today + timedelta(days=wait) if wait < 365 * 30 else None


def house_target(m: dict) -> Decimal:
    """Cash needed to buy, from Life OS's "Your numbers". Same formula and defaults as cashNeed() on the page."""
    n = lambda k, default: Decimal(str(m.get(k) if m.get(k) not in (None, "") else default))
    return max(Decimal(0), n("price", 450000) * (n("down", 3.5) + n("close", 3)) / 100 - n("dpa", 0))


def check_in(money: dict, month: str, ef: Decimal | None, house: Decimal | None,
             balances: dict[str, Decimal]) -> tuple[dict | None, list[str]]:
    """This month's Life OS check-in, and the names of debts with no matching account.

    Those keep the balance from the last check-in. With no earlier balance either the check-in is None:
    the page would read a missing debt as paid off.
    """
    snaps = money.get("snap") or {}
    past = [snaps[k] for k in sorted(snaps) if k <= month]
    last = past[-1] if past else {}
    by_name = {k.strip().lower(): v for k, v in balances.items()}
    debts, missing, blocked = {}, [], False
    for d in money.get("debts") or []:
        name = str(d.get("n") or "")
        if name.strip().lower() in by_name:
            debts[d["id"]] = float(max(Decimal(0), -by_name[name.strip().lower()]))
            continue
        missing.append(name)
        old = (last.get("debts") or {}).get(d["id"])
        blocked = blocked or old is None
        debts[d["id"]] = old
    if blocked:
        return None, missing
    pick = lambda now, key: float(now) if now is not None else last.get(key) or 0
    return {"ef": pick(ef, "ef"), "house": pick(house, "house"), "debts": debts,
            "score": last.get("score"), "note": "Filled in by the budget tracker", "auto": True}, missing

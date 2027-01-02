"""The math. No network, no database, so every rule here has a test in test_money.py."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from statistics import median_low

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


def horizon(today: date, first: date, every: int) -> list[date]:
    """The next paydays, up to the first one at least 31 days out, so every monthly bill is in view once."""
    out = [first]
    while (out[-1] - today).days < 31:
        out.append(out[-1] + timedelta(days=every))
    return out


def usual_pay(deposits: list[tuple[date, Decimal]], today: date, first: date, every: int) -> Decimal | None:
    """The typical paycheck: the biggest deposit around each of the last 4 paydays, middle one, rounded down to a real one."""
    found = []
    for n in range(1, 5):
        payday = first - timedelta(days=n * every)
        near = [amount for on, amount in deposits if -3 <= (on - payday).days <= 1 and on <= today]
        found += [max(near)] if near else []
    return median_low(found) if found else None


@dataclass(frozen=True)
class Plan:
    left: Decimal  # safe to spend before `until`. Negative: short by that much, by `until`
    until: date
    held: Decimal  # in checking now, but needed for what comes after the next payday


def safe_to_spend(checking: Decimal, bills: list[Bill], paydays: list[date], today: date, buffer: Decimal,
                  pay: Decimal = Decimal(0), save: Decimal = Decimal(0), save_now: Decimal = Decimal(0),
                  paid_early: bool = False) -> Plan:
    """The steady daily amount that gets through every payday in view, times the days until the next one.

    A bill due on payday comes out of that paycheck. `save` leaves with each paycheck, `save_now` is what's still to
    move this pay period. `paid_early` means the next paycheck is already in checking.
    """
    cash = []
    for i, payday in enumerate(paydays):
        checks = max(0, i - paid_early)
        due = sum(b.amount for b in bills if b.due < payday)
        cash.append(checking + checks * pay - due - save_now - i * save - buffer)
    short = next((i for i, c in enumerate(cash) if c < 0), None)
    if short is not None:
        return Plan(cash[short], paydays[short], Decimal(0))
    days = [(p - today).days for p in paydays]
    left = min(c * days[0] / d for c, d in zip(cash, days))
    return Plan(left, paydays[0], cash[0] - left)


def pending_payee(name: str, payees: dict[str, str]) -> str | None:
    """The id of the payee a pending payment really belongs to. `payees` is id to name.

    While a payment is pending the bank calls it "Sofi Achpayment Post" or "Hold Spotify New York Nyus Release",
    and Actual keeps that as the payee after it clears.
    """
    name = " ".join(name.lower().split())
    hold = name.startswith("hold ")
    plain = name.removeprefix("hold ").removesuffix(" release") if hold else name.removesuffix(" post")
    if plain == name:
        return None
    known = {" ".join(n.lower().split()): i for i, n in payees.items() if n and n.strip()}
    # A hold has the shop's address after its name, so there the start is enough. The longest name wins.
    found = [n for n in known if plain == n or hold and plain.startswith(n + " ")]
    return known[max(found, key=len)] if found else None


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

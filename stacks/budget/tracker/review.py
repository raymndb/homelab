"""The weekly spending review: math and wording. Works on plain data, so it can't change anything in Actual."""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

ZERO = Decimal(0)
WINDOW = 28  # habits are judged on 4 weeks, so weekends and paydays even out
MAX_FLAGS = 5
CASH = re.compile(r"\b(transfer|atm|withdrawal|venmo|zelle|cash app)\b", re.I)  # says nothing about what was bought


@dataclass(frozen=True)
class Buy:
    on: date
    amount: Decimal  # positive: spent. Negative: a refund
    category: str
    payee: str
    fixed: bool = False  # in the Bills group: judged on its budget only, never as a habit
    account: str = ""


@dataclass
class Month:
    """What this month's leftover is made of."""

    income: Decimal  # received, plus the paychecks still to come
    paydays_left: int
    save: Decimal  # the savings already planned for the whole month
    card_pay: Decimal = ZERO  # card payments made or scheduled this month
    card_spent: Decimal = ZERO  # own charges on the card this month


@dataclass
class Goal:
    """Where spare money should go."""

    card: str = ""
    card_owed: Decimal = ZERO
    apr: Decimal | None = None
    savings: str = ""
    saved: Decimal = ZERO
    starter: Decimal | None = None  # the starter emergency fund from Life OS


@dataclass
class Review:
    flags: list[str] = field(default_factory=list)
    spare: Decimal | None = None
    text: str = ""
    title: str = ""


def usd(x: Decimal) -> str:
    return f"{'−' if x < 0 else ''}${abs(x):,.0f}"


def day(d: date) -> str:
    return f"{d:%b} {d.day}"


def month_start(d: date, back: int = 0) -> date:
    n = d.year * 12 + d.month - 1 - back
    return date(n // 12, n % 12 + 1, 1)


def settle(buys: list[Buy]) -> list[Buy]:
    """Purchases that weren't sent back. A refund cancels one purchase of the same amount at the same place."""
    kept = [b for b in buys if b.amount > 0]
    for r in (b for b in buys if b.amount < 0):
        hit = next((b for b in kept if b.payee == r.payee and b.amount == -r.amount and b.on <= r.on), None)
        if hit:
            kept.remove(hit)
    return kept


def totals(buys: list[Buy], since: date, until: date) -> dict[str, Decimal]:
    """Net per category for since <= day <= until."""
    out = defaultdict(lambda: ZERO)
    for b in buys:
        if since <= b.on <= until:
            out[b.category] += b.amount
    return dict(out)


def usual(buys: list[Buy], today: date) -> dict[str, Decimal]:
    """The average of the last 3 full months."""
    t = totals(buys, month_start(today, 3), month_start(today) - timedelta(days=1))
    return {k: v / 3 for k, v in t.items()}


def habit_fix(name: str, recent: list[Buy], target: Decimal) -> str:
    """One concrete thing to do, picked from what the purchases look like."""
    n, total = len(recent), sum(b.amount for b in recent)
    first, *others = sorted(recent, key=lambda b: -b.amount)
    if CASH.search(first.payee) and first.amount >= total / 4:
        return f"Biggest: {first.payee} {usd(first.amount)}. Fix: move it to the category it was really for, so it can be judged."
    if first.amount >= total / 2 and total - first.amount <= target:
        return (f"Mostly one buy, {first.payee} {usd(first.amount)}. Fix: nothing else over "
                f"{usd(max(Decimal(20), target / 4))} in {name} until {day(first.on + timedelta(days=WINDOW))}.")
    keep = int(target * n / total)
    if n >= 4 and keep >= n / 4:  # a cut anyone could stick to
        places = defaultdict(int)
        for b in recent:
            places[b.payee] += 1
        top, count = max(places.items(), key=lambda p: p[1])
        start = f", cutting {top} first ({count} of them)" if count >= 3 else ""
        return f"{n} buys, about {usd(total / n)} each. Fix: {keep} at most in the next 4 weeks{start}."
    big = f"{first.payee} {usd(first.amount)}" + (f" and {others[0].payee} {usd(others[0].amount)}" if others else "")
    limit = max(Decimal(20), min(Decimal(50), first.amount / 2) // 5 * 5)
    return f"{n} buy{'s' if n > 1 else ''}, biggest {big}. Fix: wait 48 hours before anything over {usd(limit)}."


def habits(buys: list[Buy], budgets: dict[str, Decimal], today: date) -> list[tuple[Decimal, str, str]]:
    """(how much over, category, line) for flexible categories that went up: the last 4 weeks against the 12 before.

    Counts as up from $40 and 25% more than usual, and only if it's also over budget: a planned rise isn't drift.
    """
    start = today - timedelta(days=WINDOW - 1)
    now = totals(buys, start, today)
    before = totals(buys, start - timedelta(days=3 * WINDOW), start - timedelta(days=1))
    loose = {b.category for b in buys if not b.fixed}
    kept, out = settle(buys), []
    for name, spent in now.items():
        base = max(ZERO, before.get(name, ZERO) / 3)
        budget = budgets.get(name)
        target = budget * WINDOW * 12 / 365 if budget is not None else base
        recent = [b for b in kept if b.category == name and start <= b.on <= today]
        if name not in loose or not recent or spent - base < max(Decimal(40), base / 4) or spent <= target:
            continue
        was = f"usually {usd(base)}" if base >= 1 else "none in the 12 weeks before"
        out.append((spent - base, name, f"{name}: {usd(spent)} in 4 weeks, {was}. {habit_fix(name, recent, target)}"))
    return sorted(out, reverse=True)


def over_budget(buys: list[Buy], budgets: dict[str, Decimal], today: date, skip=()) -> list[tuple[Decimal, str, str]]:
    """Categories past their budget this month, or on the way there. `skip` already have a habit line."""
    first, nxt = month_start(today), month_start(today, -1)
    length, left = (nxt - first).days, (nxt - today).days - 1
    fixed, out = {b.category for b in buys if b.fixed}, []
    for name, spent in totals(buys, first, today).items():
        budget = budgets.get(name)
        if not budget or name in skip:
            continue
        over = spent - budget
        if name in fixed:
            if over < max(Decimal(10), budget / 20):
                continue
            paid = sorted(b.amount for b in settle(buys) if b.category == name and b.on >= first)
            twice = any(b - a <= b / 50 and b > budget / 2 for a, b in zip(paid, paid[1:]))
            fix = ("check whether it was charged twice" if twice else
                   f"take {usd(over)} off something flexible, or raise the budget in Actual if this is the new price")
            out.append((over, name, f"{name}: {usd(spent)} this month, budget {usd(budget)}. Fix: {fix}."))
        elif over >= 5:
            out.append((over, name, f"{name}: {usd(over)} over its {usd(budget)} budget. Fix: none until {day(nxt)}."))
        elif today.day >= 7 and spent - budget * today.day / length >= max(Decimal(25), budget / 5):
            week = max(ZERO, -over) * 7 / max(left, 7)
            out.append((spent - budget * today.day / length, name,
                        f"{name}: {usd(spent)} of {usd(budget)} already. Fix: {usd(week)} a week at most until {day(nxt)}."))
    return sorted(out, reverse=True)


def subscriptions(buys: list[Buy], known: set[str], today: date) -> list[tuple[Decimal, str, str]]:
    """Charges from the last week that look like a new subscription.

    Either the 2nd or 3rd charge of the same amount about a month apart, or a first charge in Subscriptions from
    somewhere new. `known` are payees with a schedule in Actual. An account's first 5 weeks can't show what's new.
    """
    opened, by = {}, defaultdict(list)
    for b in sorted(buys, key=lambda b: b.on):
        opened.setdefault(b.account, b.on)
    for b in sorted(settle(buys), key=lambda b: b.on):
        by[b.payee].append(b)
    out = []
    for payee, all_ in by.items():
        last = all_[-1]
        if payee in known or (today - last.on).days >= 7 or last.fixed and last.category != "Subscriptions":
            continue
        same = [b for b in all_ if abs(b.amount - last.amount) <= last.amount / 20]
        if (same[0].on - opened[same[0].account]).days < 35:
            continue
        gaps = [(b.on - a.on).days for a, b in zip(same, same[1:])]
        monthly = len(same) in (2, 3) and all(25 <= g <= 35 for g in gaps)
        if monthly or (last.category == "Subscriptions" and len(all_) == 1):
            which = f"charged {len(same)} months in a row" if monthly else "first charge"
            again = last.on + timedelta(days=30)
            out.append((last.amount, payee, f"New subscription? {payee} ${last.amount:,.2f}, {which}. "
                        f"Fix: cancel by {day(again - timedelta(days=2))} and save {usd(last.amount * 12)} a year, or add a schedule in Actual to keep it."))
    return sorted(out, reverse=True)


def leftover(buys: list[Buy], budgets: dict[str, Decimal], m: Month, today: date) -> tuple[Decimal, Decimal]:
    """(left after spending, spare after planned savings and paying down the card), if the rest stays on budget.

    A category counts as its budget, or what's been spent if that's more. Money paid back counts as money in.
    Card charges are already in the spending, so only the part of the payment above them is still to come out.
    """
    spent = totals(buys, month_start(today), today)
    out = sum((max(spent.get(k, ZERO), budgets.get(k, ZERO)) for k in {*spent, *budgets}), ZERO)
    back = sum((-v for k, v in spent.items() if v < 0 and not budgets.get(k)), ZERO)
    left = m.income + back - out
    return left, left - m.save - max(ZERO, m.card_pay - m.card_spent)


def spare_lines(left: Decimal, spare: Decimal, m: Month, g: Goal, room: dict[str, Decimal], safe_now: Decimal,
                until: date) -> list[str]:
    paydown = max(ZERO, m.card_pay - m.card_spent)
    planned = [f"{usd(m.save)} savings"] if m.save >= 1 else []
    planned += [f"{usd(paydown)} toward {g.card}"] if paydown >= 1 else []
    lines = [f"Left over this month: {usd(left)} if the rest stays on budget"
             + (f", before the planned {' and '.join(planned)}." if planned else ".")]
    grew = m.card_spent - m.card_pay
    if grew >= 5 and g.card:
        lines.append(f"{g.card}: {usd(m.card_spent)} charged, {usd(m.card_pay)} paid. "
                     + (f"Send {usd(grew)} more so it doesn't grow." if spare >= 0 else f"That adds {usd(grew)} to what's owed."))
    if spare < 10:
        if spare > -1:
            return lines + ["Nothing extra to move: the plan uses all of it."]
        cut = max(room, key=room.get) if room else ""
        fix = (f"spend {usd(-spare)} under budget on {cut}" if cut and room[cut] >= -spare
               else f"bills and groceries only until {day(until)}")
        return lines + [f"Nothing extra to move: that's {usd(-spare)} short. Fix: {fix}."]
    spare = spare // 5 * 5  # round down
    starting = bool(g.savings) and g.starter is not None and g.saved < g.starter
    if g.card and g.card_owed > 0 and not starting:
        spare = min(spare, g.card_owed)
        lines.append(f"You could send {usd(spare)} extra to {g.card}"
                     + (f". That saves about {usd(spare * g.apr / 100)} a year in interest." if g.apr else "."))
    else:
        lines.append(f"You could move {usd(spare)} more to savings"
                     + (f": it's at {usd(g.saved)} of your {usd(g.starter)} starter fund. After that, extra goes to {g.card}."
                        if starting and g.card else "."))
    if m.paydays_left > 1:
        lines.append(f"That's about {usd(spare / m.paydays_left)} from each of the {m.paydays_left} paychecks left this month.")
    elif m.paydays_left:
        lines.append("Do it after this month's last paycheck.")
    elif safe_now < spare:
        lines.append(f"Only {usd(max(ZERO, safe_now))} of it is safe to move before payday.")
    return lines


def review(buys: list[Buy], budgets: dict[str, Decimal], known: set[str], m: Month | None, g: Goal, today: date,
           safe_now: Decimal = ZERO) -> Review:
    first = month_start(today)
    ups = habits(buys, budgets, today)
    subs = subscriptions(buys, known, today)
    over = over_budget(buys, budgets, today, {name for _, name, _ in ups})
    flagged = ups[:3] + subs[:2] + over + ups[3:] + subs[2:]
    out = Review([line for *_, line in flagged])
    lines = ["• " + f for f in out.flags[:MAX_FLAGS]]
    if len(out.flags) > MAX_FLAGS:
        lines.append("Also: " + ", ".join(name for _, name, _ in flagged[MAX_FLAGS:]) + ".")
    if not lines:
        lines.append("No habits creeping up.")

    spent, avg = totals(buys, first, today), usual(buys, today)
    fixed = {b.category for b in buys if b.fixed}
    names = sorted({k for k in {*spent, *budgets, *avg} if k not in fixed
                    and max(spent.get(k, ZERO), budgets.get(k, ZERO)) >= 1}, key=lambda k: (-spent.get(k, ZERO), k))
    lines += ["", f"{today:%B}, day {today.day}: spent / budget (3-month average)"]
    for k in names:
        lines.append(f"{k} {usd(spent.get(k, ZERO))} / {usd(budgets[k]) if k in budgets else 'none'} ({usd(max(ZERO, avg.get(k, ZERO)))})")
    bills = [sum((d.get(k, ZERO) for k in fixed), ZERO) for d in (spent, budgets, avg)]
    if bills[1]:
        lines.append(f"Bills {usd(bills[0])} / {usd(bills[1])} ({usd(bills[2])})")

    if m:
        left, out.spare = leftover(buys, budgets, m, today)
        room = {k: budgets[k] - spent.get(k, ZERO) for k in names if k in budgets}
        lines += ["", *spare_lines(left, out.spare, m, g, room, safe_now, month_start(today, -1))]
    else:
        lines += ["", "No recent paycheck found, so no leftover this week."]

    n = len(out.flags)
    spare = out.spare // 5 * 5 if out.spare is not None else ZERO
    out.title = "Spending review: " + (f"{n} thing{'s' if n > 1 else ''} to fix" if n else "on track") + (
        f", {usd(spare)} spare" if spare >= 10 else "")
    out.text = "\n".join(lines)
    return out

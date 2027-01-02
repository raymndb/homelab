"""Reads what the math needs out of Actual. Nothing here changes the budget except sync_banks and add_categories."""

import json
import logging
from collections import Counter
from contextlib import contextmanager
from datetime import date, timedelta
from decimal import Decimal
from tempfile import TemporaryDirectory

from actual import Actual
from actual.database import Schedules, Transactions
from actual.queries import create_category, get_accounts, get_budgets, get_categories, get_payees, get_transactions
from actual.schedules import Schedule
from sqlmodel import select

from money import GRACE, Bill, Payment, pending_payee, unpaid
from review import Buy

log = logging.getLogger("tracker")
CATEGORIES = {"Bills": ["Rent", "Car", "Debt"], "Flexible": ["Food", "Fun"], "Goals": ["House fund"]}


class LedgerError(Exception):
    """Something Ray has to fix, worded for a phone notification."""


@contextmanager
def open_ledger(cfg, today: date):
    with TemporaryDirectory() as tmp:
        with Actual(cfg.actual_url, password=cfg.actual_password, file=cfg.actual_file, data_dir=tmp) as actual:
            yield Ledger(actual, today)


def dollars(cents: int) -> Decimal:
    return Decimal(cents) / 100


class Ledger:
    """The budget as of today. Transactions dated later are left out, the way Actual's own balances do it."""

    def __init__(self, actual: Actual, today: date):
        self.actual, self.s, self.today = actual, actual.session, today

    def accounts(self):
        return [a for a in get_accounts(self.s) if not a.closed]

    def account(self, name: str):
        found = [a for a in self.accounts() if a.name.strip().lower() == name.strip().lower()]
        if len(found) != 1:
            raise LedgerError(f"{'No' if not found else 'More than one'} open account called “{name}” in Actual.")
        return found[0]

    def every(self, account=None, since: date | None = None) -> list[Transactions]:
        """Newest first, splits as their parts, starting balances included."""
        return [t for t in get_transactions(self.s, since, self.today + timedelta(days=1), account=account)
                if not t.is_parent]

    def balance(self, account) -> Decimal:
        return dollars(sum(t.amount for t in self.every(account)))

    def balances(self) -> dict[str, Decimal]:
        return {a.name: self.balance(a) for a in self.accounts()}

    def transactions(self, account=None, since: date | None = None) -> list[Transactions]:
        return [t for t in self.every(account, since) if not t.starting_balance_flag]

    def bills(self, checking, payday: date, skip_transfers_to=()) -> list[Bill]:
        """Unpaid scheduled bills that come out of checking before that date. Skips transfers to the given accounts."""
        today = self.today
        payees = {p.id: p for p in get_payees(self.s)}
        schedules = [(sch, {c["field"]: c for c in json.loads(sch.rule.conditions)}) for sch in
                     self.s.exec(select(Schedules).where(Schedules.tombstone == 0, Schedules.completed == 0)).all()]
        ids = {cond.get("description", {}).get("value") for _, cond in schedules}
        billed = {i: p.name for i, p in payees.items() if i in ids and p.name}

        def payee_of(t):
            if t.payee_id in billed or t.payee_id not in payees:
                return t.payee_id
            return pending_payee(payees[t.payee_id].name or "", billed) or t.payee_id

        payments = [Payment(t.get_date(), dollars(-t.amount), payee_of(t), t.schedule_id)
                    for t in self.transactions(checking, today - 3 * GRACE) if t.amount < 0]
        out = []
        for sch, cond in schedules:
            amount = cond.get("amount", {}).get("value")
            if isinstance(amount, dict):  # "between": plan for the bigger bill
                amount = max(amount.values(), key=abs)
            when = cond.get("date", {}).get("value")
            if not amount or not when:
                continue
            payee_id = cond.get("description", {}).get("value")
            account_id = cond.get("acct", {}).get("value")
            payee = payees.get(payee_id)
            transfer_to = payee.transfer_acct if payee else None
            if amount > 0:
                # Income, unless it's a transfer scheduled from the other side, like a loan payment from checking.
                if transfer_to != checking.id or not account_id:
                    continue
                transfer_to = account_id
                payee_id = next((p.id for p in payees.values() if p.transfer_acct == account_id), None)
            elif account_id and account_id != checking.id:
                continue
            if transfer_to and transfer_to in {a.id for a in skip_transfers_to}:
                continue
            start = today - 2 * GRACE
            dates = ([date.fromisoformat(when[:10])] if isinstance(when, str)
                     else Schedule.model_validate(when).xafter(start, 60))
            name = sch.name or (payee.name if payee and payee.name else "Bill")
            out += unpaid(name, dollars(abs(amount)), [d for d in dates if start <= d < payday],
                          payments, today, sch.id, payee_id)
        return sorted(out, key=lambda b: b.due)

    def deposits(self, account, since: date) -> Decimal:
        return dollars(sum(t.amount for t in self.transactions(account, since) if t.amount > 0))

    def income(self, account, since: date) -> list[tuple[date, Decimal]]:
        """Money in that isn't a transfer between accounts here."""
        return [(t.get_date(), dollars(t.amount)) for t in self.transactions(account, since)
                if t.amount > 0 and not t.transferred_id and not (t.payee and t.payee.transfer_acct)]

    def growth(self, account, window: int = 90) -> tuple[Decimal, int] | None:
        """(change, days) over the last 90 days, or since the account's first day. None under 4 weeks."""
        every, today = self.every(account), self.today
        if not every:
            return None
        days = min(window, (today - every[-1].get_date()).days)
        if days < 28:
            return None
        start = today - timedelta(days=days)
        return dollars(sum(t.amount for t in every if t.get_date() > start and not t.starting_balance_flag)), days

    def spent(self, since: date, skip: str = ""):
        """(transaction, category name) for everything that counts as spending, refunds included.

        Transfers, income, off-budget accounts and the skipped category don't count.
        """
        for t in self.transactions(since=since):
            if t.account.offbudget or t.transferred_id or (t.payee and t.payee.transfer_acct):
                continue
            if t.category is None:
                if t.amount < 0:
                    yield t, "Uncategorized"
            elif not t.category.is_income and t.category.name.strip().lower() != skip.strip().lower():
                yield t, t.category.name

    def spending(self, since: date, skip: str = "") -> Counter:
        """Spent by category, refunds taken off."""
        out = Counter()
        for t, name in self.spent(since, skip):
            out[name] -= dollars(t.amount)
        return Counter({k: v for k, v in out.items() if v > 0})

    def buys(self, since: date, skip: str = "") -> list[Buy]:
        return [Buy(t.get_date(), dollars(-t.amount), name, (t.payee.name if t.payee else "") or "Unknown",
                    bool(t.category and t.category.group and t.category.group.name.strip().lower() == "bills"), t.account.name)
                for t, name in self.spent(since, skip) if t.amount]

    def budgets(self, month: date, skip: str = "") -> dict[str, Decimal]:
        """This month's budget by category, without income and the skipped category."""
        return {b.category.name: dollars(b.amount) for b in get_budgets(self.s, month)
                if b.category and b.amount and not b.category.is_income
                and b.category.name.strip().lower() != skip.strip().lower()}

    def scheduled_payees(self) -> set[str]:
        names = {p.id: p.name for p in get_payees(self.s)}
        rules = [json.loads(s.rule.conditions) for s in self.s.exec(select(Schedules).where(Schedules.tombstone == 0)).all()]
        return {names[c["value"]] for conds in rules for c in conds
                if c["field"] == "description" and isinstance(c.get("value"), str) and names.get(c["value"])}

    def paid_to(self, account, since: date) -> Decimal:
        """Transfers in from other accounts here, like card payments from checking."""
        return dollars(sum(t.amount for t in self.transactions(account, since)
                           if t.amount > 0 and (t.transferred_id or (t.payee and t.payee.transfer_acct))))

    def sync_banks(self) -> list[str]:
        """Pull new transactions for every linked account. Returns the names of the ones that failed."""
        # Actual can keep SimpleFIN's key per budget. actualpy 0.23 doesn't say which budget is asking, and
        # without this the server answers "not configured" and the sync is skipped without an error.
        self.actual._requests_session.headers["X-Actual-File-Id"] = self.actual.file.file_id
        failed = []
        for a in self.accounts():
            every = get_transactions(self.s, account=a)
            # The first sync also sets the starting balance. Actual does that itself when you link the account.
            if not a.account_sync_source or not every:
                continue
            try:
                if not self.actual.bank_sync_status(a.account_sync_source.lower()).data.configured:
                    raise LedgerError("no bank sync key in Actual")
                # Look back a month, not just to the newest transaction: some post late. Known ones are matched by id.
                since = max(self.today - timedelta(days=30), every[-1].get_date())
                self.actual.run_bank_sync(a, start_date=since, run_rules=True, strict_rules=False)
                self.actual.commit()
            except Exception as e:
                self.s.rollback()
                log.warning("bank sync failed for %s: %s", a.name, e)
                failed.append(a.name)
        return failed

    def add_categories(self) -> list[str]:
        have = {c.name.strip().lower() for c in get_categories(self.s)}
        new = []
        for group, names in CATEGORIES.items():
            for name in names:
                if name.lower() not in have:
                    create_category(self.s, name, group)
                    new.append(name)
        self.actual.commit()
        return new

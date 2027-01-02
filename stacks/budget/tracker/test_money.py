from datetime import date, timedelta
from decimal import Decimal as D

from money import (Bill, Payment, check_in, horizon, house_ready, house_target, next_payday, pending_payee,
                   safe_to_spend, unpaid, usual_pay)

FRI = date(2027, 1, 8)  # a payday
TODAY = date(2027, 1, 4)


# --- next_payday ---

def test_payday_later_this_week():
    assert next_payday(TODAY, FRI, 7) == FRI


def test_payday_today_means_the_next_one():
    assert next_payday(FRI, FRI, 7) == date(2027, 1, 15)
    assert next_payday(FRI, FRI, 14) == date(2027, 1, 22)


def test_payday_works_from_any_past_or_future_payday():
    assert next_payday(date(2027, 3, 1), FRI, 14) == date(2027, 3, 5)
    assert next_payday(date(2026, 12, 20), FRI, 14) == date(2026, 12, 25)


# --- horizon, usual_pay ---

def test_horizon_sees_a_month_of_bills():
    assert [d.day for d in horizon(TODAY, FRI, 7)] == [8, 15, 22, 29, 5]
    assert len(horizon(TODAY, FRI, 14)) == 3


def test_usual_pay_ignores_one_big_check_and_other_deposits():
    paid = [(date(2027, 1, 1), D(1000)), (date(2026, 12, 24), D(1000)), (date(2026, 12, 18), D(1400)),
            (date(2026, 12, 18), D(30)), (date(2026, 12, 14), D(5000)), (date(2026, 12, 11), D(1000))]
    assert usual_pay(paid, TODAY, FRI, 7) == D(1000)
    assert usual_pay([], TODAY, FRI, 7) is None


# --- safe_to_spend ---

def one(checking, bills, payday=FRI, today=TODAY, **kw):
    return safe_to_spend(D(checking), bills, [payday], today, kw.pop("buffer", D(0)), **kw).left


def test_takes_off_bills_savings_and_buffer():
    bills = [Bill("Phone", date(2027, 1, 6), D(60)), Bill("Gym", date(2027, 1, 7), D(90))]
    assert one(1000, bills, save_now=D(200), buffer=D(100)) == D(550)


def test_bill_due_on_payday_comes_out_of_that_paycheck():
    bills = [Bill("Rent", FRI, D(900)), Bill("Phone", FRI - timedelta(days=1), D(60))]
    assert one(1000, bills) == D(940)


def test_payday_today_counts_todays_bill_and_the_rest_of_the_new_period():
    payday = next_payday(FRI, FRI, 7)
    bills = [Bill("Rent", FRI, D(900)), Bill("Phone", date(2027, 1, 14), D(60)), Bill("Gym", payday, D(90))]
    assert one(2000, bills, payday, FRI) == D(1040)


def test_can_go_negative():
    assert one(100, [Bill("Rent", TODAY, D(900))], save_now=D(50), buffer=D(25)) == D(-875)


def test_keeps_cents():
    assert one("100.10", [Bill("App", TODAY, D("0.20"))]) == D("99.90")


TWO = [FRI, FRI + timedelta(days=7)]  # 4 and 11 days away


def test_holds_money_back_for_rent_due_just_after_payday():
    rent = [Bill("Rent", FRI, D(1200))]
    p = safe_to_spend(D(1000), rent, TWO, TODAY, D(0), pay=D(750))
    # 1000 + 750 - 1200 = 550 has to last 11 days: 50 a day, so 200 for the 4 days until payday
    assert (p.left, p.until, p.held) == (D(200), FRI, D(800))


def test_a_light_month_ahead_never_raises_it_past_whats_in_checking():
    p = safe_to_spend(D(100), [], TWO, TODAY, D(0), pay=D(5000))
    assert (p.left, p.held) == (D(100), D(0))


def test_savings_leave_with_every_paycheck():
    p = safe_to_spend(D(1000), [Bill("Rent", FRI, D(1000))], TWO, TODAY, D(0), pay=D(750), save=D(100), save_now=D(100))
    assert p.left == D(200)  # (1000 + 750 - 1000 - 200) / 11 * 4


def test_short_later_is_said_now():
    p = safe_to_spend(D(500), [Bill("Tuition", FRI, D(2000))], TWO, TODAY, D(0), pay=D(1000))
    assert (p.left, p.until) == (D(-500), TWO[1])


def test_a_check_that_came_early_isnt_counted_twice():
    rent = [Bill("Rent", FRI, D(1200))]
    p = safe_to_spend(D(1750), rent, TWO, TODAY, D(0), pay=D(750), paid_early=True)
    assert p.left == D(200)


def test_spending_it_exactly_keeps_the_daily_amount_the_same():
    rent = [Bill("Rent", FRI, D(1200))]
    p = safe_to_spend(D(1000) - 50, rent, TWO, TODAY + timedelta(days=1), D(0), pay=D(750))
    assert p.left == D(150)


# --- unpaid ---

def test_linked_payment_covers_the_bill_even_if_the_amount_changed():
    paid = [Payment(TODAY, D(80), schedule="s1")]
    assert unpaid("Power", D(60), [date(2027, 1, 6)], paid, TODAY, schedule="s1") == []


def test_unlinked_payment_needs_payee_and_a_close_amount():
    due = [date(2027, 1, 6)]
    assert unpaid("Power", D(60), due, [Payment(TODAY, D(62), payee="p1")], TODAY, "s1", "p1") == []
    assert len(unpaid("Power", D(60), due, [Payment(TODAY, D(20), payee="p1")], TODAY, "s1", "p1")) == 1
    assert len(unpaid("Power", D(60), due, [Payment(TODAY, D(60), payee="p2")], TODAY, "s1", "p1")) == 1


def test_no_payee_never_matches_payments_without_one():
    assert len(unpaid("Misc", D(60), [TODAY], [Payment(TODAY, D(60))], TODAY)) == 1


def test_one_payment_covers_one_week():
    # Jan 1's bill posted late, on the 4th. It must not hide the one due Jan 8.
    due = [date(2027, 1, 1), date(2027, 1, 8)]
    assert [b.due for b in unpaid("Gym", D(20), due, [Payment(TODAY, D(20), schedule="s1")], TODAY, "s1")] == [due[1]]


def test_overdue_bills_count_for_a_few_days_then_drop():
    due = [date(2026, 12, 20), date(2027, 1, 2)]
    assert [b.due for b in unpaid("Water", D(20), due, [], TODAY)] == [due[1]]


# --- pending_payee ---

PAYEES = {"sofi": "Sofi Achpayment", "car": "Stmarys Op Web Loan Pay", "spotify": "Spotify", "apple": "Apple"}


def test_pending_names_find_the_real_payee():
    assert pending_payee("Sofi Achpayment Post", PAYEES) == "sofi"
    assert pending_payee("Stmarys Op Web Loan Pay Post", PAYEES) == "car"
    assert pending_payee("Hold Spotify New York Nyus Release", PAYEES) == "spotify"


def test_only_pending_names_are_changed():
    assert pending_payee("Spotify New York", PAYEES) is None
    assert pending_payee("Sofi Achpayment", PAYEES) is None
    assert pending_payee("Sofi Loan Post", PAYEES) is None
    assert pending_payee("Hold Applebees Boston Maus Release", PAYEES) is None
    assert pending_payee("", PAYEES) is None


# --- house fund ---

def test_house_pace():
    monthly, when = house_ready(D(3000), D(6000), D(900), 90, TODAY)
    assert round(monthly) == 304
    assert when == TODAY + timedelta(days=301)


def test_house_done_flat_or_far_off():
    assert house_ready(D(6000), D(6000), D(0), 90, TODAY)[1] == TODAY
    assert house_ready(D(10), D(6000), D(0), 90, TODAY)[1] is None
    assert house_ready(D(10), D(6000), D(-50), 90, TODAY)[1] is None
    assert house_ready(D(10), D(60000), D(1), 90, TODAY)[1] is None


def test_house_target_matches_the_page():
    assert house_target({}) == D(29250)
    assert house_target({"price": 400000, "down": 5, "close": 3, "dpa": 10000}) == D(22000)


# --- check_in ---

MONEY = {"debts": [{"id": "a", "n": "Car loan"}, {"id": "b", "n": "Card"}]}


def test_check_in_matches_debts_by_name():
    snap, missing = check_in(MONEY, "2027-01", D(500), D(900), {"car loan ": D(-8000), "Card": D(12)})
    assert snap["debts"] == {"a": 8000.0, "b": 0.0}  # a card in credit isn't a debt
    assert (snap["ef"], snap["house"], snap["auto"], missing) == (500.0, 900.0, True, [])


def test_check_in_refuses_to_report_an_unknown_debt_as_zero():
    assert check_in(MONEY, "2027-01", D(500), D(900), {"Card": D(-5)}) == (None, ["Car loan"])


def test_check_in_carries_forward_what_actual_does_not_know():
    old = {"ef": 100, "house": 50, "debts": {"a": 8100}, "score": 700}
    money = MONEY | {"snap": {"2026-12": old, "2027-02": {"ef": 9}}}
    snap, missing = check_in(money, "2027-01", D(500), None, {"Card": D(-5)})
    assert snap["debts"] == {"a": 8100, "b": 5.0}
    assert (snap["ef"], snap["house"], snap["score"], missing) == (500.0, 50, 700, ["Car loan"])

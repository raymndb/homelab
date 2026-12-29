from datetime import date, timedelta
from decimal import Decimal as D

from review import (Buy, Goal, Month, habits, leftover, month_start, over_budget, review, settle, subscriptions, usual)

TODAY = date(2027, 3, 14)  # a Sunday


def ago(days, amount, category="Eating out", payee="Cafe", **kw):
    return Buy(TODAY - timedelta(days=days), D(amount), category, payee, **kw)


def steady(category, amount, payee="Cafe"):
    """One buy of `amount` in each of the 3 earlier 4-week windows."""
    return [ago(28 * n + 10, amount, category, payee) for n in (1, 2, 3)]


def test_month_start():
    assert month_start(date(2027, 1, 31), 3) == date(2026, 10, 1)
    assert month_start(date(2026, 12, 5), -1) == date(2027, 1, 1)


def test_a_refund_cancels_the_purchase():
    buys = [ago(9, 64, payee="Best Buy"), ago(8, 20, payee="Best Buy"), ago(5, -64, payee="Best Buy")]
    assert [b.amount for b in settle(buys)] == [D(20)]


def test_usual_is_the_last_three_full_months():
    buys = [Buy(date(2027, 2, 3), D(90), "Fun", "x"), Buy(date(2026, 12, 1), D(30), "Fun", "x"),
            Buy(date(2026, 11, 30), D(500), "Fun", "x"), Buy(date(2027, 3, 1), D(500), "Fun", "x")]
    assert usual(buys, TODAY) == {"Fun": D(40)}


# --- habits ---

def test_frequent_habit_gets_a_number_to_stick_to():
    buys = steady("Eating out", 100) + [ago(d, 20, payee="Dunkin" if d % 2 else "Cafe") for d in range(1, 16)]
    [(over, name, line)] = habits(buys, {"Eating out": D(225)}, TODAY)
    assert (over, name) == (D(200), "Eating out")
    assert line == ("Eating out: $300 in 4 weeks, usually $100. 15 buys, about $20 each. "
                    "Fix: 10 at most in the next 4 weeks, cutting Dunkin first (8 of them).")


def test_one_big_buy_is_called_that():
    buys = steady("Shopping", 50) + [ago(3, 400, "Shopping", "UNIQLO"), ago(5, 30, "Shopping", "Target")]
    [(_, _, line)] = habits(buys, {"Shopping": D(250)}, TODAY)
    assert "Mostly one buy, UNIQLO $400. Fix: nothing else over $58 in Shopping until Apr 8." in line


def test_a_cut_nobody_could_keep_names_the_big_buys_instead():
    buys = [ago(1, 189, "Health", "Eye doctor"), ago(2, 111, "Health", "Glasses")] + [ago(d, 20, "Health", "CVS") for d in range(3, 9)]
    [(_, _, line)] = habits(buys, {"Health": D(100)}, TODAY)
    assert "8 buys, biggest Eye doctor $189 and Glasses $111. Fix: wait 48 hours before anything over $50." in line
    assert "none in the 12 weeks before" in line


def test_cash_and_transfers_need_a_real_category():
    [(_, _, line)] = habits([ago(1, 282, "General", "Transfer to Apple Pay")], {"General": D(50)}, TODAY)
    assert "Fix: move it to the category it was really for" in line


def test_no_flag_when_it_is_within_budget_small_or_a_bill():
    assert habits(steady("Eating out", 50) + [ago(2, 150)], {"Eating out": D(225)}, TODAY) == []
    assert habits(steady("Fun", 50) + [ago(2, 80, "Fun")], {}, TODAY) == []
    assert habits([ago(2, 900, "Rent", fixed=True)], {"Rent": D(100)}, TODAY) == []


def test_steady_overspending_is_not_drift():
    assert habits(steady("Eating out", 400) + [ago(2, 400)], {"Eating out": D(225)}, TODAY) == []


# --- budget ---

def test_over_budget_and_on_the_way():
    buys = [ago(2, 260), ago(3, 150, "Groceries"), ago(3, 20, "Fun")]
    lines = [line for *_, line in over_budget(buys, {"Eating out": D(225), "Groceries": D(160), "Fun": D(80)}, TODAY)]
    assert "Eating out: $35 over its $225 budget. Fix: none until Apr 1." in lines
    assert "Groceries: $150 of $160 already. Fix: $4 a week at most until Apr 1." in lines
    assert len(lines) == 2


def test_pace_waits_a_week():
    early = date(2027, 3, 3)
    assert over_budget([Buy(early, D(100), "Groceries", "x")], {"Groceries": D(160)}, early) == []


def test_a_bill_charged_twice():
    buys = [ago(1, 337, "Car Payment", "Bank", fixed=True), ago(9, 337, "Car Payment", "Bank", fixed=True)]
    assert "charged twice" in over_budget(buys, {"Car Payment": D(337)}, TODAY)[0][2]
    assert over_budget(buys[:1], {"Car Payment": D(337)}, TODAY) == []


# --- subscriptions ---

OLD = [ago(150, 5, "Fun", "Old")]


def test_second_monthly_charge_is_a_new_subscription():
    buys = OLD + [ago(32, "13.99", "Fun", "Streamy"), ago(2, "13.99", "Fun", "Streamy")]
    [(_, _, line)] = subscriptions(buys, set(), TODAY)
    assert line.startswith("New subscription? Streamy $13.99, charged 2 months in a row. Fix: cancel by Apr 9 and save $168 a year")
    assert subscriptions(buys, {"Streamy"}, TODAY) == []


def test_first_charge_counts_in_the_subscriptions_category():
    assert "first charge" in subscriptions(OLD + [ago(1, 11, "Subscriptions", "Cloud")], set(), TODAY)[0][2]
    assert subscriptions(OLD + [ago(1, 11, "Shopping", "Cloud")], set(), TODAY) == []


def test_things_that_only_look_like_subscriptions():
    every_two_weeks = [ago(d, 20, "Shopping", "Klarna") for d in (30, 16, 2)]
    old = [ago(d, 24, "Subscriptions", "Spotify") for d in (122, 92, 61, 31, 1)]
    not_this_week = [ago(40, 9, "Fun", "App"), ago(10, 9, "Fun", "App")]
    assert subscriptions(OLD + every_two_weeks + old + not_this_week, set(), TODAY) == []


def test_a_new_account_cannot_say_what_is_new():
    buys = OLD + [ago(31, 16, "Shopping", "Prime", account="AMEX"), ago(1, 16, "Shopping", "Prime", account="AMEX")]
    assert subscriptions(buys, set(), TODAY) == []


# --- leftover ---

BUDGETS = {"Rent": D(750), "Eating out": D(200)}
RENT = ago(100, 750, "Rent", "Landlord", fixed=True)  # makes Rent a bill


def test_leftover_uses_the_budget_or_whats_spent_if_more():
    buys = [ago(1, 260), ago(2, -40, "Paid back"), ago(40, 999)]
    m = Month(income=D(2000), paydays_left=2, save=D(200), card_pay=D(150), card_spent=D(60))
    assert leftover(buys, BUDGETS, m, TODAY) == (D(1030), D(740))


def text(m, g, buys=(), safe=D(0)):
    return review([RENT, *buys], BUDGETS, set(), m, g, TODAY, safe)


CARD = Goal("AMEX", D(5000), D("28.74"), "Savings", D(700), D(2000))


def test_spare_goes_to_the_starter_fund_first():
    r = text(Month(D(1500), 2, D(100), D(150)), CARD)
    assert r.title == "Spending review: on track, $300 spare"
    assert "You could move $300 more to savings: it's at $700 of your $2,000 starter fund." in r.text
    assert "about $150 from each of the 2 paychecks" in r.text


def test_then_the_card_with_the_interest_it_saves():
    full = Goal("AMEX", D(5000), D("28.74"), "Savings", D(2000), D(2000))
    r = text(Month(D(1500), 0, D(100), D(150)), full, safe=D(120))
    assert "You could send $300 extra to AMEX. That saves about $86 a year in interest." in r.text
    assert "Only $120 of it is safe to move before payday." in r.text


def test_card_charges_beyond_the_payment_are_pointed_out():
    r = text(Month(D(1300), 1, D(100), D(150), D(250)), CARD)
    assert "AMEX: $250 charged, $150 paid. Send $100 more so it doesn't grow." in r.text
    assert "You could move $250 more to savings" in r.text


def test_an_overspent_month_never_suggests_moving_money():
    r = text(Month(D(700), 1, D(100), D(150), D(900)), CARD)
    assert "That adds $750 to what's owed." in r.text and "Fix: bills and groceries only until Apr 1." in r.text
    assert "You could" not in r.text and "Send" not in r.text and "spare" not in r.title


def test_says_so_when_nothing_is_spare():
    r = text(Month(D(1158), 1, D(100), D(150)), CARD)
    assert "Nothing extra to move: that's $42 short. Fix: spend $42 under budget on Eating out." in r.text
    assert "No recent paycheck" in text(None, CARD).text


def test_new_subscriptions_are_not_buried():
    ups = [ago(1, 100, f"C{i}", "x") for i in range(6)]
    buys = OLD + ups + [ago(32, 14, "Fun", "Streamy"), ago(2, 14, "Fun", "Streamy")]
    assert "• New subscription? Streamy" in review(buys, {}, set(), None, CARD, TODAY).text


def test_message_fits_in_a_notification():
    buys = [ago(d, 90, f"Category number {c}", f"Some very long merchant name {c}{d}") for c in range(25) for d in range(1, 9)]
    budgets = {f"Category number {c}": D(50) for c in range(25)}
    r = review(buys, budgets, set(), Month(D(4000), 2, D(400)), CARD, TODAY)
    assert "Also:" in r.text and len(r.text.encode()) < 4000

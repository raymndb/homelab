# budget

Actual Budget (`:5006`) is the ledger. `tracker/` adds what it doesn't do:

- **8:45 am:** pulls bank transactions, then sends safe to spend until payday to my phone
- **sunday 6:40 pm:** the week's spending, house fund pace, and fills in the month's Life OS check-in
- **right after that:** a spending review as its own message. habits creeping up with one fix each, every flexible category against its budget and the 3-month average, and what's spare for savings or the card
- **3:30 am:** backs up Actual's data to `backups/`, keeps 14

safe to spend looks about a month ahead: checking + the paychecks to come − every bill due − savings from each check − buffer. it's the steady daily amount that never runs short, times the days until payday. so rent due right after payday is already held back

## setup

1. on docker-host, in `~/homelab/stacks/budget`: `mkdir -p data backups && cp .env.example .env && docker compose up -d actual`
2. Actual needs HTTPS. turn on HTTPS certificates in the Tailscale admin console, then `sudo tailscale serve --bg 5006` and open the address it prints
3. set a password and pick "start fresh"
4. add accounts, through SimpleFIN or a CSV import. name each loan and card exactly like the debt in Life OS, that's how the check-in matches them
5. add a schedule for every bill. making it from a real transaction is best, since the payee then matches when the bank reports it
6. fill in `.env`, then `docker compose run --rm tracker python tracker.py setup`. it checks the settings and adds the categories
7. `docker compose up -d`, then `docker exec budget-tracker python tracker.py morning` to get one on the phone now

add `--dry-run` to `morning`, `sunday` or `review` to print it instead of sending it. `review` is the spending review on its own, without a bank sync.

## good to know

- a bill due on payday comes out of that paycheck. if the check can't cover it, the money is held back now
- credit card purchases don't lower the number until the card is paid. schedule the card payment as a bill
- a bill the tracker can't match to a payment stays on the list up to 5 days past due, so the number can be too low but the message shows why
- the bank renames pending payments (`… Post`, `Hold … Release`). the tracker still matches those to their bill
- on a shared card, put the other person's charges in their own category and set `SKIP_CATEGORY` to it, so they don't count as my spending
- a check-in saved by hand in Life OS beats the tracker's for that month
- backups sit on the same NVMe as everything else until the drives come

## the spending review

it only reads Actual and suggests. it never moves money or changes the budget

- **habits:** the last 4 weeks against the 12 before. flagged when a category is up 25% and $40, and over budget too. bills are only checked against their budget
- **new subscriptions:** the 2nd or 3rd charge of the same amount a month apart, or a first charge in `Subscriptions`. a schedule in Actual marks it as known
- **left over:** paychecks for the month − each category's budget, or what's spent if that's more. then it takes off the planned savings and the card payment
- **where it goes:** savings until the starter fund in Life OS is full, then the card in `CARD_ACCOUNT`

## restore

`docker compose down`, move `data` aside, `tar xzf backups/actual-<date>.tar.gz`, `docker compose up -d`

## tests

in `tracker/`: `pip install -r requirements.txt pytest && pytest`

---
name: seed-expense
description: Add realistic Indian sample expenses (₹ amounts, Indian merchants like Swiggy, Ola, Jio) for an existing user in the local Spendly SQLite database.
argument-hint: "[user email | latest] [count, default 10] [days back, default 30]"
disable-model-invocation: true
---

# Seed Indian sample expenses

Add sample expenses for a user who **already exists** in the local `expense_tracker.db`, so the app has data to display.

## Rules

- Always use the bundled script `seed_expenses.py`. Don't write your own INSERTs or make up expenses by hand. The script uses only the categories in `database/db.py` (`CATEGORIES`), stores dates as `YYYY-MM-DD` and never creates dates in the future.
- Never create users here. If the user doesn't exist, stop and suggest running `/seed-user` first.
- Never change or delete existing expenses. This skill only adds new ones, so running it again adds more.
- Run from the project root with `venv/bin/python`.

## Arguments

Arguments: `$ARGUMENTS`

1. **User**: an email address, or `latest`. If no argument was given, use `latest`, which means the most recently created user, and say which user that was.
2. **Count**: the number of expenses, 1–100. The default is 10.
3. **Days**: spread the dates over the last N days, ending today. The default is 30.

## Run it

```bash
venv/bin/python .claude/skills/seed-expense/seed_expenses.py <email|latest> [count] [days]
```

- `NO_USER:` means no user matched. Report that and suggest `/seed-user`. Don't retry with a different user unless the user asks.
- `COUNT must be...` or `DAYS must be...` means an argument is out of range. Report the allowed range.

## Report back

Show the user (id, name, email), then the added expenses as a table: date, category, amount in ₹, description. Add a short total by category and the grand total, plus how many expenses that user has now. Remind them they can log in to see the data.

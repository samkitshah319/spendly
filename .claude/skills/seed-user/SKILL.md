---
name: seed-user
description: Add one realistic Indian test user (name, email, hashed password) to the local Spendly SQLite database for manual testing.
argument-hint: "[optional: full name] [optional: password]"
disable-model-invocation: true
---

# Seed an Indian test user

Add a single user to the local `expense_tracker.db` so it can be used to log in through the browser.

## Rules

- **Never write SQL or hash passwords yourself.** Use `create_user(name, email, password)` from `database/db.py`. It hashes with `pbkdf2:sha256`, which is the method the login route expects.
- Call `init_db()` first so the tables exist even on a fresh database.
- **Never add the same user twice.** A user counts as a duplicate if the email is already registered, or if a user with the same name (case-insensitive) already exists. Never overwrite or delete existing users.
  - If the name was **picked by you**, choose a different name and try again.
  - If the name was **given by the user** and that person already exists, stop. Show the existing user's id, name and email, and add nothing.
- Run Python with the project's virtualenv: `venv/bin/python`, from the project root.
- Don't change the schema. The `users` table has only `name`, `email` and `password_hash`.

## Choosing the user's details

Arguments: `$ARGUMENTS`

1. **Name**: if a full name was given, use it. Otherwise pick a realistic Indian first and last name, and choose from a different region each time rather than defaulting to North Indian names. Examples:
   - Hindi belt: Aarav Sharma, Priya Verma, Rohit Gupta
   - Gujarati / Marathi: Kavya Patel, Siddharth Deshmukh, Hetal Shah
   - South Indian: Karthik Iyer, Lakshmi Reddy, Arjun Nair, Divya Menon
   - Bengali / East: Ananya Chatterjee, Sourav Das, Riya Mohanty
   - Punjabi: Harpreet Kaur, Gurpreet Singh Sandhu
   - Others: Fatima Shaikh, Rahul D'Souza, Tenzin Bhutia
2. **Email**: lowercase `firstname.lastname` plus a 2-digit number at a common Indian email domain: `gmail.com`, `yahoo.co.in`, `rediffmail.com` or `outlook.in`. For example, `karthik.iyer27@gmail.com`. Remove apostrophes and spaces from the name part.
3. **Password**: use the second argument if one was given, otherwise use `Spendly@123`. It must be at least 8 characters, which is the registration rule in `app.py`.

## Run it

Replace the placeholder values, then run:

```bash
venv/bin/python - <<'PY'
from database.db import init_db, get_db, get_user_by_email, create_user

name = "Karthik Iyer"
email = "karthik.iyer27@gmail.com"
password = "Spendly@123"

init_db()
conn = get_db()
try:
    dup = conn.execute(
        "SELECT id, name, email FROM users WHERE email = ? OR lower(name) = lower(?)",
        (email, name),
    ).fetchone()
finally:
    conn.close()
if dup:
    raise SystemExit(f"EXISTS: id={dup['id']} name={dup['name']} email={dup['email']}")
user_id = create_user(name, email, password)
row = get_user_by_email(email)
print(f"id={user_id} name={row['name']} email={row['email']}")
print("hash prefix:", row["password_hash"].split("$")[0])
PY
```

If it prints `EXISTS`, that user is already in the database. Don't retry with the same name and a new email number. Follow the duplicate rule above: pick a new name if you chose it, or stop and report the existing user if the user gave it.

## Report back

Show the result in a small table: id, name, email, plain-text password, and the hash method (it should be `pbkdf2:sha256`). Remind the user they can log in at `/login` with those details. The plain-text password is shown only so the user can log in; it isn't stored anywhere.

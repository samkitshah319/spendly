"""Insert realistic Indian sample expenses for an existing Spendly user.

Usage (from the project root):
    venv/bin/python .claude/skills/seed-expense/seed_expenses.py EMAIL [COUNT] [DAYS]

EMAIL  email of an existing user ("latest" = most recently created user)
COUNT  number of expenses to add, 1-100 (default 10)
DAYS   spread dates over the last DAYS days, ending today (default 30)
"""
import os
import random
import sys
from datetime import date, timedelta

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, PROJECT_ROOT)

from database.db import CATEGORIES, get_db, init_db  # noqa: E402

# (category, description, min ₹, max ₹)
TEMPLATES = [
    ("Food", "Swiggy order", 180, 650),
    ("Food", "Zomato dinner", 250, 900),
    ("Food", "Chai and samosa", 30, 80),
    ("Food", "Kirana groceries", 400, 2500),
    ("Food", "BigBasket order", 800, 3500),
    ("Food", "Masala dosa at Udupi hotel", 80, 200),
    ("Transport", "Ola ride", 120, 450),
    ("Transport", "Uber Auto", 60, 220),
    ("Transport", "Metro card recharge", 200, 500),
    ("Transport", "Petrol", 500, 2000),
    ("Transport", "IRCTC train ticket", 300, 2200),
    ("Bills", "Electricity bill", 800, 3500),
    ("Bills", "Jio mobile recharge", 239, 799),
    ("Bills", "Airtel broadband", 499, 1199),
    ("Bills", "Piped gas bill", 300, 900),
    ("Bills", "Society maintenance", 1500, 4000),
    ("Health", "Apollo Pharmacy", 150, 1200),
    ("Health", "Doctor consultation", 400, 1000),
    ("Health", "Gym membership", 1000, 2500),
    ("Entertainment", "PVR movie tickets", 300, 900),
    ("Entertainment", "Netflix subscription", 199, 649),
    ("Entertainment", "BookMyShow concert", 800, 3000),
    ("Shopping", "Myntra order", 600, 3500),
    ("Shopping", "Amazon order", 300, 4000),
    ("Shopping", "Flipkart order", 400, 5000),
    ("Shopping", "Kurta from local market", 500, 1800),
    ("Other", "Temple donation", 51, 501),
    ("Other", "Stationery", 50, 300),
    ("Other", "Haircut", 150, 500),
]

assert all(t[0] in CATEGORIES for t in TEMPLATES), "template uses an unknown category"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    email = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    days = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    if not 1 <= count <= 100:
        sys.exit("COUNT must be between 1 and 100")
    if not 1 <= days <= 365:
        sys.exit("DAYS must be between 1 and 365")

    init_db()
    conn = get_db()
    try:
        if email == "latest":
            user = conn.execute("SELECT id, name, email FROM users ORDER BY id DESC LIMIT 1").fetchone()
        else:
            user = conn.execute("SELECT id, name, email FROM users WHERE email = ?", (email,)).fetchone()
        if user is None:
            sys.exit(f"NO_USER: no user found for {email!r}. Run /seed-user first.")

        today = date.today()
        rows = []
        for _ in range(count):
            category, desc, lo, hi = random.choice(TEMPLATES)
            # Whole rupees within the template's realistic range.
            amount = float(random.randint(lo, hi))
            when = today - timedelta(days=random.randint(0, days - 1))
            rows.append((user["id"], amount, category, when.isoformat(), desc))
        rows.sort(key=lambda r: r[3])

        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()
        total_for_user = conn.execute(
            "SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user["id"],)
        ).fetchone()[0]
    finally:
        conn.close()

    print(f"USER id={user['id']} name={user['name']} email={user['email']}")
    for _, amount, category, d, desc in rows:
        print(f"{d} | {category:<13} | ₹{amount:>9,.2f} | {desc}")
    print(f"ADDED {len(rows)} expenses, total ₹{sum(r[1] for r in rows):,.2f}")
    print(f"USER NOW HAS {total_for_user} expenses")


if __name__ == "__main__":
    main()

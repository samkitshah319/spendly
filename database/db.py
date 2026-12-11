import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

# expense_tracker.db lives in the project root (one level above this folder)
# and is already listed in .gitignore.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "expense_tracker.db")

CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]


def get_db():
    """Return a SQLite connection with dict-like rows and foreign keys enforced."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # SQLite disables foreign key checks by default, per connection.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create all tables. Safe to call any number of times."""
    conn = get_db()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                amount      REAL NOT NULL,
                category    TEXT NOT NULL,
                date        TEXT NOT NULL,
                description TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the user row for this email, or None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id):
    """Return the user row for this id, or None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    finally:
        conn.close()


def get_expense_summary(user_id):
    """Return {"total": float, "count": int} over all of this user's expenses."""
    conn = get_db()
    try:
        total, count = conn.execute(
            "SELECT COALESCE(SUM(amount), 0), COUNT(*) "
            "FROM expenses WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return {"total": total, "count": count}
    finally:
        conn.close()


def get_recent_expenses(user_id, limit=10):
    """Return this user's newest expenses, latest date first."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, date, description, category, amount "
            "FROM expenses WHERE user_id = ? "
            "ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    finally:
        conn.close()


def get_category_totals(user_id):
    """Return (category, total) rows for this user, biggest total first."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT category, SUM(amount) AS total "
            "FROM expenses WHERE user_id = ? "
            "GROUP BY category ORDER BY total DESC, category ASC",
            (user_id,),
        ).fetchall()
    finally:
        conn.close()


def create_user(name, email, password):
    """Hash the password, insert the user and return the new id.

    Raises sqlite3.IntegrityError if the email is already registered.
    """
    # pbkdf2 to match seed_db(): this Python build's hashlib lacks scrypt.
    password_hash = generate_password_hash(password, method="pbkdf2:sha256")
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, password_hash),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def seed_db():
    """Insert a demo user and 8 sample expenses, only if no users exist yet."""
    conn = get_db()
    try:
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count > 0:
            return

        # pbkdf2 instead of werkzeug's default scrypt: this Python build's
        # hashlib lacks scrypt.
        password_hash = generate_password_hash("demo123", method="pbkdf2:sha256")
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", password_hash),
        )
        user_id = cursor.lastrowid

        # Dates spread across the current month, in YYYY-MM-DD format.
        today = date.today()

        def day(d):
            return today.replace(day=d).isoformat()

        expenses = [
            (user_id, 12.50, "Food", day(1), "Lunch at cafe"),
            (user_id, 3.75, "Transport", day(2), "Bus ticket"),
            (user_id, 85.00, "Bills", day(3), "Electricity bill"),
            (user_id, 24.99, "Health", day(4), "Pharmacy"),
            (user_id, 15.00, "Entertainment", day(5), "Movie night"),
            (user_id, 49.90, "Shopping", day(6), "New shoes"),
            (user_id, 7.20, "Other", day(7), "Stationery"),
            (user_id, 58.30, "Food", day(8), "Weekly groceries"),
        ]
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            expenses,
        )
        conn.commit()
    finally:
        conn.close()

# Spec Document — Connect the Profile Page to the Database

## 1. Overview

Replace the hardcoded spending data on `/profile` with real figures for the signed-in user, read from the `expenses` table.

Today the account card already comes from `g.user` (`profile_user()`), but the summary stats, transaction table and category breakdown come from three constants in `app.py`: `PROFILE_STATS`, `PROFILE_TRANSACTIONS` and `PROFILE_CATEGORIES`. Every user sees the demo user's numbers.

**In scope**

- Query functions in `database/db.py` for the summary, recent expenses and per-category totals of one user
- Turning those rows into the exact shapes `profile.html` already expects
- An empty state for users with no expenses
- Deleting the three hardcoded constants

**Out of scope** (later steps)

- Adding, editing or deleting expenses (Steps 7–9)
- Filtering by date range, pagination, search
- Charts beyond the existing progress bars
- Editing the user's name or email

---

## 2. Depends on

- Step 1 — database setup (`get_db()`, `expenses` table, `CATEGORIES`, seeded demo data)
- Step 3 — login (`g.user`, `login_required`)
- Step 4 — profile page UI (`profile.html`, the `inr` filter, `profile_user()`, the `cat-*` CSS classes)

---

## 3. User Flow

1. Signed-in user opens `GET /profile`.
2. Server reads `g.user["id"]` and runs the queries in section 5, **scoped to that id only**.
3. Page renders with:
    - **Summary stats** — all-time total, all-time count, top category and its total
    - **Transaction history** — the 10 most recent expenses
    - **By category** — every category the user has spent in, biggest first, with its share of the total
4. A user with no expenses sees the page with zeros and empty-state messages (section 7), never an error.

Signed-out behaviour is unchanged: flash + redirect to `/login`.

---

## 4. Routes

| Method | Path | Input | Result | Status |
| --- | --- | --- | --- | --- |
| GET | `/profile` | Signed out | Flash, redirect to `/login` | 302 |
| GET | `/profile` | Signed in, has expenses | Page with the user's real data | 200 |
| GET | `/profile` | Signed in, no expenses | Page with zeros and empty states | 200 |

No new routes.

---

## 5. Database

No schema change.

### New functions in `database/db.py`

All take `user_id`, use parameterised queries, open and close their own connection like the existing functions, and filter with `WHERE user_id = ?`.

| Function | Returns | SQL idea |
| --- | --- | --- |
| `get_expense_summary(user_id)` | `{"total": float, "count": int}` | `SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM expenses WHERE user_id = ?` |
| `get_recent_expenses(user_id, limit=10)` | list of rows (`date`, `description`, `category`, `amount`) | `... ORDER BY date DESC, id DESC LIMIT ?` |
| `get_category_totals(user_id)` | list of rows (`category`, `total`) | `... GROUP BY category ORDER BY total DESC, category ASC` |

- `COALESCE` makes the total `0` (not `None`) for a user with no expenses.
- `id DESC` as the second sort key keeps expenses on the same date in a stable order (newest entered first).
- `category ASC` as the second sort key makes ties deterministic; the first row is the top category.

---

## 6. Changes to `app.py`

- Delete `PROFILE_STATS`, `PROFILE_TRANSACTIONS`, `PROFILE_CATEGORIES` and the comment above them.
- Import the three new functions from `database.db`.
- Add small helpers next to `profile_user()` that turn rows into the template shapes:

**`category_slug(name)`** — `name.lower()` if `name` is in `CATEGORIES`, otherwise `"other"`. Keeps CSS class names to a known set, even if a bad category ever reaches the table.

**`format_expense_date(value)`** — `"2026-12-08"` → `"8 Dec 2026"` (no leading zero on the day). If the value can't be parsed, return it unchanged.

**`profile_stats(summary, categories)`** →

| Key | Has expenses | No expenses |
| --- | --- | --- |
| `total` | `round(summary["total"], 2)` | `0` |
| `count` | `summary["count"]` | `0` |
| `top_category` | first category's name | `"—"` |
| `top_category_slug` | first category's slug | `"other"` |
| `top_category_total` | first category's total | `0` |

**`profile_transactions(rows)`** → list of `{"date", "description", "category", "slug", "amount"}`; `description` is `"—"` when empty or `NULL`.

**`profile_categories(rows, total)`** → list of `{"name", "slug", "total", "percent"}`; `percent = round(total_for_category / total * 100)`, and `0` when `total` is `0`.

- `profile()` calls the three query functions with `g.user["id"]`, builds the context with these helpers and passes the same four variables as today: `user`, `stats`, `transactions`, `categories`.

SQL stays in `database/db.py`; `app.py` only formats.

---

## 7. Template Changes — `profile.html`

The variable names and shapes don't change, so most of the template stays as is. Only the empty states are new:

- **Transaction history** — when `transactions` is empty, replace the table with a short message: "No expenses yet." plus the existing "Add expense" button. The subtitle reads "No expenses logged yet" instead of "Your 0 most recent expenses".
- **By category** — when `categories` is empty, show "Nothing to break down yet." instead of the list.
- **Top category stat** — shows "—" and hides the coloured dot and "₹0.00 spent" note when the user has no expenses.
- Subtitle on the history card: "Your N most recent expenses" stays correct because `N` is the length of the (at most 10) list.

Any new classes follow the `frontend-design` skill (CSS variables, no inline styles).

---

## 8. Files to Change

- `database/db.py` — three query functions
- `app.py` — remove constants, add helpers, rewrite `profile()`
- `templates/profile.html` — empty states
- `static/css/style.css` — empty-state styles, if needed
- `tests/test_profile.py` — new tests (section 11); existing tests should still pass because the seeded data gives the same figures (₹256.64, 8 expenses, Bills on top)

## 9. Files to Create

None.

## 10. Dependencies

No new packages.

---

## 11. Rules for Implementation

- Parameterised SQL only; no SQL in `app.py`
- Every expense query filters by `user_id` — one user must never see another user's expenses
- Use `g.user["id"]`, never a user id from the query string or form
- Keep Jinja auto-escaping on (descriptions are user text)
- CSS variables only, no hex values, no inline styles
- Don't change `profile_user()` or the `inr` filter

---

## 12. Definition of Done

- [ ] `PROFILE_STATS`, `PROFILE_TRANSACTIONS`, `PROFILE_CATEGORIES` no longer exist in `app.py`
- [ ] Demo user: total ₹256.64, 8 transactions, top category Bills (₹85.00)
- [ ] Demo user: table shows all 8 seeded expenses, newest date first, dates like `8 Dec 2026`
- [ ] Demo user: "By category" lists 7 categories, Bills first, Food at ₹70.80 (two expenses summed)
- [ ] A user with more than 10 expenses sees exactly 10 rows, but the count and total cover all of them
- [ ] A newly registered user with no expenses gets 200, ₹0.00, 0 transactions, "—" as top category, and both empty-state messages
- [ ] A second user's expenses never appear on the demo user's page, and vice versa
- [ ] An expense with no description shows "—"
- [ ] A description containing `<script>` shows escaped
- [ ] Signed out: `/profile` still redirects to `/login`
- [ ] All existing tests pass

---

## 13. Decisions

| Question | Decision |
| --- | --- |
| How many rows in the history table? | 10 most recent; count and total stay all-time |
| Sort order for the table | `date DESC, id DESC` |
| Tie for top category | Alphabetical by name (from the SQL sort) |
| Percentages that don't sum to 100 after rounding | Accept it; they're labels, not accounting |
| Category not in `CATEGORIES` | Show its name, use the `other` slug for colour |
| Where does formatting happen? | Python helpers in `app.py`, not in SQL or Jinja |
| Date range for stats | All time (matches the "All time" note in the template) |
| Test data for the "more than 10" and "two users" cases | Insert rows directly with `get_db()` inside the test |

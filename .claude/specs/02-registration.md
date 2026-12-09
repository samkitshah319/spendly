# Spec Document — Registration

## 1. Overview

Make `POST /register` create a real account in the `users` table so visitors can sign up for Spendly.

Today `/register` only renders `templates/register.html`. Submitting the form returns 405 because the route accepts GET only.

**In scope**

- Accept and validate the registration form (name, email, password)
- Hash the password and insert the user
- Show errors on the same page, keeping the user's input
- Redirect to `/login` with a success message

**Out of scope** (later steps)

- Logging in, sessions and logout (Step 3)
- Profile editing (Step 4)
- Email verification, password reset, social sign-in

---

## 2. Depends on

Step 1 — database setup (`database/db.py` with `get_db()`, `init_db()`, `seed_db()` and the `users` table).

---

## 3. User Flow

1. Visitor opens `GET /register` and sees the empty form.
2. Visitor submits the form (`POST /register`).
3. Server normalises and validates the input (section 5).
    - **Invalid** → re-render the form with one error message, name and email kept, password cleared (400).
    - **Email already registered** → same, with the duplicate-email message (409).
    - The visitor fixes the input and goes back to step 2.
4. **Valid** → hash the password, insert the user.
5. Flash "Account created — please sign in." and redirect (302) to `/login?email=<email>`.
6. `/login` shows the success message with the email prefilled.

---

## 4. Routes

| Method | Path | Input | Result | Status |
| --- | --- | --- | --- | --- |
| GET | `/register` | — | Empty form | 200 |
| POST | `/register` | Form: `name`, `email`, `password` | Redirect to `/login?email=<email>` + flash | 302 |
| POST | `/register` | Invalid field | Form again with error, input kept | 400 |
| POST | `/register` | Email already registered | Form again with error, input kept | 409 |
| GET | `/login` | Optional `email` query value | Form with flash message, email filled in | 200 |

---

## 5. Form Fields and Validation

The server validates every field; the browser's `required` / `type="email"` checks are a convenience only. Validation stops at the first failing rule and shows one message.

| Field | Normalisation | Rule | Error message |
| --- | --- | --- | --- |
| name | Trim spaces | 1–100 characters | Please enter your name. |
| email | Trim, lowercase | One `@` with text either side, a `.` in the domain, ≤ 254 characters | Please enter a valid email address. |
| email | — | Not already in `users` | An account with this email already exists. |
| password | None (never trimmed) | 8–128 characters | Password must be at least 8 characters. |

---

## 6. Database

No schema change — the `users` table from Step 1 already has every column needed, and its `UNIQUE` constraint on `email` is the final guard against duplicates.

| Column | Written by registration |
| --- | --- |
| id | Auto-assigned |
| name | Trimmed name |
| email | Trimmed, lowercased email |
| password_hash | `generate_password_hash(password, method="pbkdf2:sha256")` |
| created_at | Database default `datetime('now')` |

### New functions in `database/db.py`

- `get_user_by_email(email)` → the user row or `None`
- `create_user(name, email, password)` → hashes the password, inserts with a parameterised query, returns the new `id`; lets `sqlite3.IntegrityError` propagate on a duplicate email

---

## 7. Changes to `app.py`

- Import `request`, `redirect`, `url_for`, `flash` from Flask
- Import `get_user_by_email`, `create_user` from `database.db`
- Set `app.secret_key` from the `SECRET_KEY` environment variable, with a development fallback (`flash` needs it)
- `@app.route("/register", methods=["GET", "POST"])` — implement the flow in section 3
- `/login` passes `request.args.get("email")` to the template

---

## 8. Template Changes

- `register.html`
    - Add `value="{{ name or '' }}"` and `value="{{ email or '' }}"` to the inputs
    - Add `minlength="8"` to the password input
    - Add a line under the button: "By creating an account you agree to the Terms & Conditions and Privacy Policy", linking to the existing pages
- `login.html`
    - Render flashed messages above the form in a new `.auth-success` box
    - Fill the email input from the `email` value
- Error and success boxes use `role="alert"` so screen readers announce them

---

## 9. Files to Change

- `app.py`
- `database/db.py`
- `templates/register.html`
- `templates/login.html`
- `static/css/style.css` — add `.auth-success` (green, styled like `.auth-error`)

## 10. Files to Create

- `tests/test_register.py`

## 11. Dependencies

- No new pip packages
- Use `werkzeug.security` (already installed) and Flask's `flash`

---

## 12. Rules for Implementation

- Parameterised SQL only; never string formatting in queries
- Hash with `method="pbkdf2:sha256"`, matching `seed_db()` (this Python build lacks scrypt)
- No SQL in `app.py` — routes call the `database/db.py` helpers
- Check for an existing email first (friendly message), and still catch `sqlite3.IntegrityError` for two sign-ups racing
- Never echo the password back into the form or log it
- Keep Jinja auto-escaping on
- `SECRET_KEY` comes from the environment in production; the fallback is for local development only

---

## 13. Definition of Done

- [ ] `GET /register` returns 200 and shows the form
- [ ] Valid sign-up creates one `users` row and redirects (302) to `/login` with the success message
- [ ] Stored `password_hash` is not the plain password and passes `check_password_hash`
- [ ] Email is stored trimmed and lowercased; `Demo@Spendly.com ` counts as a duplicate of the demo user
- [ ] Duplicate email returns 409 with the duplicate message and no new row
- [ ] Empty name, malformed email and a 7-character password each return 400 with their message
- [ ] After an error, name and email are refilled and the password field is empty
- [ ] A name containing `<script>` is stored as typed and shown escaped
- [ ] App still starts and seeds the demo user without errors
- [ ] All new SQL is parameterised

---

## 14. Open Questions

- [ ] Sign the user in right after registering instead of redirecting to `/login`? (Spec says no — sessions arrive in Step 3.)
- [ ] Add a "Confirm password" field?
- [ ] Require a T&C checkbox, or is the "By creating an account you agree…" line enough?
- [ ] Stronger password rules (a number or symbol) beyond 8 characters?
- [ ] Add CSRF protection now (Flask-WTF, a new package) or in a later hardening step?
- [ ] Rate-limit sign-ups per IP now, or after deployment?
- [ ] Tests need their own database: make `DB_PATH` overridable via app config or an environment variable?

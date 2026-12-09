# Spec Document — Login and Logout

## 1. Overview

Let registered users sign in with their email and password, stay signed in across pages with a Flask session, and sign out.

Today `/login` only renders `templates/login.html`. Submitting the form returns 405 because the route accepts GET only. `/logout` returns placeholder text.

**In scope**

- Accept and check the login form (email, password)
- Store the signed-in user's id in the session
- Load the signed-in user on every request and show it in the navbar
- A `login_required` decorator that protects pages for signed-in users only
- Sign out by clearing the session

**Out of scope** (later steps)

- The profile page itself (Step 4); `/profile` stays a placeholder but becomes protected
- "Remember me", password reset, account lockout
- Redirecting back to the page the user first asked for (`?next=`)

---

## 2. Depends on

- Step 1 — database setup (`get_db()`, the `users` table, the demo user `demo@spendly.com` / `demo123`)
- Step 2 — registration (`get_user_by_email()`, `app.secret_key`, the flash box on `login.html`)

---

## 3. User Flow

### Login

1. Visitor opens `GET /login` and sees the form (email prefilled if it came from registration).
2. Visitor submits the form (`POST /login`).
3. Server normalises the email (trim, lowercase) and checks the input (section 5).
    - **Email or password empty** → re-render the form with the missing-fields error, email kept, password cleared (400).
    - **No user with that email, or wrong password** → re-render with the same generic error for both cases, email kept, password cleared (401).
4. **Valid** → clear the old session, store `user_id`, redirect (302) to the landing page (`/`).

### Already signed in

- `GET /login` or `GET /register` while signed in → redirect (302) to the landing page (`/`).

### Protected pages

- Opening a `login_required` page while signed out → flash "Please sign in to continue." and redirect (302) to `/login`.

### Logout

1. Signed-in user clicks "Sign out" in the navbar (`GET /logout`).
2. Server clears the session.
3. Flash "You've been signed out." and redirect (302) to `/login`.
4. Visiting `/logout` while already signed out does the same; it never errors.

---

## 4. Routes

| Method | Path | Input | Result | Status |
| --- | --- | --- | --- | --- |
| GET | `/login` | Optional `email` query value | Form, email filled in | 200 |
| GET | `/login` | Already signed in | Redirect to `/` | 302 |
| POST | `/login` | Form: `email`, `password`, correct | Session set, redirect to `/` | 302 |
| POST | `/login` | Empty email or password | Form again with error, email kept | 400 |
| POST | `/login` | Unknown email or wrong password | Form again with generic error, email kept | 401 |
| GET | `/register` | Already signed in | Redirect to `/` | 302 |
| GET | `/logout` | — | Session cleared, flash, redirect to `/login` | 302 |
| GET | `/profile` | Signed out | Flash, redirect to `/login` | 302 |
| GET | `/profile` | Signed in | Placeholder text (until Step 4) | 200 |

---

## 5. Form Fields and Validation

Login does not re-apply the registration rules (length, format). It only checks that both fields are present and that they match a stored account.

| Field | Normalisation | Rule | Error message |
| --- | --- | --- | --- |
| email | Trim, lowercase | Not empty | Please enter your email and password. |
| password | None (never trimmed) | Not empty | Please enter your email and password. |
| both | — | User exists and `check_password_hash` passes | Invalid email or password. |

The same "Invalid email or password." message is used whether the email is unknown or the password is wrong, so the form does not reveal which emails have accounts.

---

## 6. Sessions

- `session["user_id"]` holds the signed-in user's id. Nothing else about the user goes in the cookie.
- On successful login, call `session.clear()` before setting `user_id`, so nothing from an earlier session carries over.
- A `@app.before_request` function loads the user into `g.user`:
    - No `user_id` in the session → `g.user = None`
    - `user_id` present but the row no longer exists → clear the session, `g.user = None`
- Templates read `g.user` (Flask makes `g` available in Jinja).
- Cookie settings in `app.config`:
    - `SESSION_COOKIE_HTTPONLY = True` (Flask default, set explicitly for clarity)
    - `SESSION_COOKIE_SAMESITE = "Lax"`
- The session lasts until the browser closes (not permanent).

---

## 7. Database

No schema change.

### New function in `database/db.py`

- `get_user_by_id(user_id)` → the user row or `None`, with a parameterised query

The password check uses `check_password_hash` from `werkzeug.security` on the row returned by `get_user_by_email()`.

---

## 8. Changes to `app.py`

- Import `session`, `g` from Flask, `wraps` from `functools`, `check_password_hash` from `werkzeug.security`
- Import `get_user_by_id` from `database.db`
- Set the session cookie options from section 6
- Add `load_logged_in_user()` with `@app.before_request`
- Add the `login_required` decorator: if `g.user` is `None`, flash and redirect to `/login`
- `@app.route("/login", methods=["GET", "POST"])` — implement the login flow in section 3
- `/register` — redirect to the landing page (`/`) when already signed in
- `/logout` — replace the placeholder with the logout flow
- Apply `@login_required` to `/profile`, `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete`

---

## 9. Template Changes

- `base.html` — navbar
    - Signed out: "Sign in" and "Get started" (as today)
    - Signed in: the user's name (linking to `/profile`) and a "Sign out" link to `/logout`
- `login.html`
    - Keep the flash box and error box from Step 2
    - On error, refill the email; never refill the password

---

## 10. Files to Change

- `app.py`
- `database/db.py`
- `templates/base.html`
- `templates/login.html` (only if the error/refill needs a tweak)
- `static/css/style.css` — style for the navbar user name, if needed

## 11. Files to Create

- `tests/test_auth.py`

## 12. Dependencies

- No new pip packages
- Flask's `session` and `g`, `werkzeug.security.check_password_hash` (already installed)

---

## 13. Rules for Implementation

- Parameterised SQL only; no SQL in `app.py`
- Never put the password or password hash in the session, the template, or logs
- One generic message for unknown email and wrong password
- `session.clear()` on login and on logout
- Keep Jinja auto-escaping on (the user's name appears in the navbar)
- No `?next=` redirect in this step (it needs open-redirect checks)

---

## 14. Definition of Done

- [ ] `GET /login` returns 200 and shows the form
- [ ] Demo user (`demo@spendly.com` / `demo123`) can sign in: 302 to the landing page (`/`), `user_id` in the session
- [ ] ` Demo@Spendly.com ` (spaces, capitals) signs in as the demo user
- [ ] A user registered in the same test can sign in right after
- [ ] Wrong password and unknown email both return 401 with "Invalid email or password."
- [ ] Empty email or empty password returns 400 with the missing-fields message
- [ ] After an error, the email is refilled and the password field is empty
- [ ] Signed in: navbar shows the user's name and "Sign out"; signed out: "Sign in" and "Get started"
- [ ] Signed in: `GET /login` and `GET /register` redirect to the landing page (`/`)
- [ ] `/logout` clears the session, flashes the message and redirects to `/login`; works when already signed out
- [ ] Signed out: `/profile` and the expense routes redirect to `/login` with the flash message
- [ ] A session pointing at a deleted user is treated as signed out
- [ ] A name containing `<script>` shows escaped in the navbar
- [ ] All registration tests still pass

---

## 15. Decisions

| Question | Decision |
| --- | --- |
| Where to go after login? | Landing page (`/`) — `/profile` is still a placeholder |
| Logout by GET link or POST form? | GET link — simple navbar link; revisit with CSRF hardening |
| Where to go after logout? | `/login` with a flash message |
| "Remember me" checkbox | No — session ends when the browser closes |
| Lock out after failed attempts / rate-limit | Later, after deployment |
| Protect the expense placeholder routes now? | Yes — apply `login_required` to them |
| Test database | Same `client` fixture from `tests/conftest.py`

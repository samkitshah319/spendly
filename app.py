import math
import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database.db import (
    create_user,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
)

app = Flask(__name__)
# flash() needs a secret key. Set SECRET_KEY in production; the fallback is
# for local development only.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
# Keep the session cookie away from JavaScript and most cross-site requests.
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Make sure the database and demo data exist before any route is used.
with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Sessions                                                            #
# ------------------------------------------------------------------ #

@app.before_request
def load_logged_in_user():
    """Put the signed-in user (or None) on g.user for this request."""
    user_id = session.get("user_id")
    g.user = get_user_by_id(user_id) if user_id is not None else None
    if user_id is not None and g.user is None:
        # The account behind this session no longer exists.
        session.clear()


def login_required(view):
    """Send signed-out visitors to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please sign in to continue.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


DUPLICATE_EMAIL_ERROR = "An account with this email already exists."


def validate_registration(name, email, password):
    """Return the first error message for the form, or None if it is valid."""
    if not 1 <= len(name) <= 100:
        return "Please enter your name."

    local, at, domain = email.partition("@")
    if (
        not at
        or "@" in domain
        or not local
        or "." not in domain
        or domain.startswith(".")
        or domain.endswith(".")
        or len(email) > 254
    ):
        return "Please enter a valid email address."

    if not 8 <= len(password) <= 128:
        return "Password must be at least 8 characters."

    return None


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("landing"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def form_error(message, status):
        # Keep name and email; never send the password back.
        return render_template(
            "register.html", error=message, name=name, email=email
        ), status

    error = validate_registration(name, email, password)
    if error:
        return form_error(error, 400)

    if get_user_by_email(email):
        return form_error(DUPLICATE_EMAIL_ERROR, 409)

    try:
        create_user(name, email, password)
    except sqlite3.IntegrityError:
        # Another sign-up with this email landed between the check and insert.
        return form_error(DUPLICATE_EMAIL_ERROR, 409)

    flash("Account created — please sign in.")
    return redirect(url_for("login", email=email))


MISSING_LOGIN_FIELDS_ERROR = "Please enter your email and password."
INVALID_LOGIN_ERROR = "Invalid email or password."


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("landing"))

    if request.method == "GET":
        return render_template(
            "login.html", email=request.args.get("email", "")
        )

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def form_error(message, status):
        # Keep the email; never send the password back.
        return render_template(
            "login.html", error=message, email=email
        ), status

    if not email or not password:
        return form_error(MISSING_LOGIN_FIELDS_ERROR, 400)

    user = get_user_by_email(email)
    # Same message for an unknown email and a wrong password, so the form
    # does not reveal which emails have accounts.
    if user is None or not check_password_hash(user["password_hash"], password):
        return form_error(INVALID_LOGIN_ERROR, 401)

    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("landing"))


@app.route("/logout")
def logout():
    session.clear()
    flash("You've been signed out.")
    return redirect(url_for("login"))


@app.route("/terms-and-conditions")
def terms():
    return render_template("terms.html")


@app.route("/privacy-policy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Template filters                                                    #
# ------------------------------------------------------------------ #

@app.template_filter("inr")
def inr(value):
    """Format a number as rupees with Indian digit grouping: ₹12,34,567.50."""
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(amount):
        return ""

    sign = "-" if amount < 0 else ""
    whole, fraction = f"{abs(amount):.2f}".split(".")
    if len(whole) > 3:
        # Last three digits stay together; the rest are grouped in pairs.
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"{sign}₹{whole}.{fraction}"


# ------------------------------------------------------------------ #
# Profile                                                             #
# ------------------------------------------------------------------ #

def profile_user(user):
    """What the account card and greeting need, from a users row."""
    name = user["name"]
    words = name.split()
    try:
        joined = datetime.strptime(user["created_at"][:10], "%Y-%m-%d")
        member_since = joined.strftime("%b %Y")
    except (TypeError, ValueError):
        member_since = ""
    return {
        "name": name,
        "first_name": words[0] if words else name,
        "initials": "".join(word[0] for word in words[:2]).upper(),
        "email": user["email"],
        "member_since": member_since,
    }


# Spending data is hardcoded in Step 4 (it mirrors the seeded demo user).
# Step 5 replaces it with database queries for g.user; the template
# already expects these exact shapes.
PROFILE_STATS = {
    "total": 256.64,
    "count": 8,
    "top_category": "Bills",
    "top_category_slug": "bills",
    "top_category_total": 85.00,
}

PROFILE_TRANSACTIONS = [
    {"date": "8 Dec 2026", "description": "Weekly groceries — vegetables, milk and staples from the local market", "category": "Food", "slug": "food", "amount": 58.30},
    {"date": "7 Dec 2026", "description": "Stationery", "category": "Other", "slug": "other", "amount": 7.20},
    {"date": "6 Dec 2026", "description": "New shoes", "category": "Shopping", "slug": "shopping", "amount": 49.90},
    {"date": "5 Dec 2026", "description": "Movie night", "category": "Entertainment", "slug": "entertainment", "amount": 15.00},
    {"date": "4 Dec 2026", "description": "Pharmacy", "category": "Health", "slug": "health", "amount": 24.99},
    {"date": "3 Dec 2026", "description": "Electricity bill", "category": "Bills", "slug": "bills", "amount": 85.00},
]

# Biggest first; percentages are rounded shares of PROFILE_STATS["total"].
PROFILE_CATEGORIES = [
    {"name": "Bills", "slug": "bills", "total": 85.00, "percent": 33},
    {"name": "Food", "slug": "food", "total": 70.80, "percent": 28},
    {"name": "Shopping", "slug": "shopping", "total": 49.90, "percent": 19},
    {"name": "Health", "slug": "health", "total": 24.99, "percent": 10},
    {"name": "Entertainment", "slug": "entertainment", "total": 15.00, "percent": 6},
    {"name": "Other", "slug": "other", "total": 7.20, "percent": 3},
    {"name": "Transport", "slug": "transport", "total": 3.75, "percent": 1},
]


@app.route("/profile")
@login_required
def profile():
    return render_template(
        "profile.html",
        user=profile_user(g.user),
        stats=PROFILE_STATS,
        transactions=PROFILE_TRANSACTIONS,
        categories=PROFILE_CATEGORIES,
    )


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/expenses/add")
@login_required
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
@login_required
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
@login_required
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)

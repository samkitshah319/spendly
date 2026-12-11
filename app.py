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
    CATEGORIES,
    create_user,
    get_category_totals,
    get_expense_summary,
    get_recent_expenses,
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


def category_slug(name):
    """CSS class suffix for a category; anything unknown is styled as Other."""
    return name.lower() if name in CATEGORIES else "other"


def format_expense_date(value):
    """'2026-12-08' -> '8 Dec 2026'. Unparseable values are returned as is."""
    try:
        d = datetime.strptime(value, "%Y-%m-%d")
    except (TypeError, ValueError):
        return value
    return f"{d.day} {d:%b %Y}"


def profile_categories(rows, total):
    """Category breakdown rows, biggest first, with rounded share of total."""
    return [
        {
            "name": row["category"],
            "slug": category_slug(row["category"]),
            "total": round(row["total"], 2),
            "percent": round(row["total"] / total * 100) if total else 0,
        }
        for row in rows
    ]


def profile_stats(summary, categories):
    """The three summary stat cards."""
    top = categories[0] if categories else None
    return {
        "total": round(summary["total"], 2),
        "count": summary["count"],
        "top_category": top["name"] if top else "—",
        "top_category_slug": top["slug"] if top else "other",
        "top_category_total": top["total"] if top else 0,
    }


def profile_transactions(rows):
    """Rows for the transaction history table."""
    return [
        {
            "date": format_expense_date(row["date"]),
            "description": row["description"] or "—",
            "category": row["category"],
            "slug": category_slug(row["category"]),
            "amount": row["amount"],
        }
        for row in rows
    ]


@app.route("/profile")
@login_required
def profile():
    user_id = g.user["id"]
    summary = get_expense_summary(user_id)
    categories = profile_categories(get_category_totals(user_id), summary["total"])
    return render_template(
        "profile.html",
        user=profile_user(g.user),
        stats=profile_stats(summary, categories),
        transactions=profile_transactions(get_recent_expenses(user_id)),
        categories=categories,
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

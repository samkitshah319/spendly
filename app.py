import os
import sqlite3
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
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/profile")
@login_required
def profile():
    return "Profile page — coming in Step 4"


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

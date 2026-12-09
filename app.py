import os
import sqlite3

from flask import Flask, flash, redirect, render_template, request, url_for

from database.db import create_user, get_user_by_email, init_db, seed_db

app = Flask(__name__)
# flash() needs a secret key. Set SECRET_KEY in production; the fallback is
# for local development only.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")

# Make sure the database and demo data exist before any route is used.
with app.app_context():
    init_db()
    seed_db()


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


@app.route("/login")
def login():
    return render_template("login.html", email=request.args.get("email", ""))


@app.route("/terms-and-conditions")
def terms():
    return render_template("terms.html")


@app.route("/privacy-policy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    return "Logout — coming in Step 3"


@app.route("/profile")
def profile():
    return "Profile page — coming in Step 4"


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)

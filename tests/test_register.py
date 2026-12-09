from urllib.parse import parse_qs, urlparse

from werkzeug.security import check_password_hash

import database.db as db

VALID = {"name": "Asha Rao", "email": "asha@example.com", "password": "secret123"}


def register(client, **overrides):
    return client.post("/register", data={**VALID, **overrides})


def test_get_register_shows_form(client):
    response = client.get("/register")
    assert response.status_code == 200
    assert b"Create your account" in response.data
    assert b"Terms &amp; Conditions" in response.data


def test_valid_signup_creates_user_and_redirects(client, user_count):
    before = user_count()
    response = register(client)

    assert response.status_code == 302
    location = urlparse(response.headers["Location"])
    assert location.path == "/login"
    assert parse_qs(location.query) == {"email": ["asha@example.com"]}
    assert user_count() == before + 1

    login_page = client.get(response.headers["Location"])
    assert "Account created — please sign in.".encode() in login_page.data
    assert b'value="asha@example.com"' in login_page.data


def test_password_is_hashed(client):
    register(client)
    user = db.get_user_by_email("asha@example.com")

    assert user["password_hash"] != VALID["password"]
    assert check_password_hash(user["password_hash"], VALID["password"])


def test_email_is_trimmed_and_lowercased(client):
    register(client, email="  Asha@Example.COM  ")
    assert db.get_user_by_email("asha@example.com") is not None


def test_demo_email_in_other_case_is_duplicate(client, user_count):
    before = user_count()
    response = register(client, email=" Demo@Spendly.com ")

    assert response.status_code == 409
    assert b"An account with this email already exists." in response.data
    assert user_count() == before


def test_duplicate_email_rejected(client, user_count):
    register(client)
    before = user_count()
    response = register(client, name="Someone Else")

    assert response.status_code == 409
    assert b"An account with this email already exists." in response.data
    assert user_count() == before


def test_empty_name_rejected(client, user_count):
    before = user_count()
    response = register(client, name="   ")

    assert response.status_code == 400
    assert b"Please enter your name." in response.data
    assert user_count() == before


def test_malformed_emails_rejected(client, user_count):
    before = user_count()
    for bad in ["no-at-sign", "@example.com", "asha@", "asha@example", "a@b@c.com", "asha@.com"]:
        response = register(client, email=bad)
        assert response.status_code == 400, bad
        assert b"Please enter a valid email address." in response.data
    assert user_count() == before


def test_short_password_rejected(client, user_count):
    before = user_count()
    response = register(client, password="1234567")

    assert response.status_code == 400
    assert b"Password must be at least 8 characters." in response.data
    assert user_count() == before


def test_error_keeps_name_and_email_but_not_password(client):
    response = register(client, password="short")
    html = response.data.decode()

    assert 'value="Asha Rao"' in html
    assert 'value="asha@example.com"' in html
    assert "short" not in html


def test_script_name_stored_raw_and_rendered_escaped(client):
    name = "<script>alert(1)</script>"

    # Error page echoes the name back: it must be escaped.
    response = register(client, name=name, password="short")
    assert b"<script>alert(1)</script>" not in response.data
    assert b"&lt;script&gt;" in response.data

    # A valid sign-up stores it exactly as typed.
    register(client, name=name)
    assert db.get_user_by_email("asha@example.com")["name"] == name

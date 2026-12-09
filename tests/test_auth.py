from urllib.parse import urlparse

import database.db as db

DEMO = {"email": "demo@spendly.com", "password": "demo123"}

PROTECTED = ["/profile", "/expenses/add", "/expenses/1/edit", "/expenses/1/delete"]


def login(client, **overrides):
    return client.post("/login", data={**DEMO, **overrides})


def path_of(response):
    return urlparse(response.headers["Location"]).path


def session_user_id(client):
    with client.session_transaction() as sess:
        return sess.get("user_id")


def demo_id():
    return db.get_user_by_email(DEMO["email"])["id"]


# ---------------------------------------------------------------- login


def test_get_login_shows_form(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Welcome back" in response.data


def test_demo_user_can_sign_in(client):
    response = login(client)

    assert response.status_code == 302
    assert path_of(response) == "/"
    assert session_user_id(client) == demo_id()


def test_email_is_trimmed_and_lowercased(client):
    response = login(client, email=" Demo@Spendly.com ")

    assert response.status_code == 302
    assert session_user_id(client) == demo_id()


def test_newly_registered_user_can_sign_in(client):
    client.post(
        "/register",
        data={"name": "Asha Rao", "email": "asha@example.com", "password": "secret123"},
    )
    response = login(client, email="asha@example.com", password="secret123")

    assert response.status_code == 302
    assert session_user_id(client) == db.get_user_by_email("asha@example.com")["id"]


def test_wrong_password_rejected(client):
    response = login(client, password="wrong-password")

    assert response.status_code == 401
    assert b"Invalid email or password." in response.data
    assert session_user_id(client) is None


def test_unknown_email_gets_same_message(client):
    response = login(client, email="nobody@example.com")

    assert response.status_code == 401
    assert b"Invalid email or password." in response.data
    assert session_user_id(client) is None


def test_empty_email_rejected(client):
    response = login(client, email="   ")
    assert response.status_code == 400
    assert b"Please enter your email and password." in response.data


def test_empty_password_rejected(client):
    response = login(client, password="")
    assert response.status_code == 400
    assert b"Please enter your email and password." in response.data


def test_password_is_not_trimmed(client):
    response = login(client, password=" demo123 ")
    assert response.status_code == 401


def test_error_keeps_email_and_clears_password(client):
    response = login(client, password="wrong-password")

    assert b'value="demo@spendly.com"' in response.data
    assert b"wrong-password" not in response.data


def test_login_clears_old_session_data(client):
    with client.session_transaction() as sess:
        sess["leftover"] = "x"
    login(client)

    with client.session_transaction() as sess:
        assert "leftover" not in sess


# ---------------------------------------------------------------- navbar


def test_navbar_signed_out(client):
    page = client.get("/").data
    assert b"Sign in" in page
    assert b"Get started" in page
    assert b"Sign out" not in page


def test_navbar_signed_in(client):
    login(client)
    page = client.get("/").data

    assert b"Demo User" in page
    assert b"Sign out" in page
    assert b"Get started" not in page


def test_name_is_escaped_in_navbar(client):
    db.create_user("<script>alert(1)</script>", "x@example.com", "secret123")
    login(client, email="x@example.com", password="secret123")
    page = client.get("/").data

    assert b"<script>alert(1)</script>" not in page
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in page


# ---------------------------------------------------------------- signed-in redirects


def test_signed_in_login_page_redirects_home(client):
    login(client)
    response = client.get("/login")
    assert response.status_code == 302
    assert path_of(response) == "/"


def test_signed_in_register_page_redirects_home(client):
    login(client)
    response = client.get("/register")
    assert response.status_code == 302
    assert path_of(response) == "/"


# ---------------------------------------------------------------- logout


def test_logout_clears_session(client):
    login(client)
    response = client.get("/logout")

    assert response.status_code == 302
    assert path_of(response) == "/login"
    assert session_user_id(client) is None

    login_page = client.get("/login")
    # Jinja escapes the apostrophe.
    assert b"You&#39;ve been signed out." in login_page.data


def test_logout_when_signed_out(client):
    response = client.get("/logout")
    assert response.status_code == 302
    assert path_of(response) == "/login"


# ---------------------------------------------------------------- protected pages


def test_protected_pages_redirect_when_signed_out(client):
    for url in PROTECTED:
        response = client.get(url)
        assert response.status_code == 302, url
        assert path_of(response) == "/login", url

    login_page = client.get("/login")
    assert b"Please sign in to continue." in login_page.data


def test_protected_pages_open_when_signed_in(client):
    login(client)
    for url in PROTECTED:
        assert client.get(url).status_code == 200, url


def test_session_for_deleted_user_is_signed_out(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 9999

    response = client.get("/profile")
    assert response.status_code == 302
    assert path_of(response) == "/login"
    assert session_user_id(client) is None

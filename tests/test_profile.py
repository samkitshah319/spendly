import re
from urllib.parse import urlparse

import pytest

from app import app as flask_app

DEMO = {"email": "demo@spendly.com", "password": "demo123"}


def login(client, **overrides):
    return client.post("/login", data={**DEMO, **overrides})


def path_of(response):
    return urlparse(response.headers["Location"]).path


def profile_page(client):
    login(client)
    response = client.get("/profile")
    assert response.status_code == 200
    return response.get_data(as_text=True)


# ---------------------------------------------------------------- access


def test_signed_out_profile_redirects_to_login(client):
    response = client.get("/profile")
    assert response.status_code == 302
    assert path_of(response) == "/login"


def test_signed_in_profile_returns_200(client):
    login(client)
    assert client.get("/profile").status_code == 200


# ---------------------------------------------------------------- content


def test_shows_user_info_card(client):
    page = profile_page(client)
    assert "Demo User" in page
    assert "demo@spendly.com" in page
    assert "Member since" in page


def register_and_login(client, name, email, password="Spendly@123"):
    client.post("/register", data={"name": name, "email": email, "password": password})
    login(client, email=email, password=password)


def test_greets_and_shows_the_signed_in_user(client):
    register_and_login(client, "Priya Verma", "priya.verma42@gmail.com")
    page = client.get("/profile").get_data(as_text=True)

    assert "Hello, <em>Priya</em>" in page
    assert "Priya Verma" in page
    assert "priya.verma42@gmail.com" in page
    assert ">PV</div>" in page
    assert "Demo User" not in page
    assert "demo@spendly.com" not in page


def test_member_since_comes_from_created_at(client):
    page = profile_page(client)
    member_since = re.search(r"<dt>Member since</dt>\s*<dd>(.*?)</dd>", page).group(1)
    assert re.fullmatch(r"[A-Z][a-z]{2} \d{4}", member_since)


def test_single_word_name(client):
    register_and_login(client, "Tenzin", "tenzin07@outlook.in")
    page = client.get("/profile").get_data(as_text=True)
    assert "Hello, <em>Tenzin</em>" in page
    assert ">T</div>" in page


def test_user_name_is_escaped(client):
    register_and_login(client, "<script>alert(1)</script>", "xss01@gmail.com")
    page = client.get("/profile").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


def test_shows_three_summary_stats(client):
    page = profile_page(client)
    for label in ("Total spent", "Transactions", "Top category"):
        assert label in page
    assert "₹256.64" in page


def test_shows_transaction_table_with_at_least_three_rows(client):
    page = profile_page(client)
    tbody = re.search(r"<tbody>(.*?)</tbody>", page, re.S).group(1)
    assert tbody.count("<tr>") >= 3


def test_shows_category_breakdown_with_at_least_three_categories(client):
    page = profile_page(client)
    breakdown = re.search(r'<ul class="profile-legend">(.*?)</ul>', page, re.S).group(1)
    assert breakdown.count("<li") >= 3
    assert 'class="cat-bills"' in breakdown


def test_category_badges_use_css_classes(client):
    page = profile_page(client)
    assert 'class="cat-badge cat-food"' in page


def test_navbar_shows_signed_in_state(client):
    page = profile_page(client)
    assert 'aria-current="page">Demo User</a>' in page
    assert "Sign out" in page
    assert "Get started" not in page


def test_no_hex_colours_or_inline_styles(client):
    page = profile_page(client)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", page)
    assert "style=" not in page


# ---------------------------------------------------------------- inr filter


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, "₹0.00"),
        (7.2, "₹7.20"),
        (999.999, "₹1,000.00"),
        (123456, "₹1,23,456.00"),
        (1234567.5, "₹12,34,567.50"),
        (-58.3, "-₹58.30"),
        (None, ""),
        ("abc", ""),
        (float("inf"), ""),
    ],
)
def test_inr_filter(value, expected):
    assert flask_app.jinja_env.filters["inr"](value) == expected

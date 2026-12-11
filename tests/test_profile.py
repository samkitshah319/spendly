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


# ---------------------------------------------------------------- step 5: profile backend

import app as app_module  # noqa: E402
import database.db as db  # noqa: E402


def add_expense(user_id, amount, category="Food", date="2026-12-01", description="x"):
    conn = db.get_db()
    try:
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
        conn.commit()
    finally:
        conn.close()


def new_user_id(client, name="Asha Rao", email="asha.rao11@gmail.com"):
    register_and_login(client, name, email)
    return db.get_user_by_email(email)["id"]


def tbody_of(page):
    return re.search(r"<tbody>(.*?)</tbody>", page, re.S).group(1)


def legend_of(page):
    return re.search(r'<ul class="profile-legend">(.*?)</ul>', page, re.S).group(1)


class TestHardcodedDataRemoved:
    @pytest.mark.parametrize(
        "name", ["PROFILE_STATS", "PROFILE_TRANSACTIONS", "PROFILE_CATEGORIES"]
    )
    def test_constant_no_longer_exists(self, name):
        assert not hasattr(app_module, name), f"{name} should be deleted from app.py"


class TestDemoUserData:
    def test_shows_total_count_and_top_category(self, client):
        page = profile_page(client)
        assert "₹256.64" in page
        assert re.search(r">\s*8\s*<", page), "expected transaction count 8"
        assert "Bills" in page
        assert "₹85.00" in page

    def test_table_shows_all_eight_seeded_expenses(self, client):
        body = tbody_of(profile_page(client))
        assert body.count("<tr>") == 8
        for desc in ("Lunch at cafe", "Weekly groceries"):
            assert desc in body

    def test_table_is_newest_date_first(self, client):
        body = tbody_of(profile_page(client))
        # Weekly groceries is day 8, Lunch at cafe is day 1.
        assert body.index("Weekly groceries") < body.index("Lunch at cafe")

    def test_dates_are_formatted_without_leading_zero(self, client):
        body = tbody_of(profile_page(client))
        assert re.search(r"(?<!\d)8 [A-Z][a-z]{2} \d{4}", body)
        assert re.search(r"(?<!\d)1 [A-Z][a-z]{2} \d{4}", body)
        assert not re.search(r"\b0\d [A-Z][a-z]{2} \d{4}", body)
        assert not re.search(r"\d{4}-\d{2}-\d{2}", body)

    def test_category_breakdown_lists_seven_categories_bills_first(self, client):
        legend = legend_of(profile_page(client))
        assert legend.count("<li") == 7
        assert legend.index("Bills") < legend.index("Food")

    def test_food_category_total_sums_two_expenses(self, client):
        legend = legend_of(profile_page(client))
        assert "₹70.80" in legend


class TestTenRowLimit:
    def test_more_than_ten_expenses_shows_ten_rows_but_counts_all(self, client):
        uid = new_user_id(client)
        for i in range(1, 13):
            add_expense(uid, 10, "Food", f"2026-01-{i:02d}", f"Item-{i:02d}")
        page = client.get("/profile").get_data(as_text=True)
        body = tbody_of(page)

        assert body.count("<tr>") == 10
        assert "Item-12" in body and "Item-03" in body
        assert "Item-01" not in body and "Item-02" not in body
        assert "₹120.00" in page, "total must cover all 12 expenses"
        assert re.search(r">\s*12\s*<", page), "count must cover all 12 expenses"
        assert "10 most recent" in page

    def test_same_date_expenses_newest_entered_first(self, client):
        uid = new_user_id(client)
        add_expense(uid, 1, "Food", "2026-03-05", "First-entered")
        add_expense(uid, 2, "Food", "2026-03-05", "Second-entered")
        body = tbody_of(client.get("/profile").get_data(as_text=True))
        assert body.index("Second-entered") < body.index("First-entered")


class TestEmptyUser:
    def test_new_user_gets_200_with_zeros_and_empty_states(self, client):
        new_user_id(client)
        response = client.get("/profile")
        assert response.status_code == 200
        page = response.get_data(as_text=True)

        assert "₹0.00" in page
        assert "<tbody>" not in page, "no table expected when there are no expenses"
        assert "No expenses yet." in page
        assert "Nothing to break down yet." in page
        assert "No expenses logged yet" in page
        assert "—" in page, "top category should show a dash"
        assert "₹256.64" not in page

    def test_new_user_has_no_category_list_items(self, client):
        new_user_id(client)
        page = client.get("/profile").get_data(as_text=True)
        assert 'class="profile-legend"' not in page or "<li" not in legend_of(page)


class TestUserIsolation:
    def test_other_users_expenses_do_not_appear_for_demo(self, client):
        uid = new_user_id(client)
        add_expense(uid, 999, "Bills", "2026-12-09", "Secret-Rent")
        client.get("/logout")
        page = profile_page(client)
        assert "Secret-Rent" not in page
        assert "₹999.00" not in page
        assert "₹256.64" in page

    def test_demo_expenses_do_not_appear_for_other_user(self, client):
        uid = new_user_id(client)
        add_expense(uid, 33.33, "Health", "2026-12-09", "Own-Checkup")
        page = client.get("/profile").get_data(as_text=True)
        assert "Own-Checkup" in page
        assert "₹33.33" in page
        assert "Lunch at cafe" not in page
        assert "Weekly groceries" not in page
        assert "₹256.64" not in page


class TestDescriptionRendering:
    def test_empty_description_shows_dash(self, client):
        uid = new_user_id(client)
        add_expense(uid, 33.33, "Other", "2026-12-09", "")
        body = tbody_of(client.get("/profile").get_data(as_text=True))
        row = next(r for r in body.split("<tr>") if "₹33.33" in r)
        assert "—" in row

    def test_script_in_description_is_escaped(self, client):
        uid = new_user_id(client)
        add_expense(uid, 5, "Other", "2026-12-09", "<script>alert(1)</script>")
        page = client.get("/profile").get_data(as_text=True)
        assert "<script>alert(1)</script>" not in page
        assert "&lt;script&gt;" in page


class TestCategoryBreakdown:
    def test_percentages_are_share_of_total(self, client):
        uid = new_user_id(client)
        add_expense(uid, 75, "Food", "2026-12-01", "a")
        add_expense(uid, 25, "Bills", "2026-12-02", "b")
        legend = legend_of(client.get("/profile").get_data(as_text=True))
        assert "75%" in legend
        assert "25%" in legend
        assert legend.index("Food") < legend.index("Bills")

    def test_tied_categories_ordered_alphabetically(self, client):
        uid = new_user_id(client)
        add_expense(uid, 10, "Food", "2026-12-01", "a")
        add_expense(uid, 10, "Bills", "2026-12-02", "b")
        legend = legend_of(client.get("/profile").get_data(as_text=True))
        assert legend.index("Bills") < legend.index("Food")

    def test_unknown_category_uses_other_css_class(self, client):
        uid = new_user_id(client)
        add_expense(uid, 10, "Mystery", "2026-12-01", "odd")
        page = client.get("/profile").get_data(as_text=True)
        assert client.get("/profile").status_code == 200
        assert "Mystery" in page
        assert "cat-mystery" not in page
        assert "cat-other" in page


class TestSignedOutStillRedirects:
    def test_signed_out_redirects_even_after_data_exists(self, client):
        response = client.get("/profile")
        assert response.status_code == 302
        assert path_of(response) == "/login"


class TestHelpers:
    @pytest.mark.parametrize(
        "name, expected",
        [
            ("Food", "food"),
            ("Transport", "transport"),
            ("Bills", "bills"),
            ("Health", "health"),
            ("Entertainment", "entertainment"),
            ("Shopping", "shopping"),
            ("Other", "other"),
            ("Mystery", "other"),
            ("", "other"),
            ("food", "other"),
        ],
    )
    def test_category_slug(self, name, expected):
        assert app_module.category_slug(name) == expected

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("2026-12-08", "8 Dec 2026"),
            ("2026-01-31", "31 Jan 2026"),
            ("2025-03-01", "1 Mar 2025"),
            ("not-a-date", "not-a-date"),
            ("2026-13-45", "2026-13-45"),
            ("", ""),
        ],
    )
    def test_format_expense_date(self, value, expected):
        assert app_module.format_expense_date(value) == expected


class TestQueryFunctions:
    def test_summary_for_user_without_expenses_is_zero(self, client):
        uid = new_user_id(client)
        summary = db.get_expense_summary(uid)
        assert summary["total"] == 0
        assert summary["count"] == 0

    def test_summary_for_demo_user(self, client):
        uid = db.get_user_by_email(DEMO["email"])["id"]
        summary = db.get_expense_summary(uid)
        assert round(summary["total"], 2) == 256.64
        assert summary["count"] == 8

    def test_recent_expenses_respects_limit_and_order(self, client):
        uid = db.get_user_by_email(DEMO["email"])["id"]
        rows = db.get_recent_expenses(uid, limit=3)
        assert len(rows) == 3
        dates = [r["date"] for r in rows]
        assert dates == sorted(dates, reverse=True)

    def test_category_totals_sorted_biggest_first_and_scoped(self, client):
        uid = db.get_user_by_email(DEMO["email"])["id"]
        rows = db.get_category_totals(uid)
        assert len(rows) == 7
        assert rows[0]["category"] == "Bills"
        totals = [r["total"] for r in rows]
        assert totals == sorted(totals, reverse=True)

    def test_queries_are_scoped_to_user(self, client):
        other = new_user_id(client)
        assert db.get_recent_expenses(other) == []
        assert db.get_category_totals(other) == []

import os
import re
from datetime import date

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_PATH = os.path.join(PROJECT_ROOT, "templates", "add_expense.html")
CSS_PATH = os.path.join(PROJECT_ROOT, "static", "css", "add_expense.css")

CATEGORIES = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]
ADD_URL = "/expenses/add"


def _sign_in(client, user_id=1, name="Demo User"):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = name


def _count(tmp_db, user_id=None):
    conn = tmp_db.get_db()
    try:
        if user_id is None:
            return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
        return conn.execute(
            "SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
    finally:
        conn.close()


def _latest(tmp_db):
    conn = tmp_db.get_db()
    try:
        return conn.execute("SELECT * FROM expenses ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        conn.close()


def _valid(**overrides):
    data = {
        "amount": "123.45",
        "category": "Food",
        "date": "2026-03-10",
        "description": "Lunch special",
    }
    data.update(overrides)
    return data


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class TestAuthGuard:
    def test_get_logged_out_redirects_to_login(self, client):
        response = client.get(ADD_URL)
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")

    def test_post_logged_out_redirects_and_inserts_nothing(self, client, tmp_db):
        before = _count(tmp_db)
        response = client.post(ADD_URL, data=_valid())
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")
        assert _count(tmp_db) == before

    def test_nonexistent_user_session_redirects_to_login(self, client, tmp_db):
        _sign_in(client, user_id=999)
        before = _count(tmp_db)
        response = client.post(ADD_URL, data=_valid())
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")
        assert _count(tmp_db) == before


class TestGetForm:
    def test_get_renders_form(self, client):
        _sign_in(client)
        response = client.get(ADD_URL)
        assert response.status_code == 200
        body = response.get_data(as_text=True)
        assert f'action="{ADD_URL}"' in body

    def test_date_prefilled_with_today(self, client):
        _sign_in(client)
        body = client.get(ADD_URL).get_data(as_text=True)
        assert f'value="{date.today().isoformat()}"' in body

    @pytest.mark.parametrize("category", CATEGORIES)
    def test_category_option_present(self, client, category):
        _sign_in(client)
        body = client.get(ADD_URL).get_data(as_text=True)
        assert f'<option value="{category}"' in body


class TestValidSubmission:
    def test_valid_post_redirects_to_profile(self, client):
        _sign_in(client)
        response = client.post(ADD_URL, data=_valid())
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/profile")

    def test_valid_post_saves_row(self, client, tmp_db):
        _sign_in(client)
        before = _count(tmp_db, 1)
        client.post(ADD_URL, data=_valid())
        assert _count(tmp_db, 1) == before + 1
        row = _latest(tmp_db)
        assert row["user_id"] == 1
        assert row["amount"] == pytest.approx(123.45)
        assert row["category"] == "Food"
        assert row["date"] == "2026-03-10"
        assert row["description"] == "Lunch special"

    def test_user_id_form_field_is_ignored(self, client, tmp_db):
        other = tmp_db.create_user("Other", "other@example.com", "pw123456")
        _sign_in(client)
        client.post(ADD_URL, data=_valid(user_id=str(other)))
        row = _latest(tmp_db)
        assert row["user_id"] == 1, "user_id must come from session, not form"

    def test_amount_rounded_to_two_decimals(self, client, tmp_db):
        _sign_in(client)
        client.post(ADD_URL, data=_valid(amount="10.456"))
        assert _latest(tmp_db)["amount"] == pytest.approx(10.46)

    def test_date_normalised(self, client, tmp_db):
        _sign_in(client)
        client.post(ADD_URL, data=_valid(date="2026-1-5"))
        assert _latest(tmp_db)["date"] == "2026-01-05"

    @pytest.mark.parametrize("desc", ["", "   "])
    def test_blank_description_stored_as_null(self, client, tmp_db, desc):
        _sign_in(client)
        client.post(ADD_URL, data=_valid(description=desc))
        assert _latest(tmp_db)["description"] is None

    def test_description_200_chars_accepted(self, client, tmp_db):
        _sign_in(client)
        before = _count(tmp_db)
        response = client.post(ADD_URL, data=_valid(description="a" * 200))
        assert response.status_code == 302
        assert _count(tmp_db) == before + 1

    @pytest.mark.parametrize("category", CATEGORIES)
    def test_every_category_accepted(self, client, tmp_db, category):
        _sign_in(client)
        before = _count(tmp_db)
        response = client.post(ADD_URL, data=_valid(category=category))
        assert response.status_code == 302
        assert _count(tmp_db) == before + 1

    def test_profile_shows_new_expense_and_flash(self, client):
        _sign_in(client)
        response = client.post(
            ADD_URL,
            data=_valid(amount="777.25", description="Unique zebra purchase"),
            follow_redirects=True,
        )
        assert response.status_code == 200
        body = response.get_data(as_text=True)
        assert "Expense added." in body
        assert "\u20b9777.25" in body
        assert "Unique zebra purchase" in body

    def test_other_user_profile_does_not_show_expense(self, client, tmp_db):
        other = tmp_db.create_user("Other", "other@example.com", "pw123456")
        _sign_in(client)
        client.post(ADD_URL, data=_valid(description="Unique zebra purchase"))
        client.get("/logout")
        _sign_in(client, user_id=other, name="Other")
        body = client.get("/profile").get_data(as_text=True)
        assert "Unique zebra purchase" not in body


class TestInvalidSubmission:
    @pytest.mark.parametrize(
        "field,value",
        [
            ("amount", ""),
            ("amount", "0"),
            ("amount", "-5"),
            ("amount", "abc"),
            ("amount", "nan"),
            ("amount", "inf"),
            ("amount", "1e999"),
            ("amount", "0.001"),
            ("amount", "10000000.01"),
            ("category", "Travel"),
            ("category", "food"),
            ("category", ""),
            ("date", "2026-13-01"),
            ("date", "18-12-2026"),
            ("date", ""),
            ("description", "x" * 201),
        ],
    )
    def test_invalid_input_rejected(self, client, tmp_db, field, value):
        _sign_in(client)
        before = _count(tmp_db)
        response = client.post(ADD_URL, data=_valid(**{field: value}))
        assert response.status_code == 400, f"{field}={value!r} should give 400"
        assert _count(tmp_db) == before, "no row may be inserted"
        body = response.get_data(as_text=True)
        assert "auth-error" in body, "error message should be shown in auth-error"

    def test_invalid_rerenders_entered_values(self, client):
        _sign_in(client)
        response = client.post(
            ADD_URL,
            data=_valid(amount="abc", category="Health", description="Keep me please"),
        )
        assert response.status_code == 400
        body = response.get_data(as_text=True)
        assert "abc" in body
        assert "Keep me please" in body
        assert re.search(r'<option value="Health"[^>]*\bselected\b', body), (
            "chosen category should be selected"
        )

    def test_sql_injection_description_stored_literally(self, client, tmp_db):
        _sign_in(client)
        payload = "'); DROP TABLE expenses;--"
        response = client.post(ADD_URL, data=_valid(description=payload))
        assert response.status_code == 302
        assert _latest(tmp_db)["description"] == payload


class TestFiles:
    def test_template_extends_base(self):
        assert _read(TEMPLATE_PATH).lstrip().startswith('{% extends "base.html" %}')

    @pytest.mark.parametrize("needle", ["style=", "<style", "<script"])
    def test_template_has_no_inline_style_or_script(self, needle):
        assert needle not in _read(TEMPLATE_PATH)

    @pytest.mark.parametrize(
        "pattern", [r"#[0-9a-fA-F]{3,8}\b", r"rgba?\(", r"hsla?\("]
    )
    def test_css_has_no_hardcoded_colours(self, pattern):
        assert not re.search(pattern, _read(CSS_PATH))

    def test_profile_links_to_add_expense(self, client):
        _sign_in(client)
        body = client.get("/profile").get_data(as_text=True)
        assert 'href="/expenses/add"' in body

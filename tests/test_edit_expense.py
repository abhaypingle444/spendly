import re

import pytest

CATEGORIES = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]


def _sign_in(client, user_id=1, name="Demo User"):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = name


def _edit_url(expense_id):
    return f"/expenses/{expense_id}/edit"


def _row(tmp_db, expense_id):
    conn = tmp_db.get_db()
    try:
        row = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _demo_expense(tmp_db, description="Groceries"):
    """Return the seeded demo-user expense with the given description."""
    conn = tmp_db.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE user_id = 1 AND description = ?", (description,)
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def _demo_ids(tmp_db):
    conn = tmp_db.get_db()
    try:
        return [r[0] for r in conn.execute(
            "SELECT id FROM expenses WHERE user_id = 1 ORDER BY id").fetchall()]
    finally:
        conn.close()


def _other_user_expense(tmp_db):
    """Create a second user with one expense; return (user_id, expense_id)."""
    other_id = tmp_db.create_user("Other", "other@example.com", "pw123456")
    conn = tmp_db.get_db()
    try:
        cur = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (other_id, 77.0, "Bills", "2026-02-02", "Other secret"),
        )
        conn.commit()
        return other_id, cur.lastrowid
    finally:
        conn.close()


def _valid(**overrides):
    data = {
        "amount": "321.50",
        "category": "Transport",
        "date": "2026-04-15",
        "description": "Updated desc",
    }
    data.update(overrides)
    return data


class TestAuthGuard:
    def test_get_logged_out_redirects_to_login(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        response = client.get(_edit_url(eid))
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")

    def test_post_logged_out_redirects_and_does_not_update(self, client, tmp_db):
        before = _demo_expense(tmp_db)
        response = client.post(_edit_url(before["id"]), data=_valid())
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")
        assert _row(tmp_db, before["id"]) == before


class TestOwnership:
    @pytest.mark.parametrize("method", ["get", "post"])
    def test_missing_id_returns_404(self, client, method):
        _sign_in(client)
        response = getattr(client, method)(_edit_url(999999), **(
            {"data": _valid()} if method == "post" else {}))
        assert response.status_code == 404

    @pytest.mark.parametrize("method", ["get", "post"])
    def test_other_users_expense_returns_404(self, client, tmp_db, method):
        _, other_eid = _other_user_expense(tmp_db)
        before = _row(tmp_db, other_eid)
        _sign_in(client, user_id=1)
        kwargs = {"data": _valid()} if method == "post" else {}
        response = getattr(client, method)(_edit_url(other_eid), **kwargs)
        assert response.status_code == 404
        assert _row(tmp_db, other_eid) == before, "Other user's row must be unchanged"

    def test_other_users_data_not_leaked_on_get(self, client, tmp_db):
        _, other_eid = _other_user_expense(tmp_db)
        _sign_in(client, user_id=1)
        body = client.get(_edit_url(other_eid)).get_data(as_text=True)
        assert "Other secret" not in body


class TestGetForm:
    def test_get_renders_prefilled_form(self, client, tmp_db):
        exp = _demo_expense(tmp_db)
        _sign_in(client)
        response = client.get(_edit_url(exp["id"]))
        assert response.status_code == 200
        body = response.get_data(as_text=True)
        assert f'action="/expenses/{exp["id"]}/edit"' in body
        assert f'value="{exp["amount"]:.2f}"' in body
        assert 'value="450.00"' in body
        assert f'value="{exp["date"]}"' in body
        assert f'value="{exp["description"]}"' in body

    def test_category_option_selected(self, client, tmp_db):
        exp = _demo_expense(tmp_db)
        _sign_in(client)
        body = client.get(_edit_url(exp["id"])).get_data(as_text=True)
        match = re.search(r'<option value="Food"[^>]*>', body)
        assert match and "selected" in match.group(0), "Food option should be selected"
        for other in CATEGORIES:
            if other == exp["category"]:
                continue
            m = re.search(rf'<option value="{other}"[^>]*>', body)
            assert m and "selected" not in m.group(0), f"{other} must not be selected"

    def test_heading_and_button_say_edit_update(self, client, tmp_db):
        exp = _demo_expense(tmp_db)
        _sign_in(client)
        body = client.get(_edit_url(exp["id"])).get_data(as_text=True)
        assert "Edit expense" in body
        assert "Update expense" in body
        assert "Save expense" not in body


class TestValidUpdate:
    def test_valid_post_redirects_to_profile(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        response = client.post(_edit_url(eid), data=_valid())
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/profile")

    def test_valid_post_updates_row(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        count_before = len(_demo_ids(tmp_db))
        _sign_in(client)
        client.post(_edit_url(eid), data=_valid())
        row = _row(tmp_db, eid)
        assert row["amount"] == pytest.approx(321.50)
        assert row["category"] == "Transport"
        assert row["date"] == "2026-04-15"
        assert row["description"] == "Updated desc"
        assert row["user_id"] == 1
        assert len(_demo_ids(tmp_db)) == count_before, "No rows should be added"

    def test_flash_message_visible_after_redirect(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        response = client.post(_edit_url(eid), data=_valid(), follow_redirects=True)
        assert response.status_code == 200
        assert "Expense updated." in response.get_data(as_text=True)

    def test_empty_description_stored_as_null(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        response = client.post(_edit_url(eid), data=_valid(description=""))
        assert response.status_code == 302
        assert _row(tmp_db, eid)["description"] is None

    def test_user_id_form_field_is_ignored(self, client, tmp_db):
        other_id, _ = _other_user_expense(tmp_db)
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        client.post(_edit_url(eid), data=_valid(user_id=str(other_id)))
        assert _row(tmp_db, eid)["user_id"] == 1

    def test_sql_injection_description_stored_literally(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        payload = "x'); DROP TABLE expenses;--"
        _sign_in(client)
        client.post(_edit_url(eid), data=_valid(description=payload))
        assert _row(tmp_db, eid)["description"] == payload


class TestInvalidUpdate:
    @pytest.mark.parametrize(
        "overrides",
        [
            {"amount": ""},
            {"amount": "-5"},
            {"amount": "0"},
            {"amount": "abc"},
            {"category": "NotACategory"},
            {"category": ""},
            {"date": ""},
            {"date": "not-a-date"},
            {"date": "2026-13-45"},
            {"description": "x" * 201},
        ],
    )
    def test_invalid_input_returns_400_and_row_unchanged(self, client, tmp_db, overrides):
        before = _demo_expense(tmp_db)
        _sign_in(client)
        response = client.post(_edit_url(before["id"]), data=_valid(**overrides))
        assert response.status_code == 400, f"Expected 400 for {overrides}"
        assert _row(tmp_db, before["id"]) == before, "DB row must be unchanged"

    def test_invalid_rerender_keeps_submitted_values(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        response = client.post(
            _edit_url(eid),
            data=_valid(amount="-5", description="Keep me", date="2026-05-05"),
        )
        assert response.status_code == 400
        body = response.get_data(as_text=True)
        assert 'value="-5"' in body
        assert 'value="Keep me"' in body
        assert 'value="2026-05-05"' in body
        m = re.search(r'<option value="Transport"[^>]*>', body)
        assert m and "selected" in m.group(0)
        assert f'action="/expenses/{eid}/edit"' in body

    def test_invalid_shows_error_message(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        response = client.post(_edit_url(eid), data=_valid(amount=""))
        assert response.status_code == 400
        body = response.get_data(as_text=True).lower()
        assert "amount" in body, "Expected an error mentioning amount"

    def test_description_of_exactly_200_chars_is_accepted(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        response = client.post(_edit_url(eid), data=_valid(description="y" * 200))
        assert response.status_code == 302
        assert _row(tmp_db, eid)["description"] == "y" * 200


class TestProfileEditLinks:
    def test_each_transaction_row_has_edit_link(self, client, tmp_db):
        _sign_in(client)
        body = client.get("/profile").get_data(as_text=True)
        ids = _demo_ids(tmp_db)
        assert ids
        # Profile may show only recent transactions; at least one link must exist
        # and every link must point to an owned expense.
        links = re.findall(r'href="/expenses/(\d+)/edit"', body)
        assert links, "Expected edit links on profile"
        assert all(int(i) in ids for i in links)

    def test_transaction_table_has_five_column_headers(self, client):
        _sign_in(client)
        body = client.get("/profile").get_data(as_text=True)
        assert body.count('<th scope="col"') == 5


class TestUnchangedPages:
    def test_add_page_unchanged(self, client):
        _sign_in(client)
        response = client.get("/expenses/add")
        assert response.status_code == 200
        body = response.get_data(as_text=True)
        assert "Add expense" in body
        assert "Save expense" in body
        assert 'action="/expenses/add"' in body
        assert "Update expense" not in body

    def test_delete_still_stub(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        response = client.get(f"/expenses/{eid}/delete")
        assert "Delete expense — coming in Step 9" in response.get_data(as_text=True)

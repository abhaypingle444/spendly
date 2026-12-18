import re

import pytest


def _sign_in(client, user_id=1, name="Demo User"):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = name


def _delete_url(expense_id):
    return f"/expenses/{expense_id}/delete"


def _row(tmp_db, expense_id):
    conn = tmp_db.get_db()
    try:
        row = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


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


def _demo_expense(tmp_db, description="Groceries"):
    conn = tmp_db.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE user_id = 1 AND description = ?", (description,)
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def _insert_expense(tmp_db, user_id, amount, category, date, description):
    conn = tmp_db.get_db()
    try:
        cur = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def _other_user_expense(tmp_db):
    other_id = tmp_db.create_user("Other", "other@example.com", "pw123456")
    eid = _insert_expense(tmp_db, other_id, 77.0, "Bills", "2026-02-02", "Other secret")
    return other_id, eid


class TestAuthGuard:
    def test_post_logged_out_redirects_to_login(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        response = client.post(_delete_url(eid))
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")

    def test_post_logged_out_deletes_nothing(self, client, tmp_db):
        before = _demo_expense(tmp_db)
        total = _count(tmp_db)
        client.post(_delete_url(before["id"]))
        assert _row(tmp_db, before["id"]) == before
        assert _count(tmp_db) == total


class TestHappyPath:
    def test_post_redirects_to_profile(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        response = client.post(_delete_url(eid))
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/profile")

    def test_post_removes_row_from_db(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        client.post(_delete_url(eid))
        assert _row(tmp_db, eid) is None, "Expense row should be gone"

    def test_post_removes_only_target_row(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        total = _count(tmp_db)
        _sign_in(client)
        client.post(_delete_url(eid))
        assert _count(tmp_db) == total - 1

    def test_follow_redirect_shows_success_flash(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        response = client.post(_delete_url(eid), follow_redirects=True)
        assert response.status_code == 200
        assert "Expense deleted." in response.get_data(as_text=True)

    def test_flash_uses_success_category(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        client.post(_delete_url(eid))
        with client.session_transaction() as sess:
            flashes = sess.get("_flashes", [])
        assert ("success", "Expense deleted.") in [tuple(f) for f in flashes]

    def test_deleted_expense_gone_from_profile_list(self, client, tmp_db):
        eid = _insert_expense(tmp_db, 1, 123.0, "Other", "2026-03-10", "UniqueDeleteMeXyz")
        _sign_in(client)
        client.post(_delete_url(eid))
        body = client.get("/profile?date_from=2026-03-01&date_to=2026-03-31").get_data(as_text=True)
        assert "UniqueDeleteMeXyz" not in body

    def test_deleted_expense_no_longer_in_total(self, client, tmp_db):
        _insert_expense(tmp_db, 1, 98765.0, "Other", "2019-05-10", "Big one")
        keep = _insert_expense(tmp_db, 1, 111.0, "Other", "2019-05-11", "Small one")
        _sign_in(client)
        url = "/profile?date_from=2019-05-01&date_to=2019-05-31"
        assert "98,765" in client.get(url).get_data(as_text=True)
        big = _row(tmp_db, keep - 1)["id"]
        client.post(_delete_url(big))
        body = client.get(url).get_data(as_text=True)
        assert "98,765" not in body
        assert "Small one" in body

    def test_deleting_twice_second_returns_404(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        assert client.post(_delete_url(eid)).status_code == 302
        assert client.post(_delete_url(eid)).status_code == 404


class TestOwnership:
    def test_missing_id_returns_404(self, client):
        _sign_in(client)
        assert client.post(_delete_url(999999)).status_code == 404

    def test_other_users_expense_returns_404(self, client, tmp_db):
        _, other_eid = _other_user_expense(tmp_db)
        _sign_in(client, user_id=1)
        assert client.post(_delete_url(other_eid)).status_code == 404

    def test_other_users_expense_is_kept(self, client, tmp_db):
        _, other_eid = _other_user_expense(tmp_db)
        before = _row(tmp_db, other_eid)
        _sign_in(client, user_id=1)
        client.post(_delete_url(other_eid))
        assert _row(tmp_db, other_eid) == before, "Other user's expense must survive"

    def test_own_expenses_unaffected_by_failed_cross_user_delete(self, client, tmp_db):
        _, other_eid = _other_user_expense(tmp_db)
        total = _count(tmp_db, user_id=1)
        _sign_in(client, user_id=1)
        client.post(_delete_url(other_eid))
        assert _count(tmp_db, user_id=1) == total

    def test_404_body_does_not_leak_other_users_data(self, client, tmp_db):
        _, other_eid = _other_user_expense(tmp_db)
        _sign_in(client, user_id=1)
        body = client.post(_delete_url(other_eid)).get_data(as_text=True)
        assert "Other secret" not in body


class TestMethods:
    def test_get_returns_405(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        assert client.get(_delete_url(eid)).status_code == 405

    def test_get_does_not_delete(self, client, tmp_db):
        before = _demo_expense(tmp_db)
        _sign_in(client)
        client.get(_delete_url(before["id"]))
        assert _row(tmp_db, before["id"]) == before

    @pytest.mark.parametrize("method", ["put", "patch", "delete"])
    def test_other_methods_not_allowed(self, client, tmp_db, method):
        before = _demo_expense(tmp_db)
        _sign_in(client)
        response = getattr(client, method)(_delete_url(before["id"]))
        assert response.status_code == 405
        assert _row(tmp_db, before["id"]) == before

    def test_non_integer_id_returns_404(self, client):
        _sign_in(client)
        assert client.post("/expenses/abc/delete").status_code == 404


class TestDateFilteredEmptyState:
    def test_deleting_last_expense_in_filtered_view_shows_empty_row(self, client, tmp_db):
        eid = _insert_expense(tmp_db, 1, 55.0, "Food", "2020-01-15", "OnlyJanExpenseQq")
        _sign_in(client)
        url = "/profile?date_from=2020-01-01&date_to=2020-01-31"
        assert "OnlyJanExpenseQq" in client.get(url).get_data(as_text=True)

        client.post(_delete_url(eid))
        response = client.get(url)
        body = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "OnlyJanExpenseQq" not in body
        assert "No expenses yet." in body, "Empty-state row expected"

    def test_other_expenses_outside_filter_remain_after_delete(self, client, tmp_db):
        eid = _insert_expense(tmp_db, 1, 55.0, "Food", "2020-01-15", "OnlyJanExpenseQq")
        total_before = _count(tmp_db, 1)
        _sign_in(client)
        client.post(_delete_url(eid))
        assert _count(tmp_db, 1) == total_before - 1


class TestProfileRendering:
    def test_each_row_has_post_delete_form_with_correct_action(self, client, tmp_db):
        _sign_in(client)
        body = client.get("/profile").get_data(as_text=True)
        eid = _demo_expense(tmp_db)["id"]
        pattern = (
            r'<form[^>]*method="post"[^>]*action="/expenses/%d/delete"[^>]*>'
            r'|<form[^>]*action="/expenses/%d/delete"[^>]*method="post"[^>]*>'
        ) % (eid, eid)
        assert re.search(pattern, body, re.IGNORECASE), "Expected POST delete form for expense"

    def test_delete_form_has_data_confirm_attribute(self, client, tmp_db):
        _sign_in(client)
        body = client.get("/profile").get_data(as_text=True)
        forms = re.findall(r'<form[^>]*/expenses/\d+/delete[^>]*>', body)
        assert forms, "No delete forms found"
        for form in forms:
            assert "data-confirm" in form, f"Missing data-confirm: {form}"

    def test_delete_form_count_matches_expense_count(self, client, tmp_db):
        _sign_in(client)
        body = client.get("/profile").get_data(as_text=True)
        forms = re.findall(r'<form[^>]*/expenses/\d+/delete[^>]*>', body)
        assert len(forms) >= 1
        assert len(forms) <= _count(tmp_db, 1)

    def test_edit_link_still_present_next_to_delete(self, client, tmp_db):
        _sign_in(client)
        eid = _demo_expense(tmp_db)["id"]
        body = client.get("/profile").get_data(as_text=True)
        assert f"/expenses/{eid}/edit" in body

    def test_no_inline_js_handlers_on_delete_form(self, client, tmp_db):
        _sign_in(client)
        body = client.get("/profile").get_data(as_text=True)
        forms = re.findall(r'<form[^>]*/expenses/\d+/delete[^>]*>', body)
        for form in forms:
            assert "onsubmit" not in form.lower()
            assert "onclick" not in form.lower()


class TestOtherPagesUnchanged:
    def test_add_page_returns_200(self, client):
        _sign_in(client)
        assert client.get("/expenses/add").status_code == 200

    def test_edit_page_returns_200(self, client, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        _sign_in(client)
        assert client.get(f"/expenses/{eid}/edit").status_code == 200


class TestDeleteExpenseHelper:
    @pytest.fixture(autouse=True)
    def _setup_db(self, tmp_db):
        tmp_db.init_db()
        tmp_db.seed_db()

    def test_returns_true_when_row_deleted(self, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        assert tmp_db.delete_expense(eid, 1) is True

    def test_row_removed_after_true(self, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        tmp_db.delete_expense(eid, 1)
        assert _row(tmp_db, eid) is None

    def test_returns_false_for_missing_id(self, tmp_db):
        total = _count(tmp_db)
        assert tmp_db.delete_expense(999999, 1) is False
        assert _count(tmp_db) == total

    def test_returns_false_for_wrong_user(self, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        before = _row(tmp_db, eid)
        assert tmp_db.delete_expense(eid, 99999) is False
        assert _row(tmp_db, eid) == before, "Row must be kept when user does not own it"

    def test_other_users_row_kept_when_demo_user_attempts(self, tmp_db):
        _, other_eid = _other_user_expense(tmp_db)
        assert tmp_db.delete_expense(other_eid, 1) is False
        assert _row(tmp_db, other_eid) is not None

    def test_second_delete_returns_false(self, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        assert tmp_db.delete_expense(eid, 1) is True
        assert tmp_db.delete_expense(eid, 1) is False

    def test_only_target_row_deleted(self, tmp_db):
        eid = _demo_expense(tmp_db)["id"]
        total = _count(tmp_db)
        tmp_db.delete_expense(eid, 1)
        assert _count(tmp_db) == total - 1

    def test_sql_injection_in_id_does_not_delete_everything(self, tmp_db):
        total = _count(tmp_db)
        try:
            result = tmp_db.delete_expense("1 OR 1=1", 1)
        except Exception:
            result = False
        assert result is False
        assert _count(tmp_db) == total

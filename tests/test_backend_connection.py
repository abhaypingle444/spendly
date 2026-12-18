"""Tests for database/queries.py and the DB-backed /profile route (Step 5)."""

from datetime import date

import pytest

DEMO_ID = 1


@pytest.fixture
def queries(app):
    """The app fixture has already created and seeded the temporary DB."""
    import database.queries as queries

    return queries


@pytest.fixture
def empty_user_id(tmp_db, app):
    """A registered user with no expenses."""
    return tmp_db.create_user("Empty User", "empty@example.com", "password123")


def add_expense(tmp_db, user_id, amount, category, day, description="x"):
    conn = tmp_db.get_db()
    try:
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, day, description),
        )
        conn.commit()
    finally:
        conn.close()


def sign_in(client, user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = "Someone"


# ------------------------------------------------------------------ #
# User                                                                #
# ------------------------------------------------------------------ #

def test_get_user_by_id_returns_demo_user(queries):
    user = queries.get_user_by_id(DEMO_ID)
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    assert user["initials"] == "DU"
    assert user["member_since"] == date.today().strftime("%B %Y")


def test_get_user_by_id_missing_returns_none(queries):
    assert queries.get_user_by_id(9999) is None


def test_profile_with_stale_session_redirects_to_login(client):
    sign_in(client, 9999)
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "user_id" not in sess


# === BEGIN TRANSACTIONS ===

def test_transactions_demo_user_newest_first(queries):
    txs = queries.get_recent_transactions(DEMO_ID)
    assert len(txs) == 8
    for t in txs:
        assert set(t) == {"id", "date", "description", "category", "amount"}
        assert isinstance(t["date"], date)
        assert isinstance(t["amount"], float)
    dates = [t["date"] for t in txs]
    assert dates == sorted(dates, reverse=True)
    assert txs[0]["description"] == "Gift"
    assert txs[-1]["description"] == "Electricity bill"


def test_transactions_limit_respected(queries):
    txs = queries.get_recent_transactions(DEMO_ID, limit=3)
    assert len(txs) == 3
    assert txs == queries.get_recent_transactions(DEMO_ID)[:3]


def test_transactions_null_description_becomes_empty_string(
    queries, tmp_db, empty_user_id
):
    add_expense(tmp_db, empty_user_id, 99.0, "Food", "2026-01-15", None)
    txs = queries.get_recent_transactions(empty_user_id)
    assert len(txs) == 1
    assert txs[0]["description"] == ""
    assert txs[0]["date"] == date(2026, 1, 15)
    assert txs[0]["amount"] == 99.0


def test_transactions_empty_user_returns_empty_list(queries, empty_user_id):
    assert queries.get_recent_transactions(empty_user_id) == []


def test_transactions_other_users_expenses_excluded(
    queries, tmp_db, empty_user_id
):
    add_expense(tmp_db, empty_user_id, 1.0, "Food", "2099-12-31", "Not demo's")
    demo_txs = queries.get_recent_transactions(DEMO_ID)
    assert len(demo_txs) == 8
    assert all(t["description"] != "Not demo's" for t in demo_txs)


def test_transactions_shown_on_profile_newest_first(client):
    sign_in(client, DEMO_ID)
    response = client.get("/profile")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Electricity bill" in html
    assert "Gift" in html
    assert html.index("Gift") < html.index("Dinner with friends")
    assert html.index("Dinner with friends") < html.index("Electricity bill")
# === END TRANSACTIONS ===


# === BEGIN SUMMARY ===
def test_summary_seed_values(queries):
    stats = queries.get_summary_stats(DEMO_ID)
    assert stats["total_spent"] == pytest.approx(7849.50)
    assert stats["transaction_count"] == 8
    assert stats["top_category"] == "Bills"


def test_summary_types(queries):
    stats = queries.get_summary_stats(DEMO_ID)
    assert isinstance(stats["total_spent"], float)
    assert isinstance(stats["transaction_count"], int)
    assert isinstance(stats["top_category"], str)


def test_summary_empty_user(queries, empty_user_id):
    assert queries.get_summary_stats(empty_user_id) == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": "—",
    }


def test_summary_tie_goes_to_alphabetical_first(queries, tmp_db):
    user_id = tmp_db.create_user("Tie User", "tie@example.com", "password123")
    add_expense(tmp_db, user_id, 100.0, "Transport", "2026-01-05")
    add_expense(tmp_db, user_id, 100.0, "Food", "2026-01-06")
    add_expense(tmp_db, user_id, 50.0, "Health", "2026-01-07")
    stats = queries.get_summary_stats(user_id)
    assert stats["top_category"] == "Food"
    assert stats["total_spent"] == pytest.approx(250.0)
    assert stats["transaction_count"] == 3


def test_summary_isolated_from_other_users(queries, tmp_db, empty_user_id):
    add_expense(tmp_db, empty_user_id, 99999.0, "Other", "2026-01-05")
    stats = queries.get_summary_stats(DEMO_ID)
    assert stats["total_spent"] == pytest.approx(7849.50)
    assert stats["transaction_count"] == 8
    assert stats["top_category"] == "Bills"


def test_summary_profile_page_demo(client):
    sign_in(client, DEMO_ID)
    response = client.get("/profile")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "₹7,849.50" in body
    assert "Bills" in body


def test_summary_profile_page_empty_user(client, empty_user_id):
    sign_in(client, empty_user_id)
    response = client.get("/profile")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "₹0.00" in body
    assert "—" in body
# === END SUMMARY ===


# === BEGIN CATEGORIES ===
def test_categories_demo_order(queries):
    names = [c["name"] for c in queries.get_category_breakdown(DEMO_ID)]
    assert names == [
        "Bills", "Shopping", "Transport", "Entertainment", "Food", "Other", "Health",
    ]


def test_categories_demo_food_amount(queries):
    cats = {c["name"]: c for c in queries.get_category_breakdown(DEMO_ID)}
    assert cats["Food"]["amount"] == pytest.approx(770.50)
    assert isinstance(cats["Food"]["amount"], float)


def test_categories_keys_exact(queries):
    for c in queries.get_category_breakdown(DEMO_ID):
        assert set(c.keys()) == {"name", "amount", "pct"}


def test_categories_pct_sums_to_100(queries):
    pcts = [c["pct"] for c in queries.get_category_breakdown(DEMO_ID)]
    assert all(isinstance(p, int) for p in pcts)
    assert pcts == [32, 19, 15, 11, 10, 8, 5]
    assert sum(pcts) == 100


def test_categories_remainder_goes_to_first(queries, tmp_db):
    uid = tmp_db.create_user("Even Split", "even@example.com", "password123")
    add_expense(tmp_db, uid, 100.0, "Food", "2026-01-01")
    add_expense(tmp_db, uid, 100.0, "Bills", "2026-01-02")
    add_expense(tmp_db, uid, 100.0, "Health", "2026-01-03")
    cats = queries.get_category_breakdown(uid)
    assert [c["name"] for c in cats] == ["Bills", "Food", "Health"]
    assert [c["pct"] for c in cats] == [34, 33, 33]
    assert sum(c["pct"] for c in cats) == 100


def test_categories_empty_user(queries, empty_user_id):
    assert queries.get_category_breakdown(empty_user_id) == []


def test_categories_no_leak_between_users(queries, tmp_db, empty_user_id):
    before = queries.get_category_breakdown(DEMO_ID)
    add_expense(tmp_db, empty_user_id, 99999.0, "Travel", "2026-01-01")
    after = queries.get_category_breakdown(DEMO_ID)
    assert after == before
    assert "Travel" not in [c["name"] for c in after]
# === END CATEGORIES ===

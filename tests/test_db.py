import os
import re
import sqlite3
from datetime import date

import pytest
from werkzeug.security import check_password_hash

REQUIRED_CATEGORIES = {
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
}


def _table_names(db):
    conn = db.get_db()
    try:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        return {row["name"] for row in rows}
    finally:
        conn.close()


def _scalar(db, sql, params=()):
    conn = db.get_db()
    try:
        return conn.execute(sql, params).fetchone()[0]
    finally:
        conn.close()


def test_init_db_creates_tables_and_is_repeatable(tmp_db):
    tmp_db.init_db()
    tmp_db.init_db()
    assert {"users", "expenses"} <= _table_names(tmp_db)


def test_get_db_enforces_foreign_keys_and_row_names(tmp_db):
    conn = tmp_db.get_db()
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.row_factory is sqlite3.Row
    finally:
        conn.close()


def test_seed_creates_one_user_and_eight_expenses(tmp_db):
    tmp_db.init_db()
    tmp_db.seed_db()
    assert _scalar(tmp_db, "SELECT COUNT(*) FROM users") == 1
    assert _scalar(tmp_db, "SELECT COUNT(*) FROM expenses") == 8


def test_seed_twice_does_not_duplicate(tmp_db):
    tmp_db.init_db()
    tmp_db.seed_db()
    tmp_db.seed_db()
    assert _scalar(tmp_db, "SELECT COUNT(*) FROM users") == 1
    assert _scalar(tmp_db, "SELECT COUNT(*) FROM expenses") == 8


def test_seed_skipped_when_any_user_exists(tmp_db):
    tmp_db.init_db()
    conn = tmp_db.get_db()
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("Someone", "someone@example.com", "x"),
    )
    conn.commit()
    conn.close()

    tmp_db.seed_db()

    assert _scalar(tmp_db, "SELECT COUNT(*) FROM users") == 1
    assert _scalar(tmp_db, "SELECT COUNT(*) FROM expenses") == 0


def test_seed_covers_all_categories(tmp_db):
    tmp_db.init_db()
    tmp_db.seed_db()
    conn = tmp_db.get_db()
    categories = {row[0] for row in conn.execute("SELECT category FROM expenses")}
    conn.close()
    assert categories == REQUIRED_CATEGORIES


def test_seed_dates_are_iso_and_in_current_month(tmp_db):
    tmp_db.init_db()
    tmp_db.seed_db()
    conn = tmp_db.get_db()
    dates = [row[0] for row in conn.execute("SELECT date FROM expenses")]
    conn.close()
    assert len(dates) == 8
    today = date.today()
    for value in dates:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
        parsed = date.fromisoformat(value)
        assert (parsed.year, parsed.month) == (today.year, today.month)


def test_seed_dates_valid_in_short_month(tmp_db, monkeypatch):
    class FakeDate(date):
        @classmethod
        def today(cls):
            return date(2027, 2, 10)

    monkeypatch.setattr(tmp_db, "date", FakeDate)
    tmp_db.init_db()
    tmp_db.seed_db()
    conn = tmp_db.get_db()
    dates = [row[0] for row in conn.execute("SELECT date FROM expenses")]
    conn.close()
    assert all(date.fromisoformat(v).month == 2 for v in dates)


def test_demo_password_is_hashed(tmp_db):
    tmp_db.init_db()
    tmp_db.seed_db()
    conn = tmp_db.get_db()
    stored = conn.execute("SELECT password_hash FROM users").fetchone()[0]
    conn.close()
    assert stored != "demo123"
    assert check_password_hash(stored, "demo123")


def test_duplicate_email_rejected(tmp_db):
    tmp_db.init_db()
    conn = tmp_db.get_db()
    insert = "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)"
    conn.execute(insert, ("A", "dup@example.com", "x"))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(insert, ("B", "dup@example.com", "y"))
    conn.close()


def test_expense_with_unknown_user_rejected(tmp_db):
    tmp_db.init_db()
    conn = tmp_db.get_db()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
            (999, 1.0, "Food", "2026-01-01"),
        )
    conn.close()


def test_created_at_default_is_timestamp(tmp_db):
    tmp_db.init_db()
    conn = tmp_db.get_db()
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("A", "ts@example.com", "x"),
    )
    value = conn.execute("SELECT created_at FROM users").fetchone()[0]
    conn.close()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", value)


def _columns(db, table):
    conn = db.get_db()
    try:
        rows = conn.execute("SELECT * FROM pragma_table_info(?)", (table,)).fetchall()
        return {row["name"]: row for row in rows}
    finally:
        conn.close()


@pytest.mark.parametrize(
    "table, expected",
    [
        (
            "users",
            {
                "id": ("INTEGER", False),
                "name": ("TEXT", True),
                "email": ("TEXT", True),
                "password_hash": ("TEXT", True),
                "created_at": ("TEXT", True),
            },
        ),
        (
            "expenses",
            {
                "id": ("INTEGER", False),
                "user_id": ("INTEGER", True),
                "amount": ("REAL", True),
                "category": ("TEXT", True),
                "date": ("TEXT", True),
                "description": ("TEXT", False),
                "created_at": ("TEXT", True),
            },
        ),
    ],
)
def test_schema_columns_types_and_not_null(tmp_db, table, expected):
    tmp_db.init_db()
    columns = _columns(tmp_db, table)
    assert set(columns) == set(expected)
    for name, (col_type, not_null) in expected.items():
        assert columns[name]["type"] == col_type, name
        if name != "id":
            assert bool(columns[name]["notnull"]) == not_null, name
    assert columns["id"]["pk"] == 1


def test_seed_demo_user_details(tmp_db):
    tmp_db.init_db()
    tmp_db.seed_db()
    conn = tmp_db.get_db()
    user = conn.execute("SELECT name, email FROM users").fetchone()
    conn.close()
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"


def test_seed_expenses_belong_to_demo_user(tmp_db):
    tmp_db.init_db()
    tmp_db.seed_db()
    conn = tmp_db.get_db()
    demo_id = conn.execute(
        "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
    ).fetchone()[0]
    owners = {row[0] for row in conn.execute("SELECT user_id FROM expenses")}
    conn.close()
    assert owners == {demo_id}


def test_app_startup_creates_and_seeds_database(client, tmp_db):
    assert os.path.exists(tmp_db.DB_PATH)
    assert {"users", "expenses"} <= _table_names(tmp_db)
    assert _scalar(tmp_db, "SELECT COUNT(*) FROM users") == 1
    assert _scalar(tmp_db, "SELECT COUNT(*) FROM expenses") == 8
    assert client.get("/").status_code == 200

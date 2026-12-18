import calendar
import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "expense_tracker.db",
)


def get_db():
    """Return a SQLite connection with row access by name and FK enforcement on."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create all tables if they do not already exist."""
    conn = get_db()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT    NOT NULL,
                email         TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                amount      REAL    NOT NULL,
                category    TEXT    NOT NULL,
                date        TEXT    NOT NULL,
                description TEXT,
                created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def create_user(name, email, password):
    """Insert a user with a hashed password. Return the new id, or None if the email is taken."""
    conn = get_db()
    try:
        cursor = conn.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (name, email, generate_password_hash(password, method="pbkdf2:sha256")),
        )
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the user row for an email, or None if there is no match."""
    conn = get_db()
    try:
        return conn.execute(
            """
            SELECT id, name, email, password_hash
            FROM users
            WHERE email = ?
            """,
            (email,),
        ).fetchone()
    finally:
        conn.close()


def create_expense(user_id, amount, category, expense_date, description):
    """Insert an expense. Return the new id, or None if user_id does not exist."""
    conn = get_db()
    try:
        cursor = conn.execute(
            """
            INSERT INTO expenses (user_id, amount, category, date, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, amount, category, expense_date, description),
        )
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def update_expense(expense_id, user_id, amount, category, expense_date, description):
    """Update the user's expense. Return True if a row was updated, False otherwise."""
    conn = get_db()
    try:
        cursor = conn.execute(
            """
            UPDATE expenses
            SET amount = ?, category = ?, date = ?, description = ?
            WHERE id = ? AND user_id = ?
            """,
            (amount, category, expense_date, description, expense_id, user_id),
        )
        conn.commit()
        return cursor.rowcount == 1
    finally:
        conn.close()


def delete_expense(expense_id, user_id):
    """Delete the user's expense. Return True if a row was deleted, False otherwise."""
    conn = get_db()
    try:
        cursor = conn.execute(
            """
            DELETE FROM expenses
            WHERE id = ? AND user_id = ?
            """,
            (expense_id, user_id),
        )
        conn.commit()
        return cursor.rowcount == 1
    finally:
        conn.close()


def seed_db():
    """Insert a demo user and sample expenses, only if the users table is empty."""
    conn = get_db()
    try:
        has_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if has_users:
            return

        # pbkdf2:sha256 used for portability — scrypt is unavailable on some Python builds.
        cursor = conn.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (
                "Demo User",
                "demo@spendly.com",
                generate_password_hash("demo123", method="pbkdf2:sha256"),
            ),
        )
        user_id = cursor.lastrowid

        today = date.today()
        last_day = calendar.monthrange(today.year, today.month)[1]

        def day_of_month(day):
            return date(today.year, today.month, min(day, last_day)).isoformat()

        sample_expenses = [
            (user_id, 2500.00, "Bills", day_of_month(1), "Electricity bill"),
            (user_id, 450.00, "Food", day_of_month(3), "Groceries"),
            (user_id, 1200.00, "Transport", day_of_month(5), "Monthly metro pass"),
            (user_id, 380.00, "Health", day_of_month(8), "Pharmacy"),
            (user_id, 899.00, "Entertainment", day_of_month(11), "Streaming subscription"),
            (user_id, 1500.00, "Shopping", day_of_month(14), "New shoes"),
            (user_id, 320.50, "Food", day_of_month(18), "Dinner with friends"),
            (user_id, 600.00, "Other", day_of_month(22), "Gift"),
        ]
        conn.executemany(
            """
            INSERT INTO expenses (user_id, amount, category, date, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            sample_expenses,
        )
        conn.commit()
    finally:
        conn.close()

"""Read-only query helpers for the profile page. No Flask imports."""

from datetime import date, datetime

from database.db import get_db


def _make_initials(name):
    words = name.split()
    if not words:
        return ""
    if len(words) == 1:
        return words[0][0].upper()
    return (words[0][0] + words[-1][0]).upper()


_DATE_RANGE_SQL = " AND date BETWEEN ? AND ?"


def _date_filter(date_from=None, date_to=None):
    """Return (sql_fragment, params) for an inclusive date range; filter only when both bounds are set."""
    if date_from and date_to:
        return _DATE_RANGE_SQL, (date_from, date_to)
    return "", ()


def get_user_by_id(user_id):
    """Return name, email, member_since ("Month YYYY") and initials, or None."""
    conn = get_db()
    try:
        row = conn.execute(
            """
            SELECT name, email, created_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    created = datetime.strptime(row["created_at"], "%Y-%m-%d %H:%M:%S")
    return {
        "name": row["name"],
        "email": row["email"],
        "member_since": created.strftime("%B %Y"),
        "initials": _make_initials(row["name"]),
    }


# === BEGIN TRANSACTIONS ===
def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    """Return the user's most recent expenses, newest first, optionally within a date range."""
    date_sql, date_params = _date_filter(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT id, date, description, category, amount
            FROM expenses
            WHERE user_id = ?
            """
            + date_sql
            + """
            ORDER BY date DESC, id DESC
            LIMIT ?
            """,
            (user_id, *date_params, limit),
        ).fetchall()
    finally:
        conn.close()

    return [
        {
            "id": row["id"],
            "date": date.fromisoformat(row["date"]),
            "description": row["description"] or "",
            "category": row["category"],
            "amount": float(row["amount"]),
        }
        for row in rows
    ]


def get_expense_by_id(expense_id, user_id):
    """Return {id, amount, category, date, description} for the user's expense, or None."""
    conn = get_db()
    try:
        row = conn.execute(
            """
            SELECT id, amount, category, date, description
            FROM expenses
            WHERE id = ? AND user_id = ?
            """,
            (expense_id, user_id),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    return {
        "id": row["id"],
        "amount": float(row["amount"]),
        "category": row["category"],
        "date": row["date"],
        "description": row["description"] or "",
    }
# === END TRANSACTIONS ===


# === BEGIN SUMMARY ===
def get_summary_stats(user_id, date_from=None, date_to=None):
    """Return total_spent (float), transaction_count (int) and top_category (str)."""
    date_sql, date_params = _date_filter(date_from, date_to)
    params = (user_id, *date_params)
    conn = get_db()
    try:
        totals = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS cnt
            FROM expenses
            WHERE user_id = ?
            """
            + date_sql,
            params,
        ).fetchone()
        top = conn.execute(
            """
            SELECT category
            FROM expenses
            WHERE user_id = ?
            """
            + date_sql
            + """
            GROUP BY category
            ORDER BY SUM(amount) DESC, category ASC
            LIMIT 1
            """,
            params,
        ).fetchone()
    finally:
        conn.close()

    return {
        "total_spent": float(totals["total"]),
        "transaction_count": int(totals["cnt"]),
        "top_category": top["category"] if top is not None else "—",
    }
# === END SUMMARY ===


# === BEGIN CATEGORIES ===
def get_category_breakdown(user_id, date_from=None, date_to=None):
    """Return [{name, amount, pct}] per category, largest first; pcts sum to 100."""
    date_sql, date_params = _date_filter(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT category AS name, SUM(amount) AS amount
            FROM expenses
            WHERE user_id = ?
            """
            + date_sql
            + """
            GROUP BY category
            ORDER BY SUM(amount) DESC, category ASC
            """,
            (user_id, *date_params),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return []

    total = sum(row["amount"] for row in rows)
    breakdown = [
        {
            "name": row["name"],
            "amount": float(row["amount"]),
            "pct": int(round(row["amount"] / total * 100)) if total else 0,
        }
        for row in rows
    ]
    if total:
        breakdown[0]["pct"] += 100 - sum(c["pct"] for c in breakdown)
    return breakdown
# === END CATEGORIES ===

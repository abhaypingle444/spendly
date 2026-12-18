import calendar
import math
import os
from datetime import date, datetime

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import (
    create_expense,
    create_user,
    delete_expense as remove_expense,
    get_db,
    get_user_by_email,
    init_db,
    seed_db,
    update_expense,
)
from database.queries import (
    get_category_breakdown,
    get_expense_by_id,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-insecure-secret-key")

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Date filter helpers                                                 #
# ------------------------------------------------------------------ #

def _parse_iso_date(value):
    """Return a date for a YYYY-MM-DD string, or None if missing or malformed."""
    try:
        return datetime.strptime(value or "", "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_date_range(args):
    """Return (date_from, date_to, error). Dates are ISO strings, or both None for no filter."""
    start = _parse_iso_date(args.get("date_from"))
    end = _parse_iso_date(args.get("date_to"))
    if start is None or end is None:
        return None, None, None
    if start > end:
        return None, None, "Start date must be before end date."
    return start.isoformat(), end.isoformat(), None


def _shift_months(day, months):
    """Return the same day `months` months earlier, clamped to that month's last day."""
    years, month_index = divmod(day.month - 1 - months, 12)
    year, month = day.year + years, month_index + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _build_presets(today):
    """Return the quick-select presets as [{label, date_from, date_to}]."""
    month_start = today.replace(day=1)
    month_end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    return [
        {"label": "This Month", "date_from": month_start.isoformat(), "date_to": month_end.isoformat()},
        {"label": "Last 3 Months", "date_from": _shift_months(today, 3).isoformat(), "date_to": today.isoformat()},
        {"label": "Last 6 Months", "date_from": _shift_months(today, 6).isoformat(), "date_to": today.isoformat()},
        {"label": "All Time", "date_from": None, "date_to": None},
    ]


# ------------------------------------------------------------------ #
# Expense form helpers                                                #
# ------------------------------------------------------------------ #

EXPENSE_CATEGORIES = ("Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other")
MAX_EXPENSE_AMOUNT = 10_000_000
MAX_DESCRIPTION_LENGTH = 200


def _validate_expense_form(form):
    """Return (values, error). values holds DB-ready fields; error is a message or None."""
    amount_raw = form.get("amount", "").strip()
    category = form.get("category", "").strip()
    description = form.get("description", "").strip()

    if not amount_raw:
        return None, "Please enter an amount."
    try:
        amount = float(amount_raw)
    except ValueError:
        return None, "Amount must be a number."
    if not math.isfinite(amount):
        return None, "Amount must be a number."
    amount = round(amount, 2)
    if amount <= 0:
        return None, "Amount must be greater than zero."
    if amount > MAX_EXPENSE_AMOUNT:
        return None, "Amount is too large."
    if category not in EXPENSE_CATEGORIES:
        return None, "Please choose a valid category."
    expense_date = _parse_iso_date(form.get("date", "").strip())
    if expense_date is None:
        return None, "Please enter a valid date."
    if len(description) > MAX_DESCRIPTION_LENGTH:
        return None, f"Description must be {MAX_DESCRIPTION_LENGTH} characters or fewer."

    return {
        "amount": amount,
        "category": category,
        "expense_date": expense_date.isoformat(),
        "description": description or None,
    }, None


def _render_edit_form(expense_id, form, error=None):
    """Render the shared expense form in edit mode."""
    return render_template(
        "add_expense.html",
        categories=EXPENSE_CATEGORIES,
        form=form,
        error=error,
        form_action=url_for("edit_expense", id=expense_id),
        page_title="Edit expense",
        page_subtitle="Update this expense in ₹",
        submit_label="Update expense",
    )


# ------------------------------------------------------------------ #
# Routes                                                            #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")
    local, _, domain = email.partition("@")

    error = None
    if not name:
        error = "Please enter your name."
    elif not email:
        error = "Please enter your email address."
    elif not local or not domain:
        error = "Please enter a valid email address."
    elif len(password) < 8:
        error = "Password must be at least 8 characters."
    elif password != confirm_password:
        error = "Passwords do not match."
    elif create_user(name, email, password) is None:
        error = "An account with that email already exists."

    if error:
        return render_template("register.html", error=error, name=name, email=email), 400

    return redirect(url_for("login", registered=1))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not email or not password:
        error = "Please enter your email and password."
        return render_template("login.html", error=error, email=email), 400

    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        error = "Invalid email or password."
        return render_template("login.html", error=error, email=email), 401

    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]
    user = get_user_by_id(user_id)
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    date_from, date_to, date_error = _parse_date_range(request.args)
    if date_error:
        flash(date_error, "error")

    # === BEGIN TRANSACTIONS ===
    transactions = get_recent_transactions(user_id, date_from=date_from, date_to=date_to)
    # === END TRANSACTIONS ===

    # === BEGIN SUMMARY ===
    stats = get_summary_stats(user_id, date_from=date_from, date_to=date_to)
    # === END SUMMARY ===

    # === BEGIN CATEGORIES ===
    categories = get_category_breakdown(user_id, date_from=date_from, date_to=date_to)
    # === END CATEGORIES ===

    presets = _build_presets(date.today())
    for preset in presets:
        preset["active"] = (preset["date_from"], preset["date_to"]) == (date_from, date_to)
    custom_active = date_from is not None and not any(p["active"] for p in presets)

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        categories=categories,
        presets=presets,
        date_from=date_from,
        date_to=date_to,
        custom_active=custom_active,
    )


@app.route("/analytics")
def analytics():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template("analytics.html")


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template(
            "add_expense.html",
            categories=EXPENSE_CATEGORIES,
            form={"date": date.today().isoformat()},
        )

    values, error = _validate_expense_form(request.form)
    if error:
        return render_template(
            "add_expense.html",
            categories=EXPENSE_CATEGORIES,
            form=request.form,
            error=error,
        ), 400

    if create_expense(session["user_id"], **values) is None:
        session.clear()
        return redirect(url_for("login"))

    flash("Expense added.", "success")
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]
    expense = get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        return _render_edit_form(id, {
            "amount": f"{expense['amount']:.2f}",
            "category": expense["category"],
            "date": expense["date"],
            "description": expense["description"],
        })

    values, error = _validate_expense_form(request.form)
    if error:
        return _render_edit_form(id, request.form, error), 400

    if not update_expense(id, user_id, **values):
        abort(404)

    flash("Expense updated.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    if not remove_expense(id, session["user_id"]):
        abort(404)

    flash("Expense deleted.", "success")
    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)

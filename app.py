import os
from datetime import date

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-insecure-secret-key")

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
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

    # Temporary sample data — replaced by DB queries in a later step
    user = {
        "name": "Demo User",
        "email": "demo@spendly.com",
        "initials": "DU",
        "member_since": date(2026, 11, 1),
    }
    stats = {"total_spent": 7849.50, "transaction_count": 8, "top_category": "Bills"}
    transactions = [
        {"date": date(2026, 11, 22), "description": "Gift", "category": "Other", "amount": 600.00},
        {"date": date(2026, 11, 18), "description": "Dinner with friends", "category": "Food", "amount": 320.50},
        {"date": date(2026, 11, 14), "description": "New shoes", "category": "Shopping", "amount": 1500.00},
        {"date": date(2026, 11, 11), "description": "Streaming subscription", "category": "Entertainment", "amount": 899.00},
        {"date": date(2026, 11, 8), "description": "Pharmacy", "category": "Health", "amount": 380.00},
        {"date": date(2026, 11, 5), "description": "Monthly metro pass", "category": "Transport", "amount": 1200.00},
        {"date": date(2026, 11, 3), "description": "Groceries", "category": "Food", "amount": 450.00},
        {"date": date(2026, 11, 1), "description": "Electricity bill", "category": "Bills", "amount": 2500.00},
    ]
    categories = [
        {"name": "Bills", "amount": 2500.00, "percent": 32},
        {"name": "Shopping", "amount": 1500.00, "percent": 19},
        {"name": "Transport", "amount": 1200.00, "percent": 15},
        {"name": "Entertainment", "amount": 899.00, "percent": 11},
        {"name": "Food", "amount": 770.50, "percent": 10},
        {"name": "Other", "amount": 600.00, "percent": 8},
        {"name": "Health", "amount": 380.00, "percent": 5},
    ]
    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        categories=categories,
    )


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)

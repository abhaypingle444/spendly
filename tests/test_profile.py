import os
import re
from datetime import date
from contextlib import contextmanager

import pytest
from flask import template_rendered

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_PATH = os.path.join(PROJECT_ROOT, "templates", "profile.html")
PROFILE_CSS_PATH = os.path.join(PROJECT_ROOT, "static", "css", "profile.css")
STYLE_CSS_PATH = os.path.join(PROJECT_ROOT, "static", "css", "style.css")

DEMO = {"email": "demo@spendly.com", "password": "demo123"}

TRANSACTIONS = [
    ("Gift", "Other", "₹600.00"),
    ("Dinner with friends", "Food", "₹320.50"),
    ("New shoes", "Shopping", "₹1,500.00"),
    ("Streaming subscription", "Entertainment", "₹899.00"),
    ("Pharmacy", "Health", "₹380.00"),
    ("Monthly metro pass", "Transport", "₹1,200.00"),
    ("Groceries", "Food", "₹450.00"),
    ("Electricity bill", "Bills", "₹2,500.00"),
]

CATEGORIES = [
    ("Bills", "₹2,500.00", 32),
    ("Shopping", "₹1,500.00", 19),
    ("Transport", "₹1,200.00", 15),
    ("Entertainment", "₹899.00", 11),
    ("Food", "₹770.50", 10),
    ("Other", "₹600.00", 8),
    ("Health", "₹380.00", 5),
]


def _sign_in(client, name="Navbar Name"):
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["user_name"] = name


def _profile_body(client):
    _sign_in(client)
    response = client.get("/profile")
    assert response.status_code == 200
    return response.get_data(as_text=True)


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


@contextmanager
def captured_context(app):
    recorded = []

    def record(sender, template, context, **extra):
        recorded.append((template, context))

    template_rendered.connect(record, app)
    try:
        yield recorded
    finally:
        template_rendered.disconnect(record, app)


# ------------------------------------------------------------------ #
# Access                                                              #
# ------------------------------------------------------------------ #

def test_profile_redirects_when_signed_out(client):
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_profile_renders_when_signed_in(client):
    body = _profile_body(client)
    assert "coming in Step 4" not in body
    assert 'class="profile-page"' in body


def test_demo_login_lands_on_profile(client):
    response = client.post("/login", data=DEMO, follow_redirects=True)
    assert response.status_code == 200
    assert response.request.path == "/profile"
    assert "Recent transactions" in response.get_data(as_text=True)


@pytest.mark.parametrize("path", ["/login", "/register"])
def test_signed_in_user_sent_to_profile(client, path):
    _sign_in(client)
    response = client.get(path, follow_redirects=True)
    assert response.request.path == "/profile"
    assert 'class="profile-page"' in response.get_data(as_text=True)


def test_logout_still_goes_to_landing(client):
    _sign_in(client)
    response = client.get("/logout")
    assert response.status_code == 302
    assert not response.headers["Location"].endswith("/profile")
    assert response.headers["Location"].endswith("/")


# ------------------------------------------------------------------ #
# Content                                                             #
# ------------------------------------------------------------------ #

def test_user_card_details(client):
    body = _profile_body(client)
    assert '<h1 class="profile-name">Demo User</h1>' in body
    assert "demo@spendly.com" in body
    assert ">DU<" in body
    assert f"Member since {date.today().strftime('%B %Y')}" in " ".join(body.split())


def test_stat_cards(client):
    body = _profile_body(client)
    assert ">₹7,849.50<" in body
    assert '<dd class="profile-stat-value">8</dd>' in body
    assert '<dd class="profile-stat-value">Bills</dd>' in body


@pytest.mark.parametrize("description,category,amount", TRANSACTIONS)
def test_all_transactions_shown(client, description, category, amount):
    body = _profile_body(client)
    assert f'<td class="profile-cell-desc">{description}</td>' in body
    assert f'<span class="profile-tag">{category}</span>' in body
    assert f'<td class="profile-cell-amount">{amount}</td>' in body


def test_transaction_row_count(client):
    body = _profile_body(client)
    assert body.count('class="profile-row"') == 8


@pytest.mark.parametrize("name,amount,percent", CATEGORIES)
def test_all_categories_shown(client, name, amount, percent):
    body = _profile_body(client)
    assert f'<span class="profile-cat-name">{name}</span>' in body
    assert f'<span class="profile-cat-amount">{amount}</span>' in body
    assert re.search(
        rf'<progress class="profile-bar" value="{percent}" max="100"\s+'
        rf'aria-label="{name}: {percent}% of spending"',
        body,
    )


def test_amounts_use_rupees_not_dollars(client):
    body = _profile_body(client)
    assert "₹" in body
    assert "$" not in body


def test_sample_figures_agree(app, client):
    _sign_in(client)
    with captured_context(app) as recorded:
        client.get("/profile")

    (template, context), = recorded
    assert template.name == "profile.html"

    stats = context["stats"]
    transactions = context["transactions"]
    categories = context["categories"]
    total = stats["total_spent"]

    assert sum(t["amount"] for t in transactions) == pytest.approx(total)
    assert sum(c["amount"] for c in categories) == pytest.approx(total)
    assert len(transactions) == stats["transaction_count"]
    assert sum(c["pct"] for c in categories) == 100
    for c in categories:
        assert c["pct"] == round(c["amount"] / total * 100)
    assert stats["top_category"] == categories[0]["name"]

    dates = [t["date"] for t in transactions]
    assert dates == sorted(dates, reverse=True)
    amounts = [c["amount"] for c in categories]
    assert amounts == sorted(amounts, reverse=True)


def test_single_h1_and_table_headers(client):
    body = _profile_body(client)
    assert body.count("<h1") == 1
    assert body.count('<th scope="col"') == 4


# ------------------------------------------------------------------ #
# Navbar                                                              #
# ------------------------------------------------------------------ #

def test_navbar_name_links_to_profile(client):
    _sign_in(client, name="Navbar Name")
    body = client.get("/").get_data(as_text=True)
    assert '<a href="/profile" class="nav-user">Navbar Name</a>' in body


def test_mobile_rule_keeps_nav_user_visible():
    css = _read(STYLE_CSS_PATH)
    assert ".nav-links a:not(.nav-cta):not(.nav-signout):not(.nav-user)" in css
    assert ".nav-links a.nav-user" in css


# ------------------------------------------------------------------ #
# Project rules                                                       #
# ------------------------------------------------------------------ #

def test_profile_template_has_no_inline_styles():
    html = _read(TEMPLATE_PATH)
    assert "style=" not in html
    assert "<style" not in html
    assert "<script" not in html


def test_profile_template_extends_base():
    assert _read(TEMPLATE_PATH).startswith('{% extends "base.html" %}')


def test_profile_css_has_no_hardcoded_colours():
    css = _read(PROFILE_CSS_PATH)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css)
    assert "rgb(" not in css
    assert "rgba(" not in css
    assert "hsl(" not in css


def test_profile_css_progress_selectors_separate():
    css = _read(PROFILE_CSS_PATH)
    for selectors in re.findall(r"([^{}]+)\{", css):
        assert not ("-webkit-progress" in selectors and "-moz-progress" in selectors)


@pytest.mark.parametrize(
    "path,text",
    [
        ("/expenses/add", "Add expense — coming in Step 7"),
        ("/expenses/1/edit", "Edit expense — coming in Step 8"),
        ("/expenses/1/delete", "Delete expense — coming in Step 9"),
    ],
)
def test_expense_stubs_unchanged(client, path, text):
    response = client.get(path)
    assert response.status_code == 200
    assert response.get_data(as_text=True) == text

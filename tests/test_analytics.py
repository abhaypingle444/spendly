import os
import re

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_PATH = os.path.join(PROJECT_ROOT, "templates", "analytics.html")
ANALYTICS_CSS_PATH = os.path.join(PROJECT_ROOT, "static", "css", "analytics.css")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _sign_in(client, name="Demo User"):
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["user_name"] = name


def test_analytics_redirects_to_login_when_signed_out(client):
    response = client.get("/analytics")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_analytics_renders_for_signed_in_user(client):
    _sign_in(client)
    response = client.get("/analytics")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Advanced Analytics" in html
    assert "Coming soon" in html
    assert "crafting something special" in html


def test_navbar_hides_analytics_when_signed_out(client):
    html = client.get("/").get_data(as_text=True)
    assert 'href="/analytics"' not in html


def test_navbar_shows_analytics_when_signed_in(client):
    _sign_in(client)
    html = client.get("/terms").get_data(as_text=True)
    assert 'href="/analytics"' in html
    assert "nav-active" not in html


def test_navbar_highlights_analytics_on_analytics_page(client):
    _sign_in(client)
    html = client.get("/analytics").get_data(as_text=True)
    assert re.search(r'<a href="/analytics" class="nav-analytics nav-active" aria-current="page">Analytics</a>', html)


def test_analytics_template_rules():
    html = _read(TEMPLATE_PATH)
    assert html.startswith('{% extends "base.html" %}')
    assert "style=" not in html
    assert "<style" not in html
    assert "<script" not in html


def test_analytics_css_has_no_hardcoded_colours():
    css = _read(ANALYTICS_CSS_PATH)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css)
    assert "rgb(" not in css
    assert "rgba(" not in css
    assert "hsl(" not in css


def test_analytics_assets_exist():
    for name in ("clock.svg", "status-dots.svg"):
        path = os.path.join(PROJECT_ROOT, "static", "images", "analytics", name)
        assert os.path.getsize(path) > 0

import os

import pytest

from conftest import PROJECT_ROOT

DEMO = {"email": "demo@spendly.com", "password": "demo123"}
NEW_USER = {
    "name": "New User",
    "email": "new.user@example.com",
    "password": "s3cret-pass",
    "confirm_password": "s3cret-pass",
}
INVALID = "Invalid email or password."


def _session(client):
    with client.session_transaction() as sess:
        return dict(sess)


def _sign_in(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["user_name"] = "Demo User"


def _user_count(db):
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()


def test_get_login_shows_form(client):
    response = client.get("/login")

    assert response.status_code == 200
    assert 'name="password"' in response.get_data(as_text=True)
    assert "user_id" not in _session(client)


def test_demo_login_stores_only_id_and_name(client):
    response = client.post("/login", data=DEMO)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    assert _session(client) == {"user_id": 1, "user_name": "Demo User"}


def test_navbar_shows_user_after_login(client):
    body = client.post("/login", data=DEMO, follow_redirects=True).get_data(
        as_text=True
    )

    assert "Demo User" in body
    assert "Sign out" in body
    assert 'class="nav-signout"' in body
    assert "Get started" not in body


@pytest.mark.parametrize("email", ["  DEMO@Spendly.com ", "DEMO@SPENDLY.COM"])
def test_email_is_normalised(client, email):
    response = client.post("/login", data={**DEMO, "email": email})

    assert response.status_code == 302
    assert _session(client)["user_id"] == 1


def test_newly_registered_user_can_sign_in(client):
    client.post("/register", data=NEW_USER)
    response = client.post(
        "/login",
        data={"email": NEW_USER["email"], "password": NEW_USER["password"]},
    )

    assert response.status_code == 302
    assert _session(client)["user_name"] == "New User"


@pytest.mark.parametrize(
    "data",
    [
        {**DEMO, "password": "wrong-password"},
        {**DEMO, "email": "nobody@example.com"},
        {**DEMO, "password": " demo123"},
    ],
)
def test_bad_credentials_are_rejected(client, data):
    response = client.post("/login", data=data)

    assert response.status_code == 401
    assert INVALID in response.get_data(as_text=True)
    assert "user_id" not in _session(client)


@pytest.mark.parametrize(
    "field, value", [("email", ""), ("email", "   "), ("password", "")]
)
def test_empty_fields_are_rejected(client, field, value):
    response = client.post("/login", data={**DEMO, field: value})

    assert response.status_code == 400
    assert "auth-error" in response.get_data(as_text=True)
    assert "user_id" not in _session(client)


def test_form_keeps_email_but_not_password(client):
    response = client.post("/login", data={**DEMO, "password": "wrong-password"})

    body = response.get_data(as_text=True)
    assert 'value="demo@spendly.com"' in body
    assert "wrong-password" not in body


@pytest.mark.parametrize("path", ["/terms", "/privacy"])
def test_session_survives_navigation(client, path):
    client.post("/login", data=DEMO)
    response = client.get(path)

    assert response.status_code == 200
    assert "Demo User" in response.get_data(as_text=True)
    assert _session(client)["user_id"] == 1


@pytest.mark.parametrize(
    "method, path, data",
    [
        ("GET", "/login", None),
        ("POST", "/login", DEMO),
        ("GET", "/register", None),
        ("POST", "/register", NEW_USER),
    ],
)
def test_signed_in_user_is_redirected(client, tmp_db, method, path, data):
    _sign_in(client)
    response = client.open(path, method=method, data=data)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    assert _user_count(tmp_db) == 1


def test_logout_ends_session(client):
    _sign_in(client)
    response = client.get("/logout")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    assert _session(client) == {}

    body = client.get("/").get_data(as_text=True)
    assert "Sign in" in body
    assert "Get started" in body
    assert "Sign out" not in body


def test_logout_when_signed_out(client):
    response = client.get("/logout", follow_redirects=True)

    assert response.status_code == 200
    assert response.history[0].status_code == 302


def test_login_clears_previous_session(client):
    with client.session_transaction() as sess:
        sess["stale"] = "x"

    client.post("/login", data=DEMO)

    assert "stale" not in _session(client)


def test_get_user_by_email(tmp_db):
    tmp_db.init_db()
    tmp_db.seed_db()

    user = tmp_db.get_user_by_email(DEMO["email"])

    assert user.keys() == ["id", "name", "email", "password_hash"]
    assert user["name"] == "Demo User"
    assert tmp_db.get_user_by_email("nobody@example.com") is None


def test_sign_out_link_is_not_hidden_on_mobile():
    with open(os.path.join(PROJECT_ROOT, "static", "css", "style.css")) as css:
        assert ".nav-links a:not(.nav-cta):not(.nav-signout)" in css.read()

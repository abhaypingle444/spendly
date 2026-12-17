import pytest
from werkzeug.security import check_password_hash

VALID = {
    "name": "New User",
    "email": "new.user@example.com",
    "password": "s3cret-pass",
    "confirm_password": "s3cret-pass",
}
SUCCESS = "Account created. Please sign in."
DUPLICATE = "An account with that email already exists."


def _scalar(db, sql, params=()):
    conn = db.get_db()
    try:
        return conn.execute(sql, params).fetchone()[0]
    finally:
        conn.close()


def _user_count(db):
    return _scalar(db, "SELECT COUNT(*) FROM users")


def test_get_register_shows_form(client, tmp_db):
    response = client.get("/register")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'name="password"' in body
    assert 'name="confirm_password"' in body


def test_valid_registration_redirects_to_login(client, tmp_db):
    response = client.post("/register", data=VALID)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login?registered=1")


def test_success_message_shown_after_redirect(client, tmp_db):
    response = client.post("/register", data=VALID, follow_redirects=True)

    assert SUCCESS in response.get_data(as_text=True)


def test_user_saved_with_hashed_password(client, tmp_db):
    client.post("/register", data=VALID)

    stored = _scalar(
        tmp_db, "SELECT password_hash FROM users WHERE email = ?", (VALID["email"],)
    )
    assert _user_count(tmp_db) == 2
    assert stored != VALID["password"]
    assert check_password_hash(stored, VALID["password"])


def test_name_and_email_are_normalised(client, tmp_db):
    client.post(
        "/register",
        data={**VALID, "name": "  New User  ", "email": "  New.User@Example.com "},
    )

    name = _scalar(
        tmp_db, "SELECT name FROM users WHERE email = ?", ("new.user@example.com",)
    )
    assert name == "New User"


@pytest.mark.parametrize(
    "email", ["demo@spendly.com", "DEMO@Spendly.COM", "  Demo@spendly.com "]
)
def test_duplicate_email_is_rejected(client, tmp_db, email):
    response = client.post("/register", data={**VALID, "email": email})

    assert response.status_code == 400
    assert DUPLICATE in response.get_data(as_text=True)
    assert _user_count(tmp_db) == 1


@pytest.mark.parametrize(
    "field, value",
    [
        ("name", ""),
        ("name", "   "),
        ("email", ""),
        ("email", "noat"),
        ("email", "@x.com"),
        ("email", "a@"),
        ("password", ""),
        ("password", "1234567"),
    ],
)
def test_invalid_input_is_rejected(client, tmp_db, field, value):
    response = client.post("/register", data={**VALID, field: value})

    assert response.status_code == 400
    assert "auth-error" in response.get_data(as_text=True)
    assert _user_count(tmp_db) == 1


def test_form_keeps_name_and_email_but_not_password(client, tmp_db):
    response = client.post(
        "/register", data={**VALID, "name": "Keep Me", "email": "keep-me"}
    )

    body = response.get_data(as_text=True)
    assert 'value="Keep Me"' in body
    assert 'value="keep-me"' in body
    assert VALID["password"] not in body


def test_login_message_only_after_registration(client, tmp_db):
    assert SUCCESS not in client.get("/login").get_data(as_text=True)
    assert SUCCESS in client.get("/login?registered=1").get_data(as_text=True)


def test_create_user_returns_id_then_none_for_duplicate(tmp_db):
    tmp_db.init_db()

    assert isinstance(tmp_db.create_user("A", "a@example.com", "password1"), int)
    assert tmp_db.create_user("B", "a@example.com", "password2") is None


@pytest.mark.parametrize("password", ["12345678", "  pass1234  "])
def test_password_is_accepted_and_hashed_untrimmed(client, tmp_db, password):
    response = client.post(
        "/register",
        data={**VALID, "password": password, "confirm_password": password},
    )

    stored = _scalar(
        tmp_db, "SELECT password_hash FROM users WHERE email = ?", (VALID["email"],)
    )
    assert response.status_code == 302
    assert check_password_hash(stored, password)


@pytest.mark.parametrize("confirm", ["", "s3cret-pasz", "s3cret-pass ", "S3CRET-PASS"])
def test_mismatched_confirmation_is_rejected(client, tmp_db, confirm):
    response = client.post("/register", data={**VALID, "confirm_password": confirm})

    assert response.status_code == 400
    assert "Passwords do not match." in response.get_data(as_text=True)
    assert _user_count(tmp_db) == 1

# Spec: Registration

## Overview
Visitors can already open `/register` and see the sign-up form, but submitting it
does nothing: the route accepts only `GET`. This step makes the form work by
validating the input, storing a new user with a hashed password in the existing
`users` table, and sending the person to the sign-in page. It is the first step
that writes user data from the browser, and login, profile and expense features
all depend on real accounts existing.

## Depends on
- Step 1: Database setup (`users` table, `get_db()`, `init_db()`, `seed_db()`)

## Routes
No new paths. One existing route is extended:
- `GET /register` — show the registration form — public (already implemented)
- `POST /register` — validate the form and create the account — public

Outcomes of `POST /register`:
- Success: redirect (302) to `url_for("login", registered=1)`
- Invalid input or duplicate email: re-render `register.html` with an error
  message and status 400

The user is **not** signed in automatically. Sessions are out of scope for this step.

## Database changes
No database changes. The `users` table in `database/db.py` already has `name`,
`email` (`UNIQUE`), `password_hash` and `created_at`.

One new helper is needed in `database/db.py`:
- `create_user(name, email, password)` — hashes the password, inserts the row and
  returns the new user's `id`, or `None` if the email is already registered
  (catch `sqlite3.IntegrityError`). The connection is always closed.

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html` — replace `action="/register"` with
    `url_for('register')`; add a "Confirm password" field (`confirm_password`)
    below the password; keep the submitted name and email in the fields after
    an error (never the password); add `minlength="8"` to the password input
  - `templates/login.html` — show "Account created. Please sign in." when the
    `registered` query parameter is present; replace `action="/login"` with
    `url_for('login')`

## Files to change
- `app.py`
- `database/db.py`
- `templates/register.html`
- `templates/login.html`
- `static/css/style.css` — add an `.auth-success` style next to `.auth-error`

## Files to create
- `tests/test_registration.py`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug, using `method="pbkdf2:sha256"` as `seed_db()` does
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- DB logic stays in `database/db.py`; the route only reads the form, validates,
  calls `create_user()` and renders or redirects
- Use `url_for()` for every internal link and form action
- Validate on the server, without relying on HTML attributes:
  - Trim `name` and `email`; lowercase `email` before saving
  - All four fields are required
  - `confirm_password` must match `password` exactly
  - `email` must contain `@` with text on both sides
  - `password` must be at least 8 characters (do not trim it)
- Show validation errors on the form itself; do not use `abort()` for them and do
  not return bare strings
- Do not implement `POST /login`, `/logout` or any session handling

## Definition of done
- [ ] `GET /register` still returns 200 and shows the form
- [ ] Submitting a valid name, email and 8+ character password lands on
      `/login` with the "Account created" message
- [ ] The new row is in `users`, and `password_hash` is not the plain password
- [ ] `"  New.User@Example.com "` is saved as `new.user@example.com`
- [ ] Registering `demo@spendly.com` (in any letter case) shows a duplicate-email
      error and adds no row
- [ ] An empty or whitespace-only name, an invalid email, or a 7-character
      password each shows an error and adds no row
- [ ] A confirmation that differs from the password shows "Passwords do not match."
      and adds no row
- [ ] After an error, name and email stay filled in and both password fields are
      empty
- [ ] Visiting `/login` without `?registered=1` shows no success message
- [ ] `pytest` passes, including the new tests in `tests/test_registration.py`,
      which use the `client` and `tmp_db` fixtures

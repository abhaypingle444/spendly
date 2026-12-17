# Spec: Login and Logout

## Overview
People can create an account (Step 2), but the sign-in form at `/login` submits
to a route that accepts only `GET`, and `/logout` is still a stub. This step
checks the submitted credentials against the `users` table, remembers the person
in a Flask session, and lets them sign out again. It comes before the profile and
expense steps because those need to know who is making the request.

## Depends on
- Step 1: Database setup (`users` table, `get_db()`, `init_db()`, `seed_db()`)
- Step 2: Registration (`create_user()`, the `?registered=1` success message)

## Routes
No new paths. Two existing routes are changed:
- `GET /login` — show the sign-in form — public (already implemented)
- `POST /login` — check the credentials and start a session — public
- `GET /logout` — end the session and redirect to the landing page — public
  (safe to visit when not signed in; replaces the stub)

Outcomes of `POST /login`:
- Success: redirect (302) to `url_for("landing")`. `/profile` is still a stub, so
  it is not the destination yet
- Missing email or password: re-render `login.html` with an error, status 400
- Unknown email or wrong password: re-render `login.html` with
  "Invalid email or password.", status 401

A signed-in user who requests `/login` or `/register` (`GET` or `POST`) is
redirected to `url_for("landing")`.

## Database changes
No database changes. The `users` table in `database/db.py` already has `email`
(`UNIQUE`) and `password_hash`.

One new helper is needed in `database/db.py`:
- `get_user_by_email(email)` — returns the user's row (`id`, `name`, `email`,
  `password_hash`), or `None` if there is no match. The connection is always
  closed.

## Templates
- **Create:** none
- **Modify:**
  - `templates/base.html` — when `session.get("user_id")` is set, the navbar shows
    the user's name and a "Sign out" link (`url_for('logout')`) instead of
    "Sign in" and "Get started"
  - `templates/login.html` — keep the submitted email in the field after an error
    (never the password)

## Files to change
- `app.py`
- `database/db.py`
- `templates/base.html`
- `templates/login.html`
- `static/css/style.css` — style the signed-in navbar. The existing mobile rule
  hides every `.nav-links a:not(.nav-cta)`, so "Sign out" must stay visible on
  narrow screens

## Files to create
- `tests/test_login_logout.py`

## New dependencies
No new dependencies. `session` is part of Flask and `check_password_hash` is part
of werkzeug.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug; verify them with `check_password_hash`
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- DB logic stays in `database/db.py`
- Use `url_for()` for every internal link, form action and redirect
- Set `app.secret_key` from the `SECRET_KEY` environment variable, with a clearly
  named development-only fallback so `python app.py` and `pytest` work without
  setup
- On success, call `session.clear()` first, then store only `user_id` and
  `user_name`. Never put the password or its hash in the session
- On logout, call `session.clear()`
- Trim and lowercase `email` before the lookup, as registration does. Do not trim
  `password`
- Do not apply the 8-character minimum at login: the seeded demo password
  (`demo123`) is shorter
- Use the same error message and status for an unknown email and a wrong
  password, so the form does not reveal which accounts exist
- Show errors on the form itself; do not use `abort()` for them and do not return
  bare strings
- Do not implement `/profile` or any expense route, and do not add route
  protection yet

## Definition of done
- [ ] `GET /login` returns 200 and shows the form when signed out
- [ ] Signing in with `demo@spendly.com` / `demo123` lands on the landing page,
      and the navbar shows "Demo User" and "Sign out"
- [ ] `"  DEMO@Spendly.com "` with the correct password also signs in
- [ ] A newly registered account can sign in with its password
- [ ] A wrong password and an unknown email both show "Invalid email or password."
      and do not sign in
- [ ] An empty email or password shows an error and does not sign in
- [ ] After an error, the email stays filled in and the password field is empty
- [ ] The signed-in state survives navigating to `/terms` and `/privacy`
- [ ] Visiting `/login` or `/register` while signed in redirects to the landing
      page
- [ ] Clicking "Sign out" lands on the landing page with "Sign in" and
      "Get started" back in the navbar
- [ ] Visiting `/logout` while signed out redirects without an error
- [ ] "Sign out" is visible on a narrow (mobile-width) screen
- [ ] `pytest` passes, including the new tests in `tests/test_login_logout.py`
- [ ] registration and login page should not access when you are logged in 
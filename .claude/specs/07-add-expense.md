# Spec: Add Expense

## Overview
Step 7 turns the `/expenses/add` stub into a working feature. A logged-in user
sees a form (amount, category, date, optional description), submits it, and the
expense is saved to the `expenses` table for that user. On success they are
redirected to `/profile`, where the new expense appears in the transaction list,
summary stats and category breakdown built in Steps 4–6. This is the first write
path for expenses and the foundation for edit/delete in Steps 8–9.

## Depends on
- Step 1: Database setup (`expenses` table exists)
- Step 3: Login/logout (`session["user_id"]` identifies the user)
- Step 5: Profile backend (new expenses must show up in profile data)

## Routes
- `GET /expenses/add` — render the add-expense form (date defaults to today) — logged-in
- `POST /expenses/add` — validate and save the expense, redirect to `/profile` — logged-in

Unauthenticated requests to either method redirect to `/login`.
The existing route name `add_expense` is kept so `url_for("add_expense")` works.

## Database changes
No schema changes. The existing `expenses` table
(`id, user_id, amount REAL, category TEXT, date TEXT, description TEXT, created_at`)
is sufficient.

New helper in `database/db.py` (schema/writes live there per CLAUDE.md):
- `create_expense(user_id, amount, category, date, description)` — parameterised
  INSERT; returns the new expense id.

## Templates
- **Create:** `templates/add_expense.html` — extends `base.html`; form with
  amount (`type="number" step="0.01" min="0.01"`), category `<select>`, date
  (`type="date"`), description (optional text); shows `error` message; re-fills
  submitted values on validation failure; form `action` uses `url_for("add_expense")`;
  a Cancel link back via `url_for("profile")`.
- **Modify:** `templates/profile.html` — add an "Add expense" link/button using
  `url_for("add_expense")` (if no such link exists yet).

## Files to change
- `app.py` — replace the stub with the GET/POST `add_expense` view; import
  `create_expense`; add `EXPENSE_CATEGORIES` constant and a small validation helper
- `database/db.py` — add `create_expense()`
- `templates/profile.html` — add link to the add-expense page

## Files to create
- `templates/add_expense.html`
- `static/css/add_expense.css` — page-specific styles (loaded via a block in the template, no inline `<style>`)

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (no auth changes in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Never hardcode URLs — use `url_for()`
- No DB logic in the route; call `create_expense()` from `database/db.py`
- Categories are a fixed list matching the seed data: Food, Transport, Bills,
  Health, Entertainment, Shopping, Other; reject any value not in the list
- Validation (server-side, on POST):
  - amount must parse as a number, be > 0 and finite; store as float
  - category must be in the allowed list
  - date must be a valid `YYYY-MM-DD` (reuse `_parse_iso_date`)
  - description optional, stripped, max 200 chars; store `None` if empty
- `user_id` always comes from `session`, never from the form
- On validation error return the form with status 400 and an error message,
  preserving entered values; use `abort()` for other HTTP errors
- Display currency with ₹ (INR), never $
- Only `/expenses/add` is implemented; edit and delete stubs stay untouched

## Definition of done
- [ ] Visiting `/expenses/add` logged out redirects to `/login` (GET and POST)
- [ ] Logged in, `/expenses/add` shows the form with today's date prefilled and all 7 categories
- [ ] Submitting valid data redirects to `/profile` and the expense appears in recent transactions with the ₹ symbol
- [ ] Total spent, transaction count and category breakdown on `/profile` reflect the new expense
- [ ] The expense is stored with the logged-in user's id (not visible to other users)
- [ ] Empty/zero/negative/non-numeric amount shows an error, returns 400, and saves nothing
- [ ] Invalid category or malformed date shows an error, returns 400, and saves nothing
- [ ] Description is optional; a blank description saves successfully
- [ ] After a validation error the previously entered values remain in the form
- [ ] No hardcoded URLs or hex colours, and no inline styles in the new template/CSS
- [ ] `/expenses/<id>/edit` and `/expenses/<id>/delete` remain unchanged stubs

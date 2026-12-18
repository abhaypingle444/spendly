# Spec: Edit Expense

## Overview
Step 8 turns the `/expenses/<id>/edit` stub into a working feature. A logged-in user clicks an edit link on a row in the profile transaction list, sees the add-expense form pre-filled with that expense's amount, category, date and description, changes it, and saves. On success they are redirected to `/profile` with a confirmation, where the updated values flow through the transaction list, summary stats and category breakdown. Users can only edit their own expenses. This builds directly on the add-expense form and validation from Step 7 and precedes delete in Step 9.

## Depends on
- Step 1: Database setup (`expenses` table)
- Step 3: Login/logout (`session["user_id"]`)
- Step 5/6: Profile backend and date filter (transaction list is where edit links live)
- Step 7: Add expense (`_validate_expense_form`, `EXPENSE_CATEGORIES`, form styles)

## Routes
- `GET /expenses/<int:id>/edit` — render the form pre-filled with the expense — logged-in (owner only)
- `POST /expenses/<int:id>/edit` — validate and update the expense, redirect to `/profile` — logged-in (owner only)

Unauthenticated requests redirect to `/login`. If the expense does not exist or belongs to another user, `abort(404)` (do not reveal existence). The existing route name `edit_expense` is kept so `url_for("edit_expense", id=...)` works. The route must change from GET-only to `methods=["GET", "POST"]`.

## Database changes
No schema changes.

New helpers:
- `database/queries.py` — `get_expense_by_id(expense_id, user_id)`: read-only, returns `{id, amount, category, date, description}` (date as ISO string, description `""` if null) or `None` if missing or not owned by `user_id`.
- `database/db.py` — `update_expense(expense_id, user_id, amount, category, expense_date, description)`: parameterised `UPDATE ... WHERE id = ? AND user_id = ?`; returns `True` if a row was updated, `False` otherwise.
- `database/queries.py` — `get_recent_transactions` must also return each expense's `id` so the profile template can build edit links.

## Templates
- **Create:** none. Reuse the add form to avoid duplication.
- **Modify:**
  - `templates/add_expense.html` — accept form action, heading, subtitle and submit label from the route (e.g. `form_action`, `page_title`, `submit_label`) so one template serves add and edit; Cancel still links via `url_for("profile")`. Defaults keep the add page unchanged.
  - `templates/profile.html` — add an "Edit" link per transaction row (new actions column or cell) using `url_for("edit_expense", id=t.id)`. Update the empty-row `colspan` to match.

## Files to change
- `app.py` — implement `edit_expense` (GET + POST); import `update_expense` and `get_expense_by_id`
- `database/db.py` — add `update_expense`
- `database/queries.py` — add `get_expense_by_id`; include `id` in `get_recent_transactions`
- `templates/add_expense.html`
- `templates/profile.html`
- `static/css/profile.css` — style the edit link (CSS variables only)
- `CLAUDE.md` — mark `GET/POST /expenses/<id>/edit` as implemented (Step 8)

## Files to create
- `.claude/specs/08-edit-expense.md` (this file)
- `tests/test_edit_expense.py` (written during the test step)

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never f-strings in SQL
- Passwords hashed with werkzeug (no password changes in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Reuse `_validate_expense_form`; do not duplicate validation
- DB logic stays in `database/db.py` / `database/queries.py`, never inline in the route
- Ownership is enforced in SQL (`AND user_id = ?`), not only in the route
- Use `abort(404)` for missing/unowned expenses, not a raw string
- Every link uses `url_for()`; do not touch the delete stub (Step 9)
- Amounts display in ₹ (INR)
- Flash "Expense updated." (category `success`) on save
- Do not change the port (5001)

## Definition of done
- [ ] Logged out, visiting `/expenses/1/edit` redirects to `/login`
- [ ] Each profile transaction row has an Edit link going to `/expenses/<id>/edit`
- [ ] The edit page shows the form pre-filled with that expense's amount, category, date and description, with heading and button text saying "Edit"/"Update" rather than "Add"
- [ ] Changing fields and saving redirects to `/profile` with an "Expense updated." message, and the list, total, and category breakdown reflect the change
- [ ] Clearing the description saves successfully and shows an empty description
- [ ] Invalid input (empty/negative amount, bad category, bad date, description over 200 chars) re-renders the form with an error, status 400, and the submitted values kept
- [ ] Editing a non-existent id returns 404
- [ ] Logged in as user A, GET and POST to user B's expense id return 404 and B's data is unchanged
- [ ] Cancel returns to `/profile` without saving
- [ ] The add-expense page at `/expenses/add` still works unchanged
- [ ] `/expenses/<id>/delete` is still a stub
- [ ] `pytest` passes

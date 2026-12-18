# Spec: Delete Expense

## Overview
Step 9 turns the `/expenses/<id>/delete` stub into a working feature. A logged-in user clicks a Delete control on a row in the profile transaction list, confirms, and the expense is permanently removed. They are redirected to `/profile` with a confirmation, where the transaction list, summary stats and category breakdown no longer include it. Users can only delete their own expenses. Because deletion changes data, the route is POST-only (a GET link could be triggered by prefetchers or cross-site images). This completes the add / edit / delete expense roadmap.

## Depends on
- Step 1: Database setup (`expenses` table)
- Step 3: Login/logout (`session["user_id"]`)
- Step 5/6: Profile backend and date filter (transaction list is where delete controls live)
- Step 8: Edit expense (row actions cell, `id` returned by `get_recent_transactions`, `get_expense_by_id`)

## Routes
- `POST /expenses/<int:id>/delete` — delete the expense, flash confirmation, redirect to `/profile` — logged-in (owner only)

Unauthenticated requests redirect to `/login`. If the expense does not exist or belongs to another user, `abort(404)` (do not reveal existence). The existing route name `delete_expense` is kept so `url_for("delete_expense", id=...)` works. The route changes from the GET-only stub to `methods=["POST"]`; a GET returns 405 automatically.

## Database changes
No schema changes.

New helper:
- `database/db.py` — `delete_expense(expense_id, user_id)`: parameterised `DELETE FROM expenses WHERE id = ? AND user_id = ?`; returns `True` if a row was deleted, `False` otherwise.

## Templates
- **Create:** none.
- **Modify:**
  - `templates/profile.html` — in the actions cell next to Edit, add a small `<form method="post" action="{{ url_for('delete_expense', id=t.id) }}">` with a Delete button. Include a confirmation prompt via a `data-confirm` attribute handled by `main.js` (no inline JS handlers).

## Files to change
- `app.py` — implement `delete_expense` (POST only); import `delete_expense` helper from `database.db` (alias, e.g. `delete_expense as remove_expense`, to avoid clashing with the route function name)
- `database/db.py` — add `delete_expense`
- `templates/profile.html`
- `static/js/main.js` — vanilla JS: on submit of forms with `data-confirm`, call `window.confirm` and cancel the submit if declined
- `static/css/profile.css` — style the delete button to match the Edit link (CSS variables only, `--danger` for emphasis)
- `CLAUDE.md` — mark `POST /expenses/<id>/delete` as implemented (Step 9)

## Files to create
- `.claude/specs/09-delete-expense.md` (this file)
- `tests/test_delete_expense.py` (written during the test step)

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never f-strings in SQL
- Passwords hashed with werkzeug (no password changes in this step)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- DB logic stays in `database/db.py`, never inline in the route
- Ownership is enforced in SQL (`AND user_id = ?`), not only in the route
- Use `abort(404)` for missing/unowned expenses, not a raw string
- Deletion must be POST only — never delete on GET
- Every link and form action uses `url_for()`; no hardcoded URLs
- Vanilla JS only; no inline `onclick`/`onsubmit` handlers
- Flash "Expense deleted." (category `success`) on success
- Amounts display in ₹ (INR)
- Do not change the port (5001)

## Definition of done
- [ ] Logged out, a POST to `/expenses/1/delete` redirects to `/login` and deletes nothing
- [ ] Each profile transaction row has a Delete button next to Edit
- [ ] Clicking Delete shows a confirmation prompt; cancelling leaves the expense in place
- [ ] Confirming redirects to `/profile` with an "Expense deleted." message, and the list, total and category breakdown no longer include the expense
- [ ] Deleting a non-existent id returns 404
- [ ] Logged in as user A, a POST to user B's expense id returns 404 and B's expense still exists
- [ ] A GET to `/expenses/<id>/delete` returns 405 and deletes nothing
- [ ] Deleting the last expense in a date-filtered view shows the empty-state row correctly
- [ ] Add and edit expense pages still work unchanged
- [ ] `pytest` passes

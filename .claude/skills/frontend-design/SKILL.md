---
name: profile-design
description: Build the Spendly profile page (Step 4, design only, sample data) in the Flask app. Use for "create/design the profile page", "build Step 4", "make the Spendly profile UI" or /profile-design, and for restyling that page. Not for login, registration, or adding, editing or deleting expenses.
---

# Spendly profile page (Step 4, design)

Replace the stub `GET /profile` with a real page, built from hardcoded sample data. The result is working code in the user's project, not a mockup or a document. A later step swaps the sample data for queries, so keep the template ignorant of where its data comes from.

## 1. Look before editing

Find the project: the folder whose `app.py` defines `/profile` and `/expenses/add`. If it isn't reachable, ask for the folder; don't build a stand-in.

Read `CLAUDE.md`, `app.py`, `templates/base.html`, `static/css/style.css` and `tests/conftest.py`. Follow `CLAUDE.md`, including its subagent policy where subagents are available. The files win if they differ from what this skill says about them. Two known cases: `CLAUDE.md` still calls `/logout` a stub and `db.py` empty, and both are out of date.

Run `git status` and `pytest` first, so that existing changes and failures aren't confused with yours. Leave the user's uncommitted work alone.

If `templates/profile.html` already exists, improve it in place instead of starting again. If the route already reads the database, say so before touching the route: putting sample data back would undo later work.

## 2. Files

| File | Change |
|---|---|
| `app.py` | the `profile()` route only |
| `templates/base.html` | the signed-in name becomes a link |
| `static/css/style.css` | small navbar fix (section 5) |
| `templates/profile.html` | new |
| `static/css/profile.css` | new |
| `tests/test_profile.py` | new |

Leave `database/db.py`, `requirements.txt`, the schema and the expense stubs alone. Add no pip packages and no JS framework; this page needs no JavaScript. Leave the login redirect alone too: it goes to the landing page and existing tests check that.

## 3. Route

Move `profile()` out of the placeholder section, up beside the other implemented routes. Routes live only in `app.py`, with no blueprints.

- Signed out (`not session.get("user_id")`): `redirect(url_for("login"))`.
- Signed in: render `profile.html` with `user`, `stats`, `transactions` and `categories`.

Pass raw numbers and let the template format them. Put a short comment on the sample data saying it is temporary. Use this set, which matches the seeded demo expenses and adds up:

- User: Demo User, demo@spendly.com, initials DU, member since 1 November 2026
- Stats: total 7849.50, 8 transactions, top category Bills
- Transactions, newest first, all November 2026:

| Date | Description | Category | Amount |
|---|---|---|---|
| 22 | Gift | Other | 600.00 |
| 18 | Dinner with friends | Food | 320.50 |
| 14 | New shoes | Shopping | 1500.00 |
| 11 | Streaming subscription | Entertainment | 899.00 |
| 8 | Pharmacy | Health | 380.00 |
| 5 | Monthly metro pass | Transport | 1200.00 |
| 3 | Groceries | Food | 450.00 |
| 1 | Electricity bill | Bills | 2500.00 |

- Categories, largest first: Bills 2500.00 (32%), Shopping 1500.00 (19%), Transport 1200.00 (15%), Entertainment 899.00 (11%), Food 770.50 (10%), Other 600.00 (8%), Health 380.00 (5%)

If you change any figure, recalculate the rest. People notice a total that doesn't match its rows.

## 4. Template and styles

`profile.html` extends `base.html`, sets the title and links `css/profile.css` with `url_for` in the `head` block. Use `url_for()` for every internal link. Order: user card, three stat cards in a row, then recent transactions and spending by category.

- **Structure:** one `h1` (the user's name), an `h2` per section, and a real `<table>` with `<th scope="col">` for transactions.
- **Amounts:** `{{ "₹{:,.2f}".format(amount) }}` gives `₹2,500.00`. Right-align them with `font-variant-numeric: tabular-nums`. Never show dollars.
- **Bars:** a bar's width comes from data, which usually means `style="width: …"`, and neither style attributes nor `<style>` tags are allowed. Use `<progress value="32" max="100">` with an `aria-label`, and show the percentage as text too. Style it with `appearance: none`, `::-webkit-progress-bar`, `::-webkit-progress-value` and `::-moz-progress-bar`. Keep the WebKit and Firefox selectors in separate rules, because a browser drops a whole rule when it doesn't know one selector in it.
- **Look:** match the existing cards: `--paper-card` background, 1px `--border`, `--radius-md`, about 2rem padding, `--max-width` container. Use `--font-display` for the name, headings and stat values, and `--font-body` elsewhere. `--accent` leads; `--accent-2` is for small touches.
- **Colours:** variables only, with no hex, `rgb()` or named colours. Some of `style.css` hardcodes hex (the landing hero); don't copy from there. `--ink-faint` is too pale for text people need to read, so use `--ink-muted`.
- **Class names:** prefix them with `profile-` so they can't collide with `style.css`.
- **Phones:** every card in one column at narrow widths. At 360px the page must not scroll sideways, and all four transaction fields must stay visible. Four columns don't fit, so make each `<tr>` a two-line grid: description and amount on top, date and category below. Hide the header row visually, but keep it in the markup. Long names and emails wrap (`overflow-wrap: anywhere`; grid and flex children need `min-width: 0`).

## 5. Navbar link

Turn the `<span class="nav-user">` into `<a href="{{ url_for('profile') }}" class="nav-user">`. Two rules in `style.css` then break it, and the fix belongs there because the navbar is on every page:

- The 600px media query hides `.nav-links a:not(.nav-cta):not(.nav-signout)`, so the name would disappear on phones. Append `:not(.nav-user)` at the **end** of that selector; an existing test checks for the original text.
- `.nav-links a` outranks `.nav-user` on colour. Use `.nav-links a.nav-user` so the name keeps `--ink`, and add a hover colour so it looks clickable.

## 6. Tests

Write `tests/test_profile.py` with the existing `client` fixture, signing in through `session_transaction()` or the demo login. Cover:

- signed out redirects to `/login`; signed in returns 200
- user details, stats, every transaction and every category appear
- amounts use `₹` and no `$` appears
- the sample figures agree: amounts sum to the total, categories sum to the total, and the count matches
- the navbar name links to `/profile`, and the mobile rule doesn't hide it
- `profile.html` has no `style=` or `<style`, and `profile.css` has no hex colours
- the expense stubs still return their placeholder text

Run the whole suite, not only the new file. Fix the code when a test fails; don't loosen existing tests.

## 7. Look at it

Passing tests say nothing about layout. If a browser is available, start the app, sign in as `demo@spendly.com` / `demo123` and check `/profile` at about 1280px and 360px wide. Compare it with the sign-in page for style. Stop the server you started. With no browser, say that the layout hasn't been checked visually.

## 8. Report

Keep it short:

1. Files changed, one line each. Mention the `style.css` edit and why it was needed.
2. The pytest result, as actually run.
3. How to view it: `python app.py`, sign in as `demo@spendly.com` / `demo123`, click the name in the navbar or open http://localhost:5001/profile.
4. That the page shows the same sample person and figures to every signed-in user until it is connected to the database.

Commit only if asked.
# Spec: Profile Design

## Overview
People can register and sign in, but `GET /profile` is still a stub. This step
builds the profile page's layout and styling: who is signed in, how much they
have spent, their recent transactions and their spending by category. It uses
hardcoded sample data so the design can be settled first. A later step replaces
that data with database queries, so the template must not depend on where the
data comes from.

## Depends on
- Step 1: Database setup
- Step 2: Registration
- Step 3: Login and logout (`session["user_id"]`, the signed-in navbar)

## Routes
No new paths. One stub is replaced:
- `GET /profile` — show the profile page — logged-in. A signed-out visitor is
  redirected (302) to `url_for("login")`

## Database changes
No database changes. The route does not query the database in this step.

## Templates
- **Create:** `templates/profile.html`, containing in order:
  1. User card: initials avatar, name, email, "member since" date
  2. Three stat cards: total spent, number of transactions, top category
  3. Recent transactions table: date, description, category, amount
  4. Spending by category: amount, percentage and a bar for each
- **Modify:** `templates/base.html` — the signed-in user's name in the navbar
  links to `url_for('profile')`

## Sample data
The route passes `user`, `stats`, `transactions` and `categories`, with amounts
as raw numbers.

- User: Demo User, demo@spendly.com, initials DU, member since 1 November 2026
- Stats: total 7849.50, 8 transactions, top category Bills

Transactions, newest first, all in November 2026:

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

Categories, largest first:

| Category | Amount | Share |
|---|---|---|
| Bills | 2500.00 | 32% |
| Shopping | 1500.00 | 19% |
| Transport | 1200.00 | 15% |
| Entertainment | 899.00 | 11% |
| Food | 770.50 | 10% |
| Other | 600.00 | 8% |
| Health | 380.00 | 5% |

## Files to change
- `app.py` — the `profile()` route only, moved out of the placeholder section
- `templates/base.html`
- `static/css/style.css` — navbar fix, so the name link stays visible on phones
  and keeps its colour

## Files to create
- `templates/profile.html`
- `static/css/profile.css`
- `tests/test_profile.py`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values, `rgb()` or named colours
- All templates extend `base.html`
- Routes stay in `app.py`; do not change `database/db.py`
- Use `url_for()` for every internal link and redirect
- Page styles go in `static/css/profile.css`, loaded in the `head` block; no
  `<style>` tags or `style` attributes
- Draw category bars with `<progress value="…" max="100">` and an `aria-label`,
  keeping the WebKit and Firefox selectors in separate CSS rules
- Show amounts in rupees as `₹2,500.00`, never dollars
- Prefix new class names with `profile-`
- One `h1` (the user's name), an `h2` per section, and a real `<table>` with
  `<th scope="col">`
- At narrow widths, cards stack in one column and each transaction row becomes
  two lines, with the header row hidden visually but kept in the markup
- In the `style.css` mobile rule, add `:not(.nav-user)` at the end of the
  existing selector (a test checks the original text); use
  `.nav-links a.nav-user` for the colour
- No JavaScript is needed
- Do not implement any expense route or change the login redirect

## Definition of done
- [ ] Visiting `/profile` while signed out redirects to `/login`
- [ ] Signed in as `demo@spendly.com` / `demo123`, `/profile` shows the user
      card, three stat cards, all 8 transactions and all 7 categories
- [ ] The total (₹7,849.50) equals the sum of the transactions and of the
      categories
- [ ] All amounts show `₹`, and no `$` appears
- [ ] Clicking the name in the navbar opens `/profile`, including on a phone
- [ ] At 360px wide the page does not scroll sideways and all four transaction
      fields are visible
- [ ] The page matches the fonts, colours and cards of the rest of Spendly
- [ ] The expense routes still return their placeholder text
- [ ] `pytest` passes, including the new tests in `tests/test_profile.py`

# Spec 01: Database Setup

| Field      | Value                                                |
|------------|------------------------------------------------------|
| Step       | 1 (first step of the build)                          |
| Target     | `database/db.py` (replace the stub)                  |
| Depends on | Nothing                                              |
| Routes     | None added; existing placeholder routes unchanged    |

---

## 1. Overview

Replace the stub in `database/db.py` with a working SQLite implementation. This step establishes the data layer that all later features depend on: authentication, profile, and expense tracking.

---

## 2. Database File

| Property | Value                                                      |
|----------|------------------------------------------------------------|
| Filename | `expense_tracker.db` (`spendly.db` is also acceptable)     |
| Location | Project root                                               |

---

## 3. Database Schema

### 3.1 `users`

| Column          | Type    | Constraints                              |
|-----------------|---------|------------------------------------------|
| `id`            | INTEGER | Primary key, autoincrement               |
| `name`          | TEXT    | Not null                                 |
| `email`         | TEXT    | Unique, not null                         |
| `password_hash` | TEXT    | Not null                                 |
| `created_at`    | TEXT    | Default `datetime('now')`                |

### 3.2 `expenses`

| Column        | Type    | Constraints                                        |
|---------------|---------|----------------------------------------------------|
| `id`          | INTEGER | Primary key, autoincrement                         |
| `user_id`     | INTEGER | Foreign key → `users.id`, not null                 |
| `amount`      | REAL    | Not null                                           |
| `category`    | TEXT    | Not null (see Section 7 for allowed values)        |
| `date`        | TEXT    | Not null, format `YYYY-MM-DD`                      |
| `description` | TEXT    | Nullable                                           |
| `created_at`  | TEXT    | Default `datetime('now')`                          |

---

## 4. Functions

| Function    | Required behaviour                                                                                                          |
|-------------|-----------------------------------------------------------------------------------------------------------------------------|
| `get_db()`  | Open a connection to the database file in the project root. Set `row_factory = sqlite3.Row`. Run `PRAGMA foreign_keys = ON`. Return the connection. |
| `init_db()` | Create both tables with `CREATE TABLE IF NOT EXISTS`. Safe to call repeatedly. Leaves the schema ready before app use.       |
| `seed_db()` | If the `users` table already has data, return early. Otherwise insert the demo user and the sample expenses (Section 5).    |

---

## 5. Seed Data

### 5.1 Demo user

| Field    | Value                          |
|----------|--------------------------------|
| Name     | Demo User                      |
| Email    | `demo@spendly.com`             |
| Password | `demo123`, stored as a hash    |

### 5.2 Sample expenses

| Requirement | Value                                       |
|-------------|---------------------------------------------|
| Count       | 8                                           |
| Owner       | Demo user                                   |
| Categories  | Cover multiple categories                   |
| Coverage    | At least one expense per category           |
| Dates       | Spread across the current month             |

---

## 6. App Integration (`app.py`)

| Change   | Detail                                                                   |
|----------|--------------------------------------------------------------------------|
| Imports  | `get_db`, `init_db`, `seed_db`                                           |
| Startup  | Call `init_db()` and `seed_db()` inside `app.app_context()`              |
| Outcome  | Database is ready before any route is used                               |

---

## 7. Categories

Use exactly these values:

| # | Category      |
|---|---------------|
| 1 | Food          |
| 2 | Transport     |
| 3 | Bills         |
| 4 | Health        |
| 5 | Entertainment |
| 6 | Shopping      |
| 7 | Other         |

---

## 8. Dependencies

| Item               | Rule                                          |
|--------------------|-----------------------------------------------|
| New pip packages   | None                                          |
| Standard library   | `sqlite3`                                     |
| Existing package   | `werkzeug.security` (already installed)       |

---

## 9. Implementation Rules

| # | Rule                                                                 |
|---|----------------------------------------------------------------------|
| 1 | No ORMs (no SQLAlchemy)                                              |
| 2 | Parameterized queries only (`?` placeholders)                        |
| 3 | Never use string formatting in SQL                                   |
| 4 | Enable `PRAGMA foreign_keys = ON` on every connection                |
| 5 | Store `amount` as REAL (float), not INTEGER                          |
| 6 | Hash passwords with `generate_password_hash` from `werkzeug.security` |
| 7 | `seed_db()` must prevent duplicate inserts                           |
| 8 | Dates use `YYYY-MM-DD` format consistently                           |

---

## 10. Expected Behaviour

| Function    | Expected result                                                        |
|-------------|------------------------------------------------------------------------|
| `get_db()`  | Returns a working connection with dictionary-like row access and foreign key enforcement enabled |
| `init_db()` | Creates tables safely; does not fail on repeated runs                  |
| `seed_db()` | Inserts demo data only once; no duplicate records across multiple runs |
| Schema      | Enforces a unique email constraint and valid foreign key relationships |

---

## 11. Error Handling

| Scenario                          | Expected outcome                                  |
|-----------------------------------|---------------------------------------------------|
| Duplicate email on insert         | Fails with a UNIQUE constraint error              |
| Expense with invalid `user_id`    | Fails with a foreign key constraint error         |
| Invalid query                     | Raises a clear error for debugging               |

---

## 12. Definition of Done

| Done | Criterion                                                  |
|:----:|------------------------------------------------------------|
| ☐    | Database file is created on app startup                    |
| ☐    | Both tables exist with the correct schema and constraints   |
| ☐    | Demo user exists with a hashed password                    |
| ☐    | 8 sample expenses exist across categories                  |
| ☐    | No duplicate seed data on repeated runs                    |
| ☐    | App starts without errors                                  |
| ☐    | Foreign key enforcement works                              |
| ☐    | All queries use parameterized SQL                          |

---

## 13. Implementation Status

Status of `database/db.py` and `app.py` against this spec, as verified by pytest (13 tests) and an independent review.

| Area                        | Spec requirement                                   | Current state                                              | Status |
|-----------------------------|----------------------------------------------------|------------------------------------------------------------|--------|
| Schema                      | Two tables, as in Section 3                        | Matches; `created_at` uses `datetime('now')`               | Met    |
| `get_db()`                  | Row access by name, FK on                          | Matches                                                    | Met    |
| `init_db()`                 | Idempotent                                         | Matches                                                    | Met    |
| `seed_db()` guard           | Return early if `users` has data                   | Returns early if any user exists                           | Met    |
| Sample expense count        | 8                                                  | 8                                                          | Met    |
| Category coverage           | At least one per category, all 7 categories        | All 7 categories used                                      | Met    |
| Sample dates                | Spread across current month                        | Day offsets 1–22 of the current month, clamped to month length | Met |
| App startup wiring          | `app.py` imports and calls `init_db()`, `seed_db()` | Called inside `app.app_context()` at import                | Met    |
| Password hashing            | `generate_password_hash`                           | Uses it with explicit `pbkdf2:sha256` (Python 3.9 lacks scrypt) | Met |

"""Print the Spendly database in readable tables.

Usage:
    python show_db.py

Read-only: it opens expense_tracker.db, shows each table's columns and rows,
and changes nothing. Standard library only.
"""

from database.db import DB_PATH, get_db

# Fixed queries only: table names are never built from input.
TABLES = {
    "users": {
        "schema": "SELECT name, type, \"notnull\", dflt_value, pk FROM pragma_table_info('users')",
        "unique": "SELECT ii.name FROM pragma_index_list('users') AS il "
                  "JOIN pragma_index_info(il.name) AS ii WHERE il.\"unique\" = 1",
        "fks": "SELECT \"from\", \"table\", \"to\" FROM pragma_foreign_key_list('users')",
        "rows": "SELECT id, name, email, password_hash, created_at FROM users ORDER BY id",
    },
    "expenses": {
        "schema": "SELECT name, type, \"notnull\", dflt_value, pk FROM pragma_table_info('expenses')",
        "unique": "SELECT ii.name FROM pragma_index_list('expenses') AS il "
                  "JOIN pragma_index_info(il.name) AS ii WHERE il.\"unique\" = 1",
        "fks": "SELECT \"from\", \"table\", \"to\" FROM pragma_foreign_key_list('expenses')",
        "rows": "SELECT id, user_id, amount, category, date, description, created_at "
                "FROM expenses ORDER BY date, id",
    },
}


def _shorten(value, width=24):
    text = "" if value is None else str(value)
    return text if len(text) <= width else text[: width - 1] + "…"


def _print_box(headers, rows):
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def line(left, mid, right):
        return left + mid.join("─" * (w + 2) for w in widths) + right

    def render(cells):
        return "│" + "│".join(f" {c.ljust(w)} " for c, w in zip(cells, widths)) + "│"

    print(line("┌", "┬", "┐"))
    print(render(headers))
    print(line("├", "┼", "┤"))
    for row in rows:
        print(render(row))
    print(line("└", "┴", "┘"))


def _schema_rows(conn, queries):
    unique_cols = {row[0] for row in conn.execute(queries["unique"])}
    fks = {row[0]: f"→ {row[1]}.{row[2]}" for row in conn.execute(queries["fks"])}
    rows = []
    for col in conn.execute(queries["schema"]):
        flags = []
        if col["pk"]:
            flags.append("PRIMARY KEY")
        if col["notnull"]:
            flags.append("NOT NULL")
        if col["name"] in unique_cols:
            flags.append("UNIQUE")
        if col["name"] in fks:
            flags.append(f"FOREIGN KEY {fks[col['name']]}")
        if col["dflt_value"] is not None:
            flags.append(f"DEFAULT {col['dflt_value']}")
        rows.append([col["name"], col["type"], ", ".join(flags) or "nullable"])
    return rows


def main():
    print(f"Database: {DB_PATH}\n")
    conn = get_db()
    try:
        for table, queries in TABLES.items():
            data = conn.execute(queries["rows"]).fetchall()
            print(f"═══ {table.upper()} ({len(data)} rows) ═══\n")

            print("Columns:")
            _print_box(["column", "type", "constraints"], _schema_rows(conn, queries))

            print("\nRows:")
            if data:
                headers = list(data[0].keys())
                rows = [[_shorten(v) for v in row] for row in data]
                _print_box(headers, rows)
            else:
                print("(empty)")
            print()

        total = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses").fetchone()[0]
        print(f"Total of all expenses: ₹{total:,.2f}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()

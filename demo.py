#!/usr/bin/env python3
"""
KOSMATE Database Live Demo Runner
Executes 01_ddl.sql, 02_dml_seed.sql, tests integrity constraints (UNIQUE, CHECK, FK),
and runs all 3 complex analytical queries from 03_complex_queries.sql using SQLite 3.
"""

import pathlib
import sqlite3

BASE_DIR = pathlib.Path(__file__).resolve().parent
SQL_DIR = BASE_DIR / "sql"
DB_PATH = BASE_DIR / "kosmate.db"


def print_table(headers, rows):
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            widths[i] = max(widths[i], len(str(val)))
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    fmt = "| " + " | ".join(f"{{:<{w}}}" for w in widths) + " |"
    print(sep)
    print(fmt.format(*[str(h) for h in headers]))
    print(sep)
    for row in rows:
        print(fmt.format(*[str(v) for v in row]))
    print(sep)


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    cur = conn.cursor()

    print("=== 1. EXECUTING DDL (01_ddl.sql) ===")
    ddl_sql = (SQL_DIR / "01_ddl.sql").read_text(encoding="utf-8")
    cur.executescript(ddl_sql)
    tables = [
        r[0]
        for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"
        ).fetchall()
    ]
    print(f"Created {len(tables)} tables: {', '.join(tables)}\n")

    print("=== 2. EXECUTING SEED DML (02_dml_seed.sql) ===")
    dml_sql = (SQL_DIR / "02_dml_seed.sql").read_text(encoding="utf-8")
    cur.executescript(dml_sql)
    counts = [(t, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in tables]
    print_table(["Table Name", "Row Count"], counts)
    print()

    print("=== 3. INTEGRITY CONSTRAINT VERIFICATION TESTS ===")
    constraint_tests = [
        (
            "UNIQUE constraint (duplicate OwnerEmail)",
            "INSERT INTO OWNER VALUES ('OWN99', 'Test Owner', '089999999999', 'budi.santoso@kosharmoni.id')",
        ),
        (
            "CHECK constraint (invalid Rating Score = 7, must be 1..5)",
            "INSERT INTO RATE (RatingID, UserID, PropertyID, Score, ReviewText) VALUES ('RAT99', 'USR07', 'PRO01', 7, 'Invalid score')",
        ),
        (
            "CHECK constraint (EndDate <= StartDate on RENT)",
            "INSERT INTO RENT (RentID, RoomID, UserID, StartDate, EndDate, DepositAmount, MonthlyRate) VALUES ('REN99', 'RM104', 'USR01', '2026-09-01', '2026-08-01', 1500000, 1550000)",
        ),
        (
            "FOREIGN KEY constraint (non-existent OwnerID = 'OWN99')",
            "INSERT INTO PROPERTY (PropertyID, OwnerID, PropertyName, Address, Description) VALUES ('PRO99', 'OWN99', 'Ghost Kos', 'Jl. Unknown', 'Test')",
        ),
    ]
    for label, stmt in constraint_tests:
        try:
            cur.execute(stmt)
            print(f"[FAIL] {label} was unexpectedly allowed!")
        except sqlite3.IntegrityError as exc:
            print(f"[PASS] {label} -> Rejected as expected: {exc}")
    print()

    print("=== 4. COMPLEX ANALYTICAL QUERIES (03_complex_queries.sql) ===")
    raw_queries = (SQL_DIR / "03_complex_queries.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in raw_queries.split(";") if s.strip()]
    titles = [
        "QUERY 1: Property Revenue & Rating Performance Leaderboard (JOIN + CTEs + Aggregates + Window RANK/SUM)",
        "QUERY 2: Room Pricing Benchmark & Facility Quality (JOIN + Scalar Subquery + Partitioned Window AVG/DENSE_RANK)",
        "QUERY 3: Tenant Payment Ledger with Running Cumulative Total (JOIN + CTE + Running Window SUM)",
    ]
    for title, stmt in zip(titles, statements):
        print(f"\n--- {title} ---")
        cur.execute(stmt)
        headers = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
        print_table(headers, rows)

    conn.commit()
    conn.close()
    print(f"\nDemo completed successfully. Database saved to: {DB_PATH}")


if __name__ == "__main__":
    main()

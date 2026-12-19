#!/usr/bin/env python3
"""
KOSMATE — Sistem Manajemen Kost (Kos Harmoni Malang)
PostgreSQL-first backend (auto-creates database & tables if missing, reuses them if existing),
with automatic fallback to local SQLite 3 if no PostgreSQL server is reachable yet.

Run with PostgreSQL:
    DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/kosmate .venv/bin/python web_app.py
Or save DATABASE_URL in .env and run:
    .venv/bin/python web_app.py
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import calendar
import csv
import io
import json
import os
import pathlib
import sqlite3
from urllib.parse import parse_qs, urlparse, urlunparse

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None

BASE_DIR = pathlib.Path(__file__).resolve().parent
SQL_DIR = BASE_DIR / "sql"
WEB_DIR = BASE_DIR / "web"
DB_PATH = BASE_DIR / "kosmate.db"
GRACE_PERIOD_DAYS = 5


def today_date():
    return date.today()


def today_str():
    return today_date().isoformat()


def current_month_str():
    return today_date().replace(day=1).isoformat()


def parse_iso_date(val):
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def add_months(d, months):
    total = (d.year * 12 + (d.month - 1)) + int(months)
    year, month0 = divmod(total, 12)
    month = month0 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(d.day, last_day))


def compute_duration_months(start_val, end_val):
    start = parse_iso_date(start_val)
    end = parse_iso_date(end_val)
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day - start.day >= 15:
        months += 1
    return max(1, min(12, months))


def month_due_date(period_date, start_date, due_day):
    last_day = calendar.monthrange(period_date.year, period_date.month)[1]
    d = date(period_date.year, period_date.month, min(int(due_day), last_day))
    if period_date.year == start_date.year and period_date.month == start_date.month and start_date > d:
        return start_date
    return d


def month_label_id(iso_month):
    names = [
        "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember",
    ]
    y, m = str(iso_month)[:7].split("-")
    return f"{names[int(m)]} {y}"


def overdue_cutoff_str():
    return (today_date() - timedelta(days=GRACE_PERIOD_DAYS)).isoformat()


def annotate_payment_grace(row, t_date=None):
    t_date = t_date or today_date()
    due_d = parse_iso_date(row["DueDate"])
    late_days = max(0, (t_date - due_d).days)
    is_unpaid_pending = row["PaymentStatus"] == "Pending" and not row.get("PaymentDate")
    in_grace = is_unpaid_pending and 0 < late_days <= GRACE_PERIOD_DAYS
    mc = max(1, min(12, int(row.get("MonthsCovered") or 1)))
    p_start = parse_iso_date(row["PaymentPeriod"]).replace(day=1)
    row["MonthsCovered"] = mc
    row["CoverageEnd"] = add_months(p_start, mc - 1).isoformat()[:7]
    row["LateDays"] = late_days if row["PaymentStatus"] != "Paid" else 0
    row["InGrace"] = in_grace
    row["GraceDays"] = GRACE_PERIOD_DAYS
    row["GraceRemaining"] = max(0, GRACE_PERIOD_DAYS - late_days) if in_grace else 0
    row["GraceUntil"] = (due_d + timedelta(days=GRACE_PERIOD_DAYS)).isoformat()
    return row


def covered_months_map(db, rent_id):
    rows = db.fetchall_dicts(
        "SELECT PaymentID, PaymentPeriod, MonthsCovered, PaymentDate, PaymentStatus FROM PAYMENT WHERE RentID = ? ORDER BY PaymentPeriod",
        (rent_id,),
    )
    covered = {}
    for p in rows:
        p_start = parse_iso_date(p["PaymentPeriod"]).replace(day=1)
        mc = max(1, min(12, int(p.get("MonthsCovered") or 1)))
        for i in range(mc):
            covered[add_months(p_start, i)] = p
    return covered


def sync_overdue_statuses(db):
    """Mark unpaid auto-generated bills (PaymentDate IS NULL) past DueDate + GRACE_PERIOD_DAYS as Overdue."""
    cutoff = overdue_cutoff_str()
    if db.is_pg:
        db.execute(
            """
            UPDATE PAYMENT
            SET PaymentStatus = 'Overdue'
            WHERE PaymentStatus = 'Pending' AND PaymentDate IS NULL AND DueDate < CAST(? AS DATE)
            """,
            (cutoff,),
        )
    else:
        db.execute(
            """
            UPDATE PAYMENT
            SET PaymentStatus = 'Overdue'
            WHERE PaymentStatus = 'Pending' AND PaymentDate IS NULL AND DueDate < ?
            """,
            (cutoff,),
        )


def insert_bill_if_missing(db, rent_row, period_date, span=1):
    period_str = period_date.isoformat()
    exists = db.fetchone_dict(
        "SELECT PaymentID FROM PAYMENT WHERE RentID = ? AND PaymentPeriod = ?",
        (rent_row["RentID"], period_str),
    )
    if exists:
        return False
    span = max(1, min(12, int(span or 1)))
    start = parse_iso_date(rent_row["StartDate"])
    due = month_due_date(period_date, start, rent_row["DueDay"])
    status = "Overdue" if due.isoformat() < overdue_cutoff_str() else "Pending"
    pid = next_id(db, "PAYMENT", "PaymentID", "PAY")
    db.execute(
        """
        INSERT INTO PAYMENT (PaymentID, RentID, PaymentPeriod, MonthsCovered, DueDate, PaymentDate, Amount, AddonAmount, AddonNote, PaymentMethod, PaymentStatus)
        VALUES (?, ?, ?, ?, ?, NULL, ?, 0, '-', 'Transfer', ?)
        """,
        (pid, rent_row["RentID"], period_str, span, due.isoformat(), float(rent_row["MonthlyRate"]) * span, status),
    )
    return True


def contract_period_dates(rent_row):
    start = parse_iso_date(rent_row["StartDate"])
    end = parse_iso_date(rent_row["EndDate"])
    months = compute_duration_months(start, end)
    first = date(start.year, start.month, 1)
    return [add_months(first, i) for i in range(months)]


def _available_span(periods, idx, bm, blocked):
    span = 0
    while idx + span < len(periods) and span < bm and periods[idx + span] not in blocked:
        span += 1
    return max(1, span)


def generate_bills_for_month(db, year_month):
    """Auto-create unpaid bills for every Active contract with an uncovered bill starting on YYYY-MM."""
    y, m = str(year_month)[:7].split("-")
    target = date(int(y), int(m), 1)
    active_rents = db.fetchall_dicts(
        "SELECT RentID, StartDate, EndDate, BillingMonths, DueDay, MonthlyRate, RentStatus FROM RENT WHERE RentStatus = 'Active'"
    )
    created = 0
    for r in active_rents:
        periods = contract_period_dates(r)
        if target not in periods:
            continue
        covered = set(covered_months_map(db, r["RentID"]).keys())
        bm = max(1, min(12, int(r.get("BillingMonths") or 1)))
        for idx, p in enumerate(periods):
            if p in covered:
                continue
            if p == target:
                span = _available_span(periods, idx, bm, covered)
                if insert_bill_if_missing(db, r, p, span=span):
                    created += 1
                break
    sync_overdue_statuses(db)
    return created


def generate_bills_for_rent_up_to(db, rent_id, max_month_str):
    r = db.fetchone_dict(
        "SELECT RentID, StartDate, EndDate, BillingMonths, DueDay, MonthlyRate, RentStatus FROM RENT WHERE RentID = ?",
        (rent_id,),
    )
    if not r or r["RentStatus"] != "Active":
        return 0
    max_d = parse_iso_date(max_month_str).replace(day=1)
    periods = contract_period_dates(r)
    covered = set(covered_months_map(db, rent_id).keys())
    bm = max(1, min(12, int(r.get("BillingMonths") or 1)))
    created = 0
    for idx, p in enumerate(periods):
        if p in covered:
            continue
        if p == periods[0] or p <= max_d:
            span = _available_span(periods, idx, bm, covered)
            if insert_bill_if_missing(db, r, p, span=span):
                created += 1
                for i in range(span):
                    covered.add(add_months(p, i))
    sync_overdue_statuses(db)
    return created


def sync_unpaid_bills_for_rent(db, rent_id):
    """Update unpaid auto-generated bills (PaymentDate IS NULL) when BillingMonths, EndDate, Rate, or DueDay changes."""
    r = db.fetchone_dict(
        "SELECT RentID, StartDate, EndDate, BillingMonths, DueDay, MonthlyRate, RentStatus FROM RENT WHERE RentID = ?",
        (rent_id,),
    )
    if not r:
        return
    start_d = parse_iso_date(r["StartDate"])
    periods = contract_period_dates(r)
    bm = max(1, min(12, int(r.get("BillingMonths") or 1)))
    rows = db.fetchall_dicts(
        "SELECT PaymentID, PaymentPeriod, MonthsCovered, PaymentDate, PaymentStatus FROM PAYMENT WHERE RentID = ? ORDER BY PaymentPeriod",
        (rent_id,),
    )
    locked = set()
    unpaid = []
    for p in rows:
        p_start = parse_iso_date(p["PaymentPeriod"]).replace(day=1)
        if p["PaymentStatus"] == "Paid" or p.get("PaymentDate"):
            mc = max(1, min(12, int(p.get("MonthsCovered") or 1)))
            for i in range(mc):
                locked.add(add_months(p_start, i))
        else:
            unpaid.append(p)
    cutoff = overdue_cutoff_str()
    claimed = set(locked)
    # Prevent an earlier unpaid bill from swallowing a later unpaid bill's start month
    unpaid_starts = {parse_iso_date(u["PaymentPeriod"]).replace(day=1) for u in unpaid}
    for p in unpaid:
        p_start = parse_iso_date(p["PaymentPeriod"]).replace(day=1)
        if p_start not in periods or p_start in locked:
            continue
        idx = periods.index(p_start)
        other_starts = unpaid_starts - {p_start}
        blocked = claimed | other_starts
        span = _available_span(periods, idx, bm, blocked)
        due = month_due_date(p_start, start_d, r["DueDay"])
        status = "Overdue" if due.isoformat() < cutoff else "Pending"
        db.execute(
            """
            UPDATE PAYMENT
            SET MonthsCovered = ?,
                DueDate = ?,
                Amount = ?,
                PaymentStatus = ?
            WHERE PaymentID = ?
            """,
            (span, due.isoformat(), float(r["MonthlyRate"]) * span, status, p["PaymentID"]),
        )
        for i in range(span):
            claimed.add(add_months(p_start, i))

ALLOWED_TABLES = {
    "OWNER",
    "USERS",
    "FACILITY",
    "PROPERTY",
    "ROOM",
    "ROOM_FACILITY",
    "RENT",
    "PAYMENT",
    "MAINTENANCE_TICKET",
    "EXPENSE",
    "ANNOUNCEMENT",
    "RATE",
}

CONSTRAINT_TESTS = {
    "unique_email": {
        "label": "Email Pemilik Duplikat (UNIQUE)",
        "sql": "INSERT INTO OWNER VALUES ('OWN99', 'Pemilik Duplikat', '089999999999', 'budi.santoso@kosharmoni.id')",
    },
    "check_score": {
        "label": "Skor Ulasan = 7 (CHECK 1-5)",
        "sql": "INSERT INTO RATE (RatingID, UserID, PropertyID, Score, ReviewText) VALUES ('RAT99', 'USR07', 'PRO01', 7, 'Skor tidak valid')",
    },
    "check_dates": {
        "label": "Tanggal Kontrak Terbalik (CHECK)",
        "sql": "INSERT INTO RENT (RentID, RoomID, UserID, StartDate, EndDate, DepositAmount, MonthlyRate) VALUES ('REN99', 'RM104', 'USR01', '2026-09-01', '2026-08-01', 1500000, 1550000)",
    },
    "fk_owner": {
        "label": "Owner Tidak Ada (FOREIGN KEY)",
        "sql": "INSERT INTO PROPERTY (PropertyID, OwnerID, PropertyName, Address, Description) VALUES ('PRO99', 'OWN99', 'Kos Fiktif', 'Jl. Unknown', 'Test')",
    },
    "unique_payment": {
        "label": "Tagihan Bulan Ganda (UNIQUE)",
        "sql": "INSERT INTO PAYMENT (PaymentID, RentID, PaymentPeriod, DueDate, PaymentDate, Amount, PaymentMethod, PaymentStatus) VALUES ('PAY99', 'REN02', '2026-12-01', '2026-12-05', '2026-12-04', 1500000, 'Transfer', 'Paid')",
    },
}

# Maps PostgreSQL lowercased column names back to canonical CamelCase expected by frontend
CANONICAL_NAMES = {
    k.lower(): k
    for k in [
        "OwnerID", "OwnerName", "OwnerNumber", "OwnerEmail",
        "UserID", "UserName", "UserNumber", "UserEmail", "UserNationalID",
        "Province", "City", "AddressDetail", "EmergencyContactName", "EmergencyContactPhone",
        "FacilityID", "FacilityName", "FacilityDescription",
        "PropertyID", "PropertyName", "Address", "Description", "PropertyStatus",
        "RoomID", "RoomNumber", "Floor", "RoomType", "MonthlyPrice", "RoomStatus",
        "Conditions", "Quality",
        "RentID", "StartDate", "EndDate", "BillingCycle", "BillingMonths", "DueDay", "DepositAmount", "MonthlyRate", "RentStatus",
        "PaymentID", "PaymentPeriod", "MonthsCovered", "DueDate", "PaymentDate", "Amount", "AddonAmount", "AddonNote", "PaymentMethod", "PaymentStatus",
        "TicketID", "IssueTitle", "IssueDetail", "TicketStatus", "RepairCost", "ReportedAt", "ResolvedAt",
        "ExpenseID", "ExpenseDate", "Category",
        "AnnouncementID", "TargetFloor", "Title", "Body", "CreatedAt",
        "RatingID", "Score", "ReviewText",
        "TenantName", "TenantPhone", "Facilities", "TotalBill", "OverdueDays", "Reporter",
        "ItemID", "Source",
        "RevenueRank", "CurrentTenant", "GrossRevenue", "NetContribution", "RevenueSharePct",
        "FloorAvgPrice", "FloorPriceRank", "FacilityCount", "AvgFacilityQuality", "PriceSegment", "CumulativePaid",
    ]
}

DB_ENGINE = "sqlite"  # switched to "postgres" when PostgreSQL is reachable
PG_DSN = None


def load_dotenv():
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def json_default(obj):
    if isinstance(obj, Decimal):
        return float(obj) if obj % 1 else int(obj)
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    raise TypeError(f"Not JSON serializable: {type(obj)}")


def normalize_val(val):
    if isinstance(val, Decimal):
        return float(val) if val % 1 else int(val)
    if isinstance(val, (date, datetime)):
        return val.isoformat()
    return val


def normalize_row(row):
    return {CANONICAL_NAMES.get(k.lower(), k): normalize_val(v) for k, v in dict(row).items()}


def integrity_errors():
    errs = [sqlite3.IntegrityError]
    if psycopg is not None:
        errs.append(psycopg.IntegrityError)
    return tuple(errs)


class DBWrapper:
    """Thin unified wrapper so identical application code runs on PostgreSQL and SQLite."""

    def __init__(self, conn, is_pg):
        self.conn = conn
        self.is_pg = is_pg

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self.conn.rollback()
        self.conn.close()

    def _adapt(self, sql):
        return sql.replace("?", "%s") if self.is_pg else sql

    def execute(self, sql, params=()):
        q = self._adapt(sql)
        if self.is_pg:
            cur = self.conn.cursor(row_factory=dict_row)
            cur.execute(q, params)
            return cur
        return self.conn.execute(q, params)

    def fetchone_dict(self, sql, params=()):
        row = self.execute(sql, params).fetchone()
        return normalize_row(row) if row is not None else None

    def fetchall_dicts(self, sql, params=()):
        return [normalize_row(r) for r in self.execute(sql, params).fetchall()]

    def fetch_scalar(self, sql, params=()):
        q = self._adapt(sql)
        if self.is_pg:
            cur = self.conn.cursor()
            cur.execute(q, params)
            row = cur.fetchone()
            return normalize_val(row[0]) if row else None
        row = self.conn.execute(q, params).fetchone()
        return normalize_val(row[0]) if row else None

    def execute_script(self, script_text):
        if self.is_pg:
            with self.conn.cursor() as cur:
                for stmt in script_text.split(";"):
                    s = stmt.strip()
                    if s:
                        cur.execute(s)
        else:
            self.conn.executescript(script_text)

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()


def ensure_pg_database(dsn):
    """Connects to PostgreSQL; if target database doesn't exist yet, creates it automatically."""
    try:
        test_conn = psycopg.connect(dsn, connect_timeout=3)
        test_conn.close()
        return True
    except psycopg.OperationalError as exc:
        err_msg = str(exc).lower()
        if "does not exist" not in err_msg:
            return False
        parsed = urlparse(dsn)
        db_name = parsed.path.lstrip("/") or "kosmate"
        admin_dsn = urlunparse(parsed._replace(path="/postgres"))
        admin_conn = psycopg.connect(admin_dsn, autocommit=True, connect_timeout=3)
        try:
            with admin_conn.cursor() as cur:
                safe_name = db_name.replace('"', '""')
                cur.execute(f'CREATE DATABASE "{safe_name}"')
                print(f"[KOSMATE] PostgreSQL database '{db_name}' tidak ditemukan -> otomatis dibuat!")
        finally:
            admin_conn.close()
        return True


def detect_engine():
    global DB_ENGINE, PG_DSN
    load_dotenv()
    candidate_dsn = os.environ.get("DATABASE_URL") or "postgresql://postgres:postgres@127.0.0.1:5432/kosmate"
    if psycopg is not None:
        try:
            if ensure_pg_database(candidate_dsn):
                DB_ENGINE = "postgres"
                PG_DSN = candidate_dsn
                return
        except Exception as exc:
            if os.environ.get("DATABASE_URL"):
                print(f"[KOSMATE] Gagal konek PostgreSQL ({exc}) -> fallback sementara ke SQLite 3.")
    DB_ENGINE = "sqlite"
    PG_DSN = None


def get_db():
    if DB_ENGINE == "postgres":
        conn = psycopg.connect(PG_DSN)
        return DBWrapper(conn, is_pg=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return DBWrapper(conn, is_pg=False)


def tables_exist(db):
    if db.is_pg:
        cnt = db.fetch_scalar(
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'room'"
        )
        return bool(cnt)
    cnt = db.fetch_scalar("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='ROOM'")
    return bool(cnt)


def ensure_billing_columns(db):
    """Non-destructively add RENT.BillingMonths and PAYMENT.MonthsCovered to existing DBs."""
    changed = False
    if db.is_pg:
        has_bm = db.fetch_scalar(
            "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema='public' AND table_name='rent' AND column_name='billingmonths'"
        )
        if not has_bm:
            db.execute("ALTER TABLE RENT ADD COLUMN BillingMonths INT NOT NULL DEFAULT 1 CHECK (BillingMonths BETWEEN 1 AND 12)")
            changed = True
        has_mc = db.fetch_scalar(
            "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema='public' AND table_name='payment' AND column_name='monthscovered'"
        )
        if not has_mc:
            db.execute("ALTER TABLE PAYMENT ADD COLUMN MonthsCovered INT NOT NULL DEFAULT 1 CHECK (MonthsCovered BETWEEN 1 AND 12)")
            changed = True
    else:
        rent_cols = {r["name"].lower() for r in db.conn.execute("PRAGMA table_info(RENT)").fetchall()}
        if "billingmonths" not in rent_cols:
            db.execute("ALTER TABLE RENT ADD COLUMN BillingMonths INT NOT NULL DEFAULT 1 CHECK (BillingMonths BETWEEN 1 AND 12)")
            changed = True
        pay_cols = {r["name"].lower() for r in db.conn.execute("PRAGMA table_info(PAYMENT)").fetchall()}
        if "monthscovered" not in pay_cols:
            db.execute("ALTER TABLE PAYMENT ADD COLUMN MonthsCovered INT NOT NULL DEFAULT 1 CHECK (MonthsCovered BETWEEN 1 AND 12)")
            changed = True
    if changed:
        db.commit()


def init_db(force_reset=False):
    if DB_ENGINE == "postgres":
        with get_db() as db:
            if force_reset or not tables_exist(db):
                db.execute_script((SQL_DIR / "01_ddl.sql").read_text(encoding="utf-8"))
                db.execute_script((SQL_DIR / "02_dml_seed.sql").read_text(encoding="utf-8"))
                db.commit()
                print("[KOSMATE] PostgreSQL schema (12 tabel) & seed data siap!")
            else:
                ensure_billing_columns(db)
                print("[KOSMATE] Menggunakan database PostgreSQL yang sudah ada.")
        return

    if force_reset and DB_PATH.exists():
        DB_PATH.unlink()
    with get_db() as db:
        if force_reset or not tables_exist(db):
            db.execute_script((SQL_DIR / "01_ddl.sql").read_text(encoding="utf-8"))
            db.execute_script((SQL_DIR / "02_dml_seed.sql").read_text(encoding="utf-8"))
            db.commit()
        else:
            ensure_billing_columns(db)


def next_id(db, table, col, prefix):
    rows = db.fetchall_dicts(f"SELECT {col} FROM {table}")
    key = CANONICAL_NAMES.get(col.lower(), col)
    max_num = 0
    for r in rows:
        val = str(r.get(key, ""))
        digits = "".join(ch for ch in val[len(prefix):] if ch.isdigit())
        if digits:
            max_num = max(max_num, int(digits))
    return f"{prefix}{max_num + 1:02d}"


def load_complex_queries():
    raw = (SQL_DIR / "03_complex_queries.sql").read_text(encoding="utf-8")
    stmts = [s.strip() for s in raw.split(";") if s.strip()]
    meta = [
        {"id": "q1", "title": "Pendapatan Bersih & Porsi per Kamar"},
        {"id": "q2", "title": "Benchmark Harga & Fasilitas per Lantai"},
        {"id": "q3", "title": "Buku Tagihan & Akumulasi Pembayaran"},
    ]
    return [{**m, "sql": stmt} for m, stmt in zip(meta, stmts)]


class KosmateHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[KOSMATE] {self.address_string()} - {fmt % args}")

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False, default=json_default).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        return json.loads(raw)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            html = (WEB_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/dashboard":
            t_str = today_str()
            cur_month = current_month_str()
            with get_db() as db:
                generate_bills_for_month(db, cur_month[:7])
                db.commit()
                kos = db.fetchone_dict(
                    """
                    SELECT p.PropertyID, p.PropertyName, p.Address, o.OwnerName, o.OwnerNumber
                    FROM PROPERTY p JOIN OWNER o ON p.OwnerID = o.OwnerID LIMIT 1
                    """
                )
                room_counts = db.fetchone_dict(
                    """
                    SELECT
                        COUNT(*) AS total,
                        SUM(CASE WHEN RoomStatus = 'Occupied' THEN 1 ELSE 0 END) AS occupied,
                        SUM(CASE WHEN RoomStatus = 'Available' THEN 1 ELSE 0 END) AS available,
                        SUM(CASE WHEN RoomStatus = 'Booked' THEN 1 ELSE 0 END) AS booked,
                        SUM(CASE WHEN RoomStatus = 'Maintenance' THEN 1 ELSE 0 END) AS maintenance
                    FROM ROOM
                    """
                )
                pay_month = db.fetchone_dict(
                    """
                    SELECT
                        COALESCE(SUM(CASE WHEN PaymentStatus = 'Paid' THEN 1 ELSE 0 END), 0) AS paid_count,
                        COALESCE(SUM(CASE WHEN PaymentStatus = 'Pending' THEN 1 ELSE 0 END), 0) AS pending_count,
                        COALESCE(SUM(CASE WHEN PaymentStatus = 'Overdue' THEN 1 ELSE 0 END), 0) AS overdue_count,
                        COALESCE(SUM(CASE WHEN PaymentStatus = 'Paid' THEN Amount + AddonAmount ELSE 0 END), 0) AS collected,
                        COALESCE(SUM(Amount + AddonAmount), 0) AS target
                    FROM PAYMENT
                    WHERE PaymentPeriod = ?
                    """,
                    (cur_month,),
                )
                ticket_counts = db.fetchone_dict(
                    """
                    SELECT
                        COALESCE(SUM(CASE WHEN TicketStatus = 'Menunggu' THEN 1 ELSE 0 END), 0) AS waiting,
                        COALESCE(SUM(CASE WHEN TicketStatus = 'Diproses' THEN 1 ELSE 0 END), 0) AS in_progress,
                        COALESCE(SUM(CASE WHEN TicketStatus = 'Selesai' THEN 1 ELSE 0 END), 0) AS done
                    FROM MAINTENANCE_TICKET
                    """
                )
                overdue_expr = (
                    "GREATEST(0, (CAST(? AS DATE) - pay.DueDate))"
                    if db.is_pg
                    else "MAX(0, CAST(julianday(?) - julianday(pay.DueDate) AS INT))"
                )
                attention_payments = db.fetchall_dicts(
                    f"""
                    SELECT
                        pay.PaymentID, pay.RentID, pay.PaymentPeriod, pay.MonthsCovered, pay.DueDate, pay.PaymentDate,
                        pay.Amount, pay.AddonAmount, pay.AddonNote, pay.PaymentMethod, pay.PaymentStatus,
                        (pay.Amount + pay.AddonAmount) AS TotalBill,
                        {overdue_expr} AS OverdueDays,
                        rm.RoomNumber, u.UserName, u.UserNumber
                    FROM PAYMENT pay
                    JOIN RENT r ON pay.RentID = r.RentID
                    JOIN ROOM rm ON r.RoomID = rm.RoomID
                    JOIN USERS u ON r.UserID = u.UserID
                    WHERE pay.PaymentPeriod = ? AND pay.PaymentStatus IN ('Overdue', 'Pending')
                    ORDER BY CASE pay.PaymentStatus WHEN 'Overdue' THEN 0 ELSE 1 END, rm.RoomNumber
                    """,
                    (t_str, cur_month),
                )
                t_d = parse_iso_date(t_str)
                for row in attention_payments:
                    annotate_payment_grace(row, t_d)
                open_tickets = db.fetchall_dicts(
                    """
                    SELECT t.TicketID, t.RoomID, rm.RoomNumber, t.IssueTitle, t.TicketStatus, t.ReportedAt,
                           COALESCE(u.UserName, 'Pengelola') AS Reporter
                    FROM MAINTENANCE_TICKET t
                    JOIN ROOM rm ON t.RoomID = rm.RoomID
                    LEFT JOIN USERS u ON t.UserID = u.UserID
                    WHERE t.TicketStatus != 'Selesai'
                    ORDER BY t.ReportedAt DESC
                    """
                )
            self.send_json(
                {
                    "engine": DB_ENGINE,
                    "today": t_str,
                    "grace_days": GRACE_PERIOD_DAYS,
                    "month_label": month_label_id(cur_month),
                    "kos": kos,
                    "rooms": room_counts,
                    "billing": pay_month,
                    "tickets": ticket_counts,
                    "attention_payments": attention_payments,
                    "open_tickets": open_tickets,
                }
            )
            return

        if path == "/api/rooms":
            with get_db() as db:
                agg_fac = (
                    "STRING_AGG(f.FacilityName, ', ' ORDER BY f.FacilityID)"
                    if db.is_pg
                    else "GROUP_CONCAT(f.FacilityName, ', ')"
                )
                rows = db.fetchall_dicts(
                    f"""
                    SELECT
                        rm.RoomID, rm.RoomNumber, rm.Floor, rm.RoomType,
                        rm.MonthlyPrice, rm.RoomStatus,
                        COALESCE(cur.RentID, '') AS RentID,
                        COALESCE(cur.UserName, '') AS TenantName,
                        COALESCE(cur.UserNumber, '') AS TenantPhone,
                        COALESCE(CAST(cur.StartDate AS VARCHAR), '') AS StartDate,
                        COALESCE(CAST(cur.EndDate AS VARCHAR), '') AS EndDate,
                        COALESCE(cur.BillingMonths, 0) AS BillingMonths,
                        COALESCE(cur.DepositAmount, 0) AS DepositAmount,
                        COALESCE(cur.RentStatus, '') AS RentStatus,
                        COALESCE({agg_fac}, '') AS Facilities
                    FROM ROOM rm
                    LEFT JOIN (
                        SELECT r.RentID, r.RoomID, u.UserName, u.UserNumber,
                               r.StartDate, r.EndDate, r.BillingMonths, r.DepositAmount, r.RentStatus
                        FROM RENT r
                        JOIN USERS u ON r.UserID = u.UserID
                        WHERE r.RentStatus IN ('Active', 'Booked')
                    ) cur ON rm.RoomID = cur.RoomID
                    LEFT JOIN ROOM_FACILITY rf ON rm.RoomID = rf.RoomID
                    LEFT JOIN FACILITY f ON rf.FacilityID = f.FacilityID
                    GROUP BY rm.RoomID, rm.RoomNumber, rm.Floor, rm.RoomType, rm.MonthlyPrice, rm.RoomStatus,
                             cur.RentID, cur.UserName, cur.UserNumber, cur.StartDate, cur.EndDate, cur.BillingMonths, cur.DepositAmount, cur.RentStatus
                    ORDER BY rm.Floor, rm.RoomNumber
                    """
                )
                rf_rows = db.fetchall_dicts(
                    """
                    SELECT rf.RoomID, f.FacilityID, f.FacilityName, rf.Conditions, rf.Quality
                    FROM ROOM_FACILITY rf
                    JOIN FACILITY f ON rf.FacilityID = f.FacilityID
                    ORDER BY f.FacilityID
                    """
                )
                rf_map = {}
                for rf in rf_rows:
                    rf_map.setdefault(rf["RoomID"], []).append(
                        {
                            "FacilityID": rf["FacilityID"],
                            "FacilityName": rf["FacilityName"],
                            "Conditions": rf["Conditions"],
                            "Quality": rf["Quality"],
                        }
                    )
                for r in rows:
                    r["FacilityList"] = rf_map.get(r["RoomID"], [])
                    r["Facilities"] = ", ".join(x["FacilityName"] for x in r["FacilityList"])
                    r["DurationMonths"] = (
                        compute_duration_months(r["StartDate"], r["EndDate"])
                        if r["StartDate"] and r["EndDate"]
                        else 0
                    )
            self.send_json({"rooms": rows})
            return

        if path == "/api/facilities":
            with get_db() as db:
                rows = db.fetchall_dicts(
                    "SELECT FacilityID, FacilityName, FacilityDescription FROM FACILITY ORDER BY FacilityID"
                )
            self.send_json({"facilities": rows})
            return

        if path == "/api/tenants":
            with get_db() as db:
                rows = db.fetchall_dicts(
                    """
                    SELECT
                        r.RentID, r.RentStatus, r.StartDate, r.EndDate, r.BillingCycle, r.BillingMonths, r.DueDay, r.MonthlyRate, r.DepositAmount,
                        rm.RoomID, rm.RoomNumber, rm.Floor, rm.RoomType,
                        u.UserID, u.UserName, u.UserNumber, u.UserEmail, u.UserNationalID,
                        u.Province, u.City, u.AddressDetail, u.EmergencyContactName, u.EmergencyContactPhone
                    FROM RENT r
                    JOIN USERS u ON r.UserID = u.UserID
                    JOIN ROOM rm ON r.RoomID = rm.RoomID
                    ORDER BY
                        CASE r.RentStatus WHEN 'Active' THEN 0 WHEN 'Booked' THEN 1 ELSE 2 END,
                        rm.RoomNumber
                    """
                )
                for row in rows:
                    row["DurationMonths"] = compute_duration_months(row["StartDate"], row["EndDate"])
            self.send_json({"tenants": rows})
            return

        if path == "/api/payments":
            t_str = today_str()
            cur_month = current_month_str()
            with get_db() as db:
                generate_bills_for_month(db, cur_month[:7])
                db.commit()
                overdue_expr = (
                    "GREATEST(0, (CAST(? AS DATE) - pay.DueDate))"
                    if db.is_pg
                    else "MAX(0, CAST(julianday(?) - julianday(pay.DueDate) AS INT))"
                )
                rows = db.fetchall_dicts(
                    f"""
                    SELECT
                        pay.PaymentID, pay.RentID, pay.PaymentPeriod, pay.MonthsCovered, pay.DueDate, pay.PaymentDate,
                        pay.Amount, pay.AddonAmount, pay.AddonNote, pay.PaymentMethod, pay.PaymentStatus,
                        (pay.Amount + pay.AddonAmount) AS TotalBill,
                        CASE
                            WHEN pay.PaymentStatus = 'Overdue' THEN {overdue_expr}
                            ELSE 0
                        END AS OverdueDays,
                        rm.RoomNumber, rm.Floor, rm.RoomType,
                        u.UserName, u.UserNumber
                    FROM PAYMENT pay
                    JOIN RENT r ON pay.RentID = r.RentID
                    JOIN ROOM rm ON r.RoomID = rm.RoomID
                    JOIN USERS u ON r.UserID = u.UserID
                    ORDER BY
                        pay.PaymentPeriod DESC,
                        CASE pay.PaymentStatus WHEN 'Overdue' THEN 0 WHEN 'Pending' THEN 1 ELSE 2 END,
                        rm.RoomNumber
                    """,
                    (t_str,),
                )
                t_d = parse_iso_date(t_str)
                for row in rows:
                    annotate_payment_grace(row, t_d)
                active_rents = db.fetchall_dicts(
                    """
                    SELECT r.RentID, rm.RoomNumber, u.UserName, r.MonthlyRate, r.BillingMonths
                    FROM RENT r
                    JOIN ROOM rm ON r.RoomID = rm.RoomID
                    JOIN USERS u ON r.UserID = u.UserID
                    WHERE r.RentStatus = 'Active'
                    ORDER BY rm.RoomNumber
                    """
                )
            self.send_json({"payments": rows, "active_rents": active_rents, "grace_days": GRACE_PERIOD_DAYS})
            return

        if path == "/api/tickets":
            with get_db() as db:
                rows = db.fetchall_dicts(
                    """
                    SELECT
                        t.TicketID, t.RoomID, rm.RoomNumber, rm.Floor,
                        t.IssueTitle, t.IssueDetail, t.TicketStatus, t.RepairCost,
                        t.ReportedAt, t.ResolvedAt,
                        COALESCE(u.UserName, 'Pengelola') AS Reporter
                    FROM MAINTENANCE_TICKET t
                    JOIN ROOM rm ON t.RoomID = rm.RoomID
                    LEFT JOIN USERS u ON t.UserID = u.UserID
                    ORDER BY
                        CASE t.TicketStatus WHEN 'Menunggu' THEN 0 WHEN 'Diproses' THEN 1 ELSE 2 END,
                        t.ReportedAt DESC
                    """
                )
            self.send_json({"tickets": rows})
            return

        if path == "/api/announcements":
            with get_db() as db:
                rows = db.fetchall_dicts(
                    """
                    SELECT AnnouncementID, TargetFloor, Title, Body, CreatedAt
                    FROM ANNOUNCEMENT
                    ORDER BY CreatedAt DESC, AnnouncementID DESC
                    """
                )
            self.send_json({"announcements": rows})
            return

        if path == "/api/finance":
            with get_db() as db:
                income_month = db.fetch_scalar(
                    """
                    SELECT COALESCE(SUM(Amount + AddonAmount), 0)
                    FROM PAYMENT
                    WHERE PaymentPeriod = ? AND PaymentStatus = 'Paid'
                    """,
                    (current_month_str(),),
                )
                income_all = db.fetch_scalar(
                    "SELECT COALESCE(SUM(Amount + AddonAmount), 0) FROM PAYMENT WHERE PaymentStatus = 'Paid'"
                )
                op_expenses = db.fetchall_dicts(
                    """
                    SELECT ExpenseID AS ItemID, 'EXPENSE' AS Source, ExpenseDate, Category, Description, Amount
                    FROM EXPENSE
                    ORDER BY ExpenseDate DESC
                    """
                )
                repair_expenses = db.fetchall_dicts(
                    """
                    SELECT t.TicketID AS ItemID, 'TICKET' AS Source, t.ReportedAt AS ExpenseDate,
                           'Perbaikan Kamar' AS Category,
                           ('Kamar #' || CAST(rm.RoomNumber AS VARCHAR) || ': ' || t.IssueTitle) AS Description,
                           t.RepairCost AS Amount
                    FROM MAINTENANCE_TICKET t
                    JOIN ROOM rm ON t.RoomID = rm.RoomID
                    WHERE t.RepairCost > 0
                    ORDER BY t.ReportedAt DESC
                    """
                )
                total_op = sum(float(e["Amount"]) for e in op_expenses)
                total_repair = sum(float(e["Amount"]) for e in repair_expenses)
                total_expense = total_op + total_repair
            self.send_json(
                {
                    "month_label": month_label_id(current_month_str()),
                    "income_month": income_month,
                    "income_all": income_all,
                    "expense_operational": total_op,
                    "expense_repair": total_repair,
                    "expense_total": total_expense,
                    "net_profit_month": float(income_month) - total_expense,
                    "expenses": op_expenses + repair_expenses,
                }
            )
            return

        if path == "/api/finance/export.csv":
            with get_db() as db:
                buf = io.StringIO()
                writer = csv.writer(buf)
                writer.writerow(["Tipe", "Tanggal", "Kategori", "Keterangan", "Nominal (IDR)"])
                for r in db.fetchall_dicts(
                    """
                    SELECT pay.PaymentDate,
                           ('Kamar #' || CAST(rm.RoomNumber AS VARCHAR) || ' - ' || u.UserName ||
                            CASE WHEN pay.AddonAmount > 0 THEN ' (+ ' || pay.AddonNote || ')' ELSE '' END) AS Description,
                           (pay.Amount + pay.AddonAmount) AS TotalBill
                    FROM PAYMENT pay
                    JOIN RENT r ON pay.RentID = r.RentID
                    JOIN ROOM rm ON r.RoomID = rm.RoomID
                    JOIN USERS u ON r.UserID = u.UserID
                    WHERE pay.PaymentPeriod = ? AND pay.PaymentStatus = 'Paid'
                    ORDER BY pay.PaymentDate
                    """,
                    (current_month_str(),),
                ):
                    writer.writerow(["PEMASUKAN", r["PaymentDate"], "Sewa Kamar", r["Description"], r["TotalBill"]])
                for r in db.fetchall_dicts(
                    "SELECT ExpenseDate, Category, Description, Amount FROM EXPENSE ORDER BY ExpenseDate"
                ):
                    writer.writerow(["PENGELUARAN", r["ExpenseDate"], r["Category"], r["Description"], -float(r["Amount"])])
                for r in db.fetchall_dicts(
                    """
                    SELECT t.ReportedAt,
                           ('Kamar #' || CAST(rm.RoomNumber AS VARCHAR) || ': ' || t.IssueTitle) AS Description,
                           t.RepairCost
                    FROM MAINTENANCE_TICKET t JOIN ROOM rm ON t.RoomID = rm.RoomID
                    WHERE t.RepairCost > 0
                    """
                ):
                    writer.writerow(["PENGELUARAN", r["ReportedAt"], "Perbaikan Kamar", r["Description"], -float(r["RepairCost"])])
                csv_bytes = buf.getvalue().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="laporan_keuangan_kos_harmoni_des2026.csv"')
            self.send_header("Content-Length", str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        if path == "/api/queries":
            results = []
            with get_db() as db:
                for q in load_complex_queries():
                    cur = db.execute(q["sql"])
                    cols = [CANONICAL_NAMES.get(d[0].lower(), d[0]) for d in cur.description]
                    rows = [normalize_row(r) for r in cur.fetchall()]
                    results.append({**q, "columns": cols, "rows": rows})
            self.send_json({"queries": results})
            return

        if path == "/api/users/by-nik":
            qs = parse_qs(parsed.query)
            nik = (qs.get("nik", [""])[0]).strip()
            if len(nik) != 16:
                self.send_json({"found": False})
                return
            with get_db() as db:
                user = db.fetchone_dict(
                    """
                    SELECT UserID, UserName, UserNumber, UserEmail, UserNationalID,
                           Province, City, AddressDetail, EmergencyContactName, EmergencyContactPhone
                    FROM USERS
                    WHERE UserNationalID = ?
                    """,
                    (nik,),
                )
                if not user:
                    self.send_json({"found": False})
                    return
                active_rent = db.fetchone_dict(
                    """
                    SELECT r.RentID, r.RentStatus, rm.RoomNumber
                    FROM RENT r
                    JOIN ROOM rm ON r.RoomID = rm.RoomID
                    WHERE r.UserID = ? AND r.RentStatus IN ('Active', 'Booked')
                    LIMIT 1
                    """,
                    (user["UserID"],),
                )
            self.send_json(
                {
                    "found": True,
                    "user": user,
                    "already_active": active_rent is not None,
                    "active_rent": active_rent,
                }
            )
            return

        if path == "/api/db-meta":
            self.send_json(
                {
                    "engine": "PostgreSQL" if DB_ENGINE == "postgres" else "SQLite 3 (fallback lokal)",
                    "tables": sorted(ALLOWED_TABLES),
                    "constraint_tests": [{"key": k, **v} for k, v in CONSTRAINT_TESTS.items()],
                }
            )
            return

        if path == "/api/table":
            qs = parse_qs(parsed.query)
            table = qs.get("name", ["ROOM"])[0].upper()
            if table not in ALLOWED_TABLES:
                self.send_json({"error": f"Unknown table: {table}"}, status=400)
                return
            with get_db() as db:
                cur = db.execute(f"SELECT * FROM {table}")
                cols = [CANONICAL_NAMES.get(d[0].lower(), d[0]) for d in cur.description]
                rows = [normalize_row(r) for r in cur.fetchall()]
            self.send_json({"table": table, "columns": cols, "rows": rows})
            return

        self.send_json({"error": "Not found"}, status=404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/rooms/price":
            try:
                body = self.read_json()
                room_id = body["RoomID"]
                price = float(body["MonthlyPrice"])
                apply_floor = bool(body.get("ApplyToFloor", False))
                if price <= 0:
                    raise ValueError("Harga sewa harus lebih dari 0.")
                with get_db() as db:
                    room = db.fetchone_dict(
                        "SELECT RoomID, Floor FROM ROOM WHERE RoomID = ?", (room_id,)
                    )
                    if not room:
                        raise ValueError("Kamar tidak ditemukan.")
                    if apply_floor:
                        db.execute(
                            "UPDATE ROOM SET MonthlyPrice = ? WHERE Floor = ?",
                            (price, room["Floor"]),
                        )
                        msg = f"Harga sewa semua kamar Lantai {room['Floor']} diperbarui."
                    else:
                        db.execute(
                            "UPDATE ROOM SET MonthlyPrice = ? WHERE RoomID = ?",
                            (price, room_id),
                        )
                        msg = "Harga sewa kamar diperbarui."
                    db.commit()
                self.send_json({"ok": True, "message": msg})
            except integrity_errors() as exc:
                self.send_json({"ok": False, "error": "Harga sewa harus lebih dari 0."}, status=400)
            except (KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/rooms/status":
            try:
                body = self.read_json()
                room_id = body["RoomID"]
                new_status = body["RoomStatus"]
                with get_db() as db:
                    t_str = today_str()
                    if new_status == "Available":
                        db.execute(
                            """
                            UPDATE RENT
                            SET RentStatus = 'Completed',
                                EndDate = CASE WHEN EndDate > CAST(? AS DATE) AND CAST(? AS DATE) > StartDate THEN CAST(? AS DATE) ELSE EndDate END
                            WHERE RoomID = ? AND RentStatus = 'Active'
                            """
                            if db.is_pg
                            else """
                            UPDATE RENT
                            SET RentStatus = 'Completed',
                                EndDate = CASE WHEN EndDate > ? AND ? > StartDate THEN ? ELSE EndDate END
                            WHERE RoomID = ? AND RentStatus = 'Active'
                            """,
                            (t_str, t_str, t_str, room_id),
                        )
                        db.execute(
                            "UPDATE RENT SET RentStatus = 'Cancelled' WHERE RoomID = ? AND RentStatus = 'Booked'",
                            (room_id,),
                        )
                    elif new_status == "Occupied":
                        booked_rows = db.fetchall_dicts(
                            "SELECT RentID FROM RENT WHERE RoomID = ? AND RentStatus = 'Booked'",
                            (room_id,),
                        )
                        db.execute(
                            "UPDATE RENT SET RentStatus = 'Active' WHERE RoomID = ? AND RentStatus = 'Booked'",
                            (room_id,),
                        )
                        for br in booked_rows:
                            generate_bills_for_rent_up_to(db, br["RentID"], current_month_str())
                    db.execute(
                        "UPDATE ROOM SET RoomStatus = ? WHERE RoomID = ?",
                        (new_status, room_id),
                    )
                    db.commit()
                msg = (
                    "Kamar berhasil dikosongkan (penghuni dipindah ke arsip Alumni)."
                    if new_status == "Available"
                    else "Status kamar diperbarui."
                )
                self.send_json({"ok": True, "message": msg})
            except (*integrity_errors(), KeyError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/rooms/facility/add":
            try:
                body = self.read_json()
                room_id = body["RoomID"]
                fac_name = str(body.get("FacilityName", "")).strip()
                fac_id = str(body.get("FacilityID", "")).strip()
                apply_floor = bool(body.get("ApplyToFloor", False))
                if not fac_id and not fac_name:
                    raise ValueError("Nama fasilitas tidak boleh kosong.")
                with get_db() as db:
                    room = db.fetchone_dict("SELECT RoomID, Floor FROM ROOM WHERE RoomID = ?", (room_id,))
                    if not room:
                        raise ValueError("Kamar tidak ditemukan.")
                    if fac_id:
                        fac = db.fetchone_dict("SELECT FacilityID, FacilityName FROM FACILITY WHERE FacilityID = ?", (fac_id,))
                        if not fac:
                            raise ValueError("Fasilitas tidak ditemukan.")
                    else:
                        fac = db.fetchone_dict(
                            "SELECT FacilityID, FacilityName FROM FACILITY WHERE LOWER(FacilityName) = LOWER(?)",
                            (fac_name,),
                        )
                        if not fac:
                            new_fid = next_id(db, "FACILITY", "FacilityID", "FAC")
                            db.execute(
                                "INSERT INTO FACILITY (FacilityID, FacilityName, FacilityDescription) VALUES (?, ?, ?)",
                                (new_fid, fac_name, f"Fasilitas {fac_name}"),
                            )
                            fac = {"FacilityID": new_fid, "FacilityName": fac_name}
                    if apply_floor:
                        target_rooms = [
                            r["RoomID"]
                            for r in db.fetchall_dicts("SELECT RoomID FROM ROOM WHERE Floor = ?", (room["Floor"],))
                        ]
                    else:
                        target_rooms = [room_id]
                    added = 0
                    for tid in target_rooms:
                        exists = db.fetchone_dict(
                            "SELECT RoomID FROM ROOM_FACILITY WHERE RoomID = ? AND FacilityID = ?",
                            (tid, fac["FacilityID"]),
                        )
                        if not exists:
                            db.execute(
                                "INSERT INTO ROOM_FACILITY (RoomID, FacilityID, Conditions, Quality) VALUES (?, ?, 'Good', 5)",
                                (tid, fac["FacilityID"]),
                            )
                            added += 1
                    db.commit()
                self.send_json(
                    {"ok": True, "facility": fac, "added": added, "message": f"Tag '{fac['FacilityName']}' ditambahkan ke {added} kamar."},
                    status=201,
                )
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/rooms/facility/remove":
            try:
                body = self.read_json()
                room_id = body["RoomID"]
                fac_id = body["FacilityID"]
                apply_floor = bool(body.get("ApplyToFloor", False))
                with get_db() as db:
                    room = db.fetchone_dict("SELECT RoomID, Floor FROM ROOM WHERE RoomID = ?", (room_id,))
                    if not room:
                        raise ValueError("Kamar tidak ditemukan.")
                    if apply_floor:
                        target_rooms = [
                            r["RoomID"]
                            for r in db.fetchall_dicts("SELECT RoomID FROM ROOM WHERE Floor = ?", (room["Floor"],))
                        ]
                    else:
                        target_rooms = [room_id]
                    for tid in target_rooms:
                        db.execute(
                            "DELETE FROM ROOM_FACILITY WHERE RoomID = ? AND FacilityID = ?",
                            (tid, fac_id),
                        )
                    db.commit()
                self.send_json({"ok": True, "message": "Tag fasilitas dihapus."})
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/rooms/booking":
            try:
                body = self.read_json()
                nik = str(body.get("UserNationalID", "")).strip()
                if len(nik) != 16 or not nik.isdigit():
                    raise ValueError("NIK harus 16 digit angka.")
                with get_db() as db:
                    room = db.fetchone_dict(
                        "SELECT MonthlyPrice, RoomStatus FROM ROOM WHERE RoomID = ?", (body["RoomID"],)
                    )
                    if not room:
                        raise ValueError("Kamar tidak ditemukan.")
                    existing_user = db.fetchone_dict(
                        "SELECT UserID, UserName FROM USERS WHERE UserNationalID = ?",
                        (nik,),
                    )
                    if existing_user:
                        active_rent = db.fetchone_dict(
                            """
                            SELECT r.RentID, rm.RoomNumber
                            FROM RENT r
                            JOIN ROOM rm ON r.RoomID = rm.RoomID
                            WHERE r.UserID = ? AND r.RentStatus IN ('Active', 'Booked')
                            LIMIT 1
                            """,
                            (existing_user["UserID"],),
                        )
                        if active_rent:
                            raise ValueError("Error: User already there")
                        uid = existing_user["UserID"]
                        new_phone = str(body.get("UserNumber", "")).strip()
                        new_em_phone = str(body.get("EmergencyContactPhone", "")).strip()
                        if new_phone or new_em_phone:
                            db.execute(
                                """
                                UPDATE USERS
                                SET UserNumber = COALESCE(NULLIF(?, ''), UserNumber),
                                    EmergencyContactPhone = COALESCE(NULLIF(?, ''), EmergencyContactPhone)
                                WHERE UserID = ?
                                """,
                                (new_phone, new_em_phone, uid),
                            )
                    else:
                        uid = next_id(db, "USERS", "UserID", "USR")
                        db.execute(
                            """
                            INSERT INTO USERS (UserID, UserName, UserNumber, UserEmail, UserNationalID, Province, City, AddressDetail, EmergencyContactName, EmergencyContactPhone)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                uid,
                                body["UserName"].strip(),
                                body["UserNumber"].strip(),
                                body.get("UserEmail", f"{uid.lower()}@mail.com").strip(),
                                nik,
                                body.get("Province", "-").strip() or "-",
                                body.get("City", "-").strip() or "-",
                                body.get("AddressDetail", "-").strip() or "-",
                                body["EmergencyContactName"].strip(),
                                body["EmergencyContactPhone"].strip(),
                            ),
                        )
                    rid = next_id(db, "RENT", "RentID", "REN")
                    mode = body.get("Mode", "Booked")
                    rent_status = "Active" if mode == "Occupied" else "Booked"
                    room_status = "Occupied" if mode == "Occupied" else "Booked"
                    start_d = parse_iso_date(body["StartDate"])
                    raw_bm = body.get("BillingMonths")
                    if raw_bm not in (None, ""):
                        billing_months = int(raw_bm)
                    elif body.get("DurationMonths") not in (None, ""):
                        billing_months = int(body["DurationMonths"])
                    else:
                        billing_months = compute_duration_months(start_d, parse_iso_date(body["EndDate"]))
                    if billing_months < 1 or billing_months > 12:
                        raise ValueError("Siklus bayar harus antara 1 sampai 12 bulan (maksimal 1 tahun).")
                    if body.get("EndDate") and raw_bm not in (None, ""):
                        cand_end = parse_iso_date(body["EndDate"])
                        max_end = add_months(start_d, 12)
                        if cand_end > start_d and cand_end <= max_end and compute_duration_months(start_d, cand_end) >= billing_months:
                            end_d = cand_end
                        else:
                            end_d = add_months(start_d, billing_months)
                    else:
                        end_d = add_months(start_d, billing_months)
                    duration = compute_duration_months(start_d, end_d)
                    billing_cycle = "Tahunan" if billing_months == 12 else "Bulanan"
                    deposit = float(body.get("DepositAmount") or 0) if mode == "Booked" else 0.0
                    if mode == "Booked" and deposit <= 0:
                        raise ValueError("Nominal DP Booking harus lebih dari 0.")
                    db.execute(
                        """
                        INSERT INTO RENT (RentID, RoomID, UserID, StartDate, EndDate, BillingCycle, BillingMonths, DueDay, DepositAmount, MonthlyRate, RentStatus)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            rid,
                            body["RoomID"],
                            uid,
                            start_d.isoformat(),
                            end_d.isoformat(),
                            billing_cycle,
                            billing_months,
                            min(28, max(1, start_d.day if start_d.day <= 28 else 5)),
                            deposit,
                            float(room["MonthlyPrice"]),
                            rent_status,
                        ),
                    )
                    db.execute(
                        "UPDATE ROOM SET RoomStatus = ? WHERE RoomID = ?",
                        (room_status, body["RoomID"]),
                    )
                    bills_created = 0
                    if rent_status == "Active":
                        bills_created = generate_bills_for_rent_up_to(db, rid, current_month_str())
                    db.commit()
                reused_note = " (data penghuni lama dipakai ulang)" if existing_user else ""
                bill_note = f" + {bills_created} tagihan otomatis dibuat ({billing_months} bln)" if bills_created > 0 else ""
                msg = (
                    f"Check-in {rid} (bayar per {billing_months} bln) berhasil!{reused_note}{bill_note}."
                    if room_status == "Occupied"
                    else f"Booking {rid} (bayar per {billing_months} bln) tercatat! Status kamar menjadi Booking (DP){reused_note}."
                )
                self.send_json({"ok": True, "message": msg}, status=201)
            except integrity_errors() as exc:
                err = str(exc)
                if "UserNationalID" in err or "uq_users_national_id" in err:
                    friendly = "Error: User already there"
                elif "UserEmail" in err or "uq_users_email" in err:
                    friendly = "Error: Email sudah terdaftar."
                elif "ck_users_nik_len" in err:
                    friendly = "NIK harus 16 digit."
                else:
                    friendly = "Data tidak valid."
                self.send_json({"ok": False, "error": friendly}, status=400)
            except (KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/tenants/update":
            try:
                body = self.read_json()
                with get_db() as db:
                    cur_rent = db.fetchone_dict(
                        "SELECT StartDate, EndDate, BillingMonths, RentStatus FROM RENT WHERE RentID = ?",
                        (body["RentID"],),
                    )
                    if not cur_rent:
                        raise ValueError("Kontrak tidak ditemukan.")
                    start_d = parse_iso_date(cur_rent["StartDate"])
                    raw_bm = body.get("BillingMonths")
                    raw_dur = body.get("DurationMonths")
                    if raw_bm not in (None, ""):
                        billing_months = int(raw_bm)
                    elif raw_dur not in (None, ""):
                        billing_months = int(raw_dur)
                    else:
                        billing_months = int(cur_rent.get("BillingMonths") or 1)
                    if billing_months < 1 or billing_months > 12:
                        raise ValueError("Siklus bayar harus 1 sampai 12 bulan (maksimal 1 tahun).")
                    if body.get("EndDate") not in (None, ""):
                        end_d = parse_iso_date(body["EndDate"])
                        max_end = add_months(start_d, 12)
                        if end_d <= start_d:
                            raise ValueError("Tanggal berakhir harus setelah tanggal masuk.")
                        if end_d > max_end:
                            raise ValueError("Durasi kontrak maksimal 12 bulan (1 tahun).")
                        if compute_duration_months(start_d, end_d) < billing_months:
                            raise ValueError(f"Durasi kontrak minimal mencakup {billing_months} bulan.")
                    else:
                        end_d = add_months(start_d, billing_months)
                    duration = compute_duration_months(start_d, end_d)
                    billing_cycle = "Tahunan" if billing_months == 12 else "Bulanan"
                    db.execute(
                        """
                        UPDATE RENT
                        SET BillingCycle = ?,
                            BillingMonths = ?,
                            EndDate = ?,
                            DueDay = ?,
                            MonthlyRate = ?
                        WHERE RentID = ?
                        """,
                        (
                            billing_cycle,
                            billing_months,
                            end_d.isoformat(),
                            int(body["DueDay"]),
                            float(body["MonthlyRate"]),
                            body["RentID"],
                        ),
                    )
                    if body.get("UserID"):
                        db.execute(
                            """
                            UPDATE USERS
                            SET UserNumber = ?,
                                Province = ?,
                                City = ?,
                                AddressDetail = ?,
                                EmergencyContactName = ?,
                                EmergencyContactPhone = ?
                            WHERE UserID = ?
                            """,
                            (
                                body["UserNumber"].strip(),
                                body.get("Province", "-").strip() or "-",
                                body.get("City", "-").strip() or "-",
                                body.get("AddressDetail", "-").strip() or "-",
                                body["EmergencyContactName"].strip(),
                                body["EmergencyContactPhone"].strip(),
                                body["UserID"],
                            ),
                        )
                    created_bills = 0
                    if cur_rent["RentStatus"] == "Active":
                        sync_unpaid_bills_for_rent(db, body["RentID"])
                        created_bills = generate_bills_for_rent_up_to(db, body["RentID"], current_month_str())
                    db.commit()
                extra = f" ({created_bills} tagihan baru otomatis dibuat)" if created_bills > 0 else ""
                self.send_json({"ok": True, "message": f"Kontrak diperbarui: bayar per {billing_months} bln (kontrak {duration} bln){extra}."})
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/payments/generate":
            try:
                body = self.read_json()
                month = str(body.get("Month") or current_month_str()[:7]).strip()[:7]
                with get_db() as db:
                    created = generate_bills_for_month(db, month)
                    db.commit()
                msg = (
                    f"{created} tagihan otomatis dibuat untuk {month_label_id(month + '-01')}."
                    if created > 0
                    else f"Semua tagihan untuk {month_label_id(month + '-01')} sudah ada."
                )
                self.send_json({"ok": True, "created": created, "month": month, "message": msg})
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/payments/verify":
            try:
                body = self.read_json()
                t_str = today_str()
                with get_db() as db:
                    db.execute(
                        """
                        UPDATE PAYMENT
                        SET PaymentStatus = 'Paid',
                            PaymentDate = COALESCE(PaymentDate, CAST(? AS DATE))
                        WHERE PaymentID = ?
                        """
                        if db.is_pg
                        else """
                        UPDATE PAYMENT
                        SET PaymentStatus = 'Paid',
                            PaymentDate = COALESCE(PaymentDate, ?)
                        WHERE PaymentID = ?
                        """,
                        (t_str, body["PaymentID"]),
                    )
                    db.commit()
                self.send_json({"ok": True, "message": f"Pembayaran {body['PaymentID']} telah divalidasi (Lunas)."})
            except (*integrity_errors(), KeyError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/payments":
            try:
                body = self.read_json()
                with get_db() as db:
                    pid = next_id(db, "PAYMENT", "PaymentID", "PAY")
                    period = body["PaymentPeriod"]
                    months_covered = max(1, min(12, int(body.get("MonthsCovered") or 1)))
                    due = period[:8] + "05"
                    status = body.get("PaymentStatus", "Paid")
                    pay_date = body.get("PaymentDate") or (today_str() if status == "Paid" else None)
                    db.execute(
                        """
                        INSERT INTO PAYMENT (PaymentID, RentID, PaymentPeriod, MonthsCovered, DueDate, PaymentDate, Amount, AddonAmount, AddonNote, PaymentMethod, PaymentStatus)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pid,
                            body["RentID"],
                            period,
                            months_covered,
                            due,
                            pay_date,
                            float(body["Amount"]),
                            float(body.get("AddonAmount") or 0),
                            (body.get("AddonNote") or "-").strip() or "-",
                            body.get("PaymentMethod", "Transfer"),
                            status,
                        ),
                    )
                    db.commit()
                self.send_json({"ok": True, "message": f"Tagihan/pembayaran {pid} berhasil disimpan."}, status=201)
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/tickets":
            try:
                body = self.read_json()
                with get_db() as db:
                    tid = next_id(db, "MAINTENANCE_TICKET", "TicketID", "TKT")
                    db.execute(
                        """
                        INSERT INTO MAINTENANCE_TICKET (TicketID, RoomID, UserID, IssueTitle, IssueDetail, TicketStatus, RepairCost, ReportedAt)
                        VALUES (?, ?, NULL, ?, ?, 'Menunggu', ?, ?)
                        """,
                        (
                            tid,
                            body["RoomID"],
                            body["IssueTitle"].strip(),
                            body["IssueDetail"].strip(),
                            float(body.get("RepairCost") or 0),
                            today_str(),
                        ),
                    )
                    db.commit()
                self.send_json({"ok": True, "message": f"Laporan perbaikan {tid} berhasil dicatat."}, status=201)
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/tickets/update":
            try:
                body = self.read_json()
                with get_db() as db:
                    resolved = today_str() if body["TicketStatus"] == "Selesai" else None
                    db.execute(
                        """
                        UPDATE MAINTENANCE_TICKET
                        SET TicketStatus = ?, RepairCost = ?, ResolvedAt = ?
                        WHERE TicketID = ?
                        """,
                        (body["TicketStatus"], float(body.get("RepairCost") or 0), resolved, body["TicketID"]),
                    )
                    db.commit()
                self.send_json({"ok": True, "message": f"Tiket {body['TicketID']} diperbarui."})
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/tickets/delete":
            try:
                body = self.read_json()
                with get_db() as db:
                    db.execute(
                        "DELETE FROM MAINTENANCE_TICKET WHERE TicketID = ?",
                        (body["TicketID"],),
                    )
                    db.commit()
                self.send_json({"ok": True, "message": f"Tiket {body['TicketID']} dihapus."})
            except (*integrity_errors(), KeyError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/announcements":
            try:
                body = self.read_json()
                with get_db() as db:
                    aid = next_id(db, "ANNOUNCEMENT", "AnnouncementID", "ANN")
                    tf = body.get("TargetFloor")
                    target_floor = int(tf) if tf not in (None, "", "all") else None
                    db.execute(
                        """
                        INSERT INTO ANNOUNCEMENT (AnnouncementID, PropertyID, TargetFloor, Title, Body, CreatedAt)
                        VALUES (?, 'PRO01', ?, ?, ?, ?)
                        """,
                        (aid, target_floor, body["Title"].strip(), body["Body"].strip(), today_str()),
                    )
                    db.commit()
                self.send_json({"ok": True, "message": "Pengumuman dipublikasikan."}, status=201)
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/announcements/delete":
            try:
                body = self.read_json()
                ann_id = body["AnnouncementID"]
                with get_db() as db:
                    db.execute(
                        "DELETE FROM ANNOUNCEMENT WHERE AnnouncementID = ?",
                        (ann_id,),
                    )
                    db.commit()
                self.send_json({"ok": True, "message": f"Pengumuman {ann_id} dihapus."})
            except (*integrity_errors(), KeyError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/expenses":
            try:
                body = self.read_json()
                with get_db() as db:
                    eid = next_id(db, "EXPENSE", "ExpenseID", "EXP")
                    db.execute(
                        """
                        INSERT INTO EXPENSE (ExpenseID, PropertyID, ExpenseDate, Category, Description, Amount)
                        VALUES (?, 'PRO01', ?, ?, ?, ?)
                        """,
                        (
                            eid,
                            body.get("ExpenseDate") or today_str(),
                            body["Category"].strip(),
                            body["Description"].strip(),
                            float(body["Amount"]),
                        ),
                    )
                    db.commit()
                self.send_json({"ok": True, "message": f"Pengeluaran {eid} tercatat."}, status=201)
            except (*integrity_errors(), KeyError, ValueError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/expenses/delete":
            try:
                body = self.read_json()
                item_id = body["ItemID"]
                source = body.get("Source", "EXPENSE")
                with get_db() as db:
                    if source == "TICKET":
                        db.execute(
                            "UPDATE MAINTENANCE_TICKET SET RepairCost = 0 WHERE TicketID = ?",
                            (item_id,),
                        )
                    else:
                        db.execute(
                            "DELETE FROM EXPENSE WHERE ExpenseID = ?",
                            (item_id,),
                        )
                    db.commit()
                self.send_json({"ok": True, "message": f"Pengeluaran {item_id} dihapus."})
            except (*integrity_errors(), KeyError) as exc:
                self.send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/test-constraint":
            body = self.read_json()
            test = CONSTRAINT_TESTS.get(body.get("key"))
            if not test:
                self.send_json({"error": "Invalid test key"}, status=400)
                return
            with get_db() as db:
                try:
                    db.execute(test["sql"])
                    db.rollback()
                    self.send_json({"blocked": False, "label": test["label"], "sql": test["sql"], "detail": "Lolos!"})
                except integrity_errors() as exc:
                    db.rollback()
                    self.send_json({"blocked": True, "label": test["label"], "sql": test["sql"], "detail": str(exc)})
            return

        if path == "/api/reset":
            init_db(force_reset=True)
            self.send_json({"ok": True, "message": "Data demo dikembalikan ke kondisi awal."})
            return

        self.send_json({"error": "Not found"}, status=404)


def main():
    detect_engine()
    init_db(force_reset=False)
    host, port = "127.0.0.1", 8000
    server = ThreadingHTTPServer((host, port), KosmateHandler)
    print(f"KOSMATE (Kos Harmoni Malang) running at http://{host}:{port}")
    if DB_ENGINE == "postgres":
        print(f"Active Engine: PostgreSQL ({PG_DSN.split('@')[-1]})")
    else:
        print(f"Active Engine: SQLite 3 fallback ({DB_PATH})")
        print("Tip: Install/start PostgreSQL or set DATABASE_URL in .env to switch automatically to PostgreSQL.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    main()

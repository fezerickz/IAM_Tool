from __future__ import annotations

import logging
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from core.models import (
    AuditEntry, EmailTemplate, Request, SLA_HOURS, Template,
)

logger = logging.getLogger("iam.db")

_DEFAULT_TEMPLATES = [
    ("New Hire", "Active Directory", "User-Read; Email-Create; VPN-Basic",
     "IIQ:\n\nMa rémunération:\n\nT80:\n\nSec Zones:\n\nUserID:\nIIQ:\nEmail:\nShortID:\n----------\n"
     "UserID:\nIIQ:\nEmail:\nShortID:\n\nCroesus:\n\nFundServ:\n\nNBIN:\n\nSuite Conseils: "),
    ("Update IA Code", "", "",
     "T80:\nSec Zones:\nCroesus:\nFundServ:\nNBIN:\nSuite Conseils: "),
    ("Departure", "All Systems", "DISABLE ALL ACCOUNTS; REVOKE BADGE",
     "User Departure - Please disable all access immediately."),
]

_DEFAULT_EMAILS = [
    # (name, body, template_type, items)
    ("Access Granted (Standard)",
     "Hello {full_name},\n\nYour access request for {app_name} has been processed successfully.\n\n"
     "Request Number: {req_num}\nUsername: {short_id}\n\n{account_info}\n\n"
     "Please verify your access and let us know if you have any issues.\n\nBest regards,\nIT Support",
     "standard", ""),
    ("Access Revoked",
     "Hello,\n\nAccess for {full_name} to {app_name} has been revoked as requested.\n\n"
     "Request Number: {req_num}\n\nBest regards,\nIT Security",
     "standard", ""),
    ("Clarification Needed",
     "Hello,\n\nRegarding request {req_num} for {app_name}:\n\n"
     "We need more information to process this request.\n"
     "Please specify the exact permissions required.\n\nBest regards,\nIT Support",
     "standard", ""),
    # UC1 — two-email access flow
    ("Access Granted – UserID",
     "Hello {full_name},\n\nYour access request for {app_name} has been processed.\n\n"
     "Request #:  {req_num}\n"
     "UserID:     {userid}\n"
     "Username:   {short_id}\n\n"
     "Please verify your access and contact us if you have any issues.\n\nBest regards,\nIT Support",
     "standard", ""),
    ("Access Granted – Password",
     "Hello {full_name},\n\nPlease find your temporary password for {app_name} below.\n\n"
     "Password:  {password}\n\n"
     "You will be prompted to change it on first login.\n"
     "Do not share this information.\n\nBest regards,\nIT Support",
     "standard", ""),
    # UC2 — IA code update checklist
    ("IA Code Update",
     "Hello {full_name},\n\nThe following applications have been updated for request {req_num}:\n\n"
     "{app_checklist}\n\n"
     "Please verify and let us know if anything needs correction.\n\nBest regards,\nIT Support",
     "checklist",
     "Croesus\nFundServ\nNBIN\nSuite Conseils\nT80\nSec Zones\nActive Directory\nIIQ"),
]

_DEFAULT_SNIPPETS = [
    ("Waiting on manager approval",
     "Waiting on manager approval before proceeding.", 0),
    ("Access verified by user",
     "Access verified by user — ticket can be closed.", 1),
    ("Escalated to L2",
     "Escalated to L2 support for further investigation.", 2),
    ("Pending HR confirmation",
     "Pending HR confirmation of employment status.", 3),
    ("Change implemented successfully",
     "Change implemented successfully. No issues reported.", 4),
]


class Database:
    def __init__(self, db_path: str) -> None:
        self._path = db_path
        self.conn  = self._connect()
        self._apply_pragmas()
        self._create_schema()
        self._migrate()
        self._seed_defaults()

    # ── Connection ────────────────────────────────────────────────────────────

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _apply_pragmas(self) -> None:
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")

    @contextmanager
    def _tx(self):
        """Yield a cursor; commit on exit, rollback on exception."""
        cursor = self.conn.cursor()
        try:
            yield cursor
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    # ── Schema ────────────────────────────────────────────────────────────────

    def _create_schema(self) -> None:
        # executescript() issues its own COMMIT, so no _tx() wrapper needed.
        self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS requests (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    req_type   TEXT,
                    req_num    TEXT,
                    full_name  TEXT,
                    emp_email  TEXT,
                    short_id   TEXT,
                    emp_num    TEXT,
                    role       TEXT,
                    req_email  TEXT,
                    app_name   TEXT,
                    ia_action  TEXT,
                    ia_codes   TEXT,
                    notes      TEXT,
                    status     TEXT,
                    created_at TIMESTAMP,
                    closed_at  TIMESTAMP,
                    due_date   TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS audit_log (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id INTEGER REFERENCES requests(id) ON DELETE CASCADE,
                    timestamp  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    action     TEXT,
                    field      TEXT,
                    old_value  TEXT,
                    new_value  TEXT
                );

                CREATE TABLE IF NOT EXISTS templates (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    name     TEXT UNIQUE,
                    app_name TEXT,
                    ia_codes TEXT,
                    notes    TEXT
                );

                CREATE TABLE IF NOT EXISTS email_templates (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    name          TEXT UNIQUE,
                    body          TEXT,
                    template_type TEXT DEFAULT 'standard',
                    items         TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS snippets (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    title      TEXT UNIQUE,
                    content    TEXT,
                    sort_order INTEGER DEFAULT 0
                );

                CREATE INDEX IF NOT EXISTS idx_requests_req_num
                    ON requests (req_num);
                CREATE INDEX IF NOT EXISTS idx_audit_request_id
                    ON audit_log (request_id);
            """)

    def _migrate(self) -> None:
        req_cols = {r["name"] for r in self.conn.execute(
            "PRAGMA table_info(requests)").fetchall()}
        et_cols  = {r["name"] for r in self.conn.execute(
            "PRAGMA table_info(email_templates)").fetchall()}

        with self._tx() as c:
            for col, typ in {"closed_at": "TIMESTAMP", "due_date": "TIMESTAMP"}.items():
                if col not in req_cols:
                    c.execute(f"ALTER TABLE requests ADD COLUMN {col} {typ}")
                    logger.info("Migrated: added column requests.%s", col)
            for col, typ in {
                "template_type": "TEXT DEFAULT 'standard'",
                "items":         "TEXT DEFAULT ''",
            }.items():
                if col not in et_cols:
                    c.execute(f"ALTER TABLE email_templates ADD COLUMN {col} {typ}")
                    logger.info("Migrated: added column email_templates.%s", col)

    def _seed_defaults(self) -> None:
        with self._tx() as c:
            if not c.execute("SELECT COUNT(*) FROM templates").fetchone()[0]:
                c.executemany(
                    "INSERT INTO templates (name,app_name,ia_codes,notes) VALUES(?,?,?,?)",
                    _DEFAULT_TEMPLATES)
            # INSERT OR IGNORE by name so new defaults are added to existing installs
            # without overwriting templates the user has already customised.
            c.executemany(
                "INSERT OR IGNORE INTO email_templates "
                "(name,body,template_type,items) VALUES(?,?,?,?)",
                _DEFAULT_EMAILS)
            if not c.execute("SELECT COUNT(*) FROM snippets").fetchone()[0]:
                c.executemany(
                    "INSERT INTO snippets (title,content,sort_order) VALUES(?,?,?)",
                    _DEFAULT_SNIPPETS)

    # ── Requests ──────────────────────────────────────────────────────────────

    def _row_to_request(self, row: sqlite3.Row) -> Request:
        def _dt(v):
            if not v:
                return None
            try:
                return datetime.strptime(str(v)[:19], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                return None

        return Request(
            id         = row["id"],
            req_type   = row["req_type"]  or "Add",
            req_num    = row["req_num"]   or "",
            full_name  = row["full_name"] or "",
            emp_email  = row["emp_email"] or "",
            short_id   = row["short_id"]  or "",
            emp_num    = row["emp_num"]   or "",
            role       = row["role"]      or "",
            req_email  = row["req_email"] or "",
            app_name   = row["app_name"]  or "",
            ia_action  = row["ia_action"] or "Add",
            ia_codes   = row["ia_codes"]  or "",
            notes      = row["notes"]     or "",
            status     = row["status"]    or "Open",
            created_at = _dt(row["created_at"]),
            closed_at  = _dt(row["closed_at"]),
            due_date   = _dt(row["due_date"]),
        )

    def get_request_by_num(self, req_num: str) -> Optional[Request]:
        row = self.conn.execute(
            "SELECT * FROM requests WHERE req_num=? ORDER BY id DESC LIMIT 1",
            (req_num,)).fetchone()
        return self._row_to_request(row) if row else None

    def get_request_by_id(self, rid: int) -> Optional[Request]:
        row = self.conn.execute(
            "SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
        return self._row_to_request(row) if row else None

    def search_requests(self, term: str, limit: int = 50) -> list[Request]:
        pat = f"%{term}%"
        rows = self.conn.execute(
            "SELECT * FROM requests WHERE req_num LIKE ? OR full_name LIKE ? "
            "ORDER BY created_at DESC LIMIT ?",
            (pat, pat, limit)).fetchall()
        return [self._row_to_request(r) for r in rows]

    # All text columns searched when filter_col == "All Fields"
    _SEARCH_COLS = (
        "req_num", "full_name", "app_name", "ia_codes", "notes",
        "emp_email", "short_id", "emp_num", "role", "req_email",
        "status", "req_type",
    )

    def list_requests(
        self,
        filter_col:   Optional[str] = None,
        filter_val:   Optional[str] = None,
        overdue_only: bool          = False,
        limit:        int           = 200,
    ) -> list[Request]:
        col_map = {
            "Req #":         "req_num",
            "Date":          "created_at",
            "Employee Name": "full_name",
            "App":           "app_name",
            "Status":        "status",
        }
        conditions, params = [], []

        if filter_val and filter_col == "All Fields":
            # Each space-separated word must appear in at least one column.
            # Multiple words are ANDed: the record must contain ALL of them.
            for word in filter_val.split():
                word = word.strip()
                if not word:
                    continue
                word_clauses = " OR ".join(
                    f"{col} LIKE ?" for col in self._SEARCH_COLS)
                conditions.append(f"({word_clauses})")
                params.extend([f"%{word}%"] * len(self._SEARCH_COLS))
        elif filter_val and filter_col in col_map:
            conditions.append(f"{col_map[filter_col]} LIKE ?")
            params.append(f"%{filter_val}%")
        if overdue_only:
            # Use TRIM + LOWER so legacy data with whitespace/wrong case
            # is handled correctly in the DB comparison too.
            conditions.append(
                "LOWER(TRIM(status)) != 'closed' AND due_date IS NOT NULL "
                "AND due_date < datetime('now')")
        sql = "SELECT * FROM requests"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_request(r) for r in rows]

    def create_draft(self, req_num: str, req_type: str = "Add") -> int:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._tx() as c:
            c.execute(
                "INSERT INTO requests (req_type,req_num,status,created_at) VALUES(?,?,?,?)",
                (req_type, req_num, "Open", ts))
            rid = c.lastrowid
            c.execute(
                "INSERT INTO audit_log (request_id,timestamp,action) VALUES(?,?,?)",
                (rid, ts, "created"))
        return rid

    def save_request(self, req: Request, changed_fields: dict) -> int:
        ts     = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        status = req.status
        sla_h  = SLA_HOURS.get(req.req_type)

        def _due(existing_due):
            if existing_due:
                return existing_due.strftime("%Y-%m-%d %H:%M:%S")
            if sla_h and status != "Closed":
                return (datetime.now() + timedelta(hours=sla_h)).strftime(
                    "%Y-%m-%d %H:%M:%S")
            return None

        with self._tx() as c:
            if req.id:
                row = c.execute(
                    "SELECT closed_at, due_date FROM requests WHERE id=?",
                    (req.id,)).fetchone()
                old_closed = row["closed_at"] if row else None
                old_due    = row["due_date"]  if row else None
                new_closed = old_closed or (ts if status == "Closed" else None)

                # Build a temporary Request-like object for _due()
                _due_str = _due(
                    datetime.strptime(old_due[:19], "%Y-%m-%d %H:%M:%S")
                    if old_due else None)

                c.execute("""
                    UPDATE requests SET
                        req_type=?,req_num=?,full_name=?,emp_email=?,short_id=?,
                        emp_num=?,role=?,req_email=?,app_name=?,ia_action=?,
                        ia_codes=?,notes=?,status=?,closed_at=?,due_date=?
                    WHERE id=?
                """, (req.req_type, req.req_num, req.full_name, req.emp_email,
                      req.short_id, req.emp_num, req.role, req.req_email,
                      req.app_name, req.ia_action, req.ia_codes, req.notes,
                      status, new_closed, _due_str, req.id))

                action = "auto_saved" if not changed_fields else "updated"
                self._write_audit_entries(c, req.id, ts, action, changed_fields)
                return req.id
            else:
                c.execute("""
                    INSERT INTO requests
                        (req_type,req_num,full_name,emp_email,short_id,emp_num,
                         role,req_email,app_name,ia_action,ia_codes,notes,status,
                         created_at,closed_at,due_date)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (req.req_type, req.req_num, req.full_name, req.emp_email,
                      req.short_id, req.emp_num, req.role, req.req_email,
                      req.app_name, req.ia_action, req.ia_codes, req.notes,
                      status, ts,
                      ts if status == "Closed" else None,
                      _due(None)))
                rid = c.lastrowid
                c.execute(
                    "INSERT INTO audit_log (request_id,timestamp,action) VALUES(?,?,?)",
                    (rid, ts, "created"))
                self._write_audit_entries(c, rid, ts, "updated", changed_fields)
                return rid

    def _write_audit_entries(
        self, c: sqlite3.Connection, rid: int, ts: str,
        action: str, changed: dict,
    ) -> None:
        if not changed:
            c.execute(
                "INSERT INTO audit_log (request_id,timestamp,action) VALUES(?,?,?)",
                (rid, ts, action))
            return
        for fld, (old, new) in changed.items():
            c.execute(
                "INSERT INTO audit_log (request_id,timestamp,action,field,old_value,new_value) "
                "VALUES(?,?,?,?,?,?)",
                (rid, ts, action, fld, old, new))

    def get_audit_entries(self, request_id: int) -> list[AuditEntry]:
        rows = self.conn.execute(
            "SELECT * FROM audit_log WHERE request_id=? ORDER BY timestamp ASC",
            (request_id,)).fetchall()
        out = []
        for r in rows:
            out.append(AuditEntry(
                id         = r["id"],
                request_id = r["request_id"],
                timestamp  = r["timestamp"],
                action     = r["action"]    or "",
                field      = r["field"],
                old_value  = r["old_value"],
                new_value  = r["new_value"],
            ))
        return out

    # ── Templates ─────────────────────────────────────────────────────────────

    def list_templates(self) -> list[Template]:
        rows = self.conn.execute(
            "SELECT * FROM templates ORDER BY name").fetchall()
        return [Template(id=r["id"], name=r["name"], app_name=r["app_name"],
                         ia_codes=r["ia_codes"], notes=r["notes"]) for r in rows]

    def save_template(self, t: Template) -> None:
        with self._tx() as c:
            c.execute(
                "INSERT OR REPLACE INTO templates (name,app_name,ia_codes,notes) VALUES(?,?,?,?)",
                (t.name, t.app_name, t.ia_codes, t.notes))

    def delete_template(self, name: str) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM templates WHERE name=?", (name,))

    def list_email_templates(self) -> list[EmailTemplate]:
        rows = self.conn.execute(
            "SELECT * FROM email_templates ORDER BY name").fetchall()
        def _safe(row, key, default=""):
            try:
                return row[key] or default
            except IndexError:
                return default
        return [EmailTemplate(
            id=r["id"], name=r["name"], body=r["body"],
            template_type=_safe(r, "template_type", "standard"),
            items=_safe(r, "items", ""),
        ) for r in rows]

    def save_email_template(self, t: EmailTemplate) -> None:
        with self._tx() as c:
            c.execute(
                "INSERT OR REPLACE INTO email_templates "
                "(name,body,template_type,items) VALUES(?,?,?,?)",
                (t.name, t.body, t.template_type or "standard", t.items or ""))

    def delete_email_template(self, name: str) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM email_templates WHERE name=?", (name,))

    # ── KPI ───────────────────────────────────────────────────────────────────

    def kpi_data(self) -> dict:
        now = datetime.now()
        c   = self.conn

        today_n = c.execute(
            "SELECT COUNT(*) FROM requests "
            "WHERE LOWER(TRIM(status))='closed' AND date(closed_at)=?",
            (now.strftime("%Y-%m-%d"),)).fetchone()[0]

        week_n = c.execute(
            "SELECT COUNT(*) FROM requests WHERE LOWER(TRIM(status))='closed' "
            "AND strftime('%W-%Y',closed_at)=strftime('%W-%Y','now')"
        ).fetchone()[0]

        rows = c.execute(
            "SELECT created_at,closed_at FROM requests "
            "WHERE LOWER(TRIM(status))='closed' AND closed_at IS NOT NULL").fetchall()
        total, count = 0.0, 0
        for r in rows:
            try:
                t1 = datetime.strptime(str(r[0])[:19], "%Y-%m-%d %H:%M:%S")
                t2 = datetime.strptime(str(r[1])[:19], "%Y-%m-%d %H:%M:%S")
                total += (t2 - t1).total_seconds()
                count += 1
            except (ValueError, TypeError):
                pass
        avg_h   = (total / 3600 / count) if count else None
        avg_txt = (f"{round(avg_h, 1)}h" if avg_h is not None and avg_h < 48
                   else (f"{round(avg_h / 24, 1)}d" if avg_h is not None else "N/A"))

        overdue_n = c.execute(
            "SELECT COUNT(*) FROM requests "
            "WHERE LOWER(TRIM(status)) != 'closed' "
            "AND due_date IS NOT NULL AND due_date < datetime('now')"
        ).fetchone()[0]

        return {
            "today":   today_n,
            "week":    week_n,
            "avg":     avg_txt,
            "overdue": overdue_n,
        }

    # ── Autocomplete ──────────────────────────────────────────────────────────

    _AC_COLUMNS = frozenset({"role", "req_email", "app_name"})

    def autocomplete_data(self) -> dict:
        cache = {}
        for col in self._AC_COLUMNS:
            rows = self.conn.execute(
                f"SELECT DISTINCT {col} FROM requests "
                f"WHERE {col} IS NOT NULL AND {col}!='' ORDER BY {col}"
            ).fetchall()
            cache[col] = [r[0] for r in rows]

        label_cache  = defaultdict(Counter)
        bigram_cache = defaultdict(Counter)
        word_cache   = Counter()

        for (notes,) in self.conn.execute(
            "SELECT notes FROM requests WHERE notes IS NOT NULL"
        ).fetchall():
            if not notes:
                continue
            for line in notes.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if ":" in line:
                    colon = line.index(":")
                    lbl   = line[:colon].strip().lower()
                    val   = line[colon + 1:].strip()
                    if lbl and val:
                        label_cache[lbl][val] += 1
                words = re.findall(r"\b\w+\b", line.lower())
                for w in words:
                    word_cache[w] += 1
                for i in range(len(words) - 1):
                    bigram_cache[words[i]][words[i + 1]] += 1

        cache["_labels"]  = label_cache
        cache["_bigrams"] = bigram_cache
        cache["_words"]   = word_cache
        return cache

    def autofill_from_name(self, full_name: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT short_id,emp_num,emp_email FROM requests "
            "WHERE full_name=? ORDER BY id DESC LIMIT 1",
            (full_name,)).fetchone()
        if row:
            return {"short_id": row[0] or "", "emp_num": row[1] or "",
                    "emp_email": row[2] or ""}
        return None

    # ── Import from legacy DB ─────────────────────────────────────────────────

    def import_from_legacy(self, legacy_path: str) -> dict:
        """Merge records from an old requests_db.sqlite into this DB.

        Matching key: req_num.  If a record with the same req_num already
        exists here, it is skipped (no overwrite).  Returns a summary dict.
        """
        result = {"imported": 0, "skipped": 0, "errors": 0}
        try:
            src = sqlite3.connect(legacy_path)
            src.row_factory = sqlite3.Row
            rows = src.execute("SELECT * FROM requests ORDER BY id").fetchall()
        except sqlite3.Error as e:
            logger.error("Import: cannot open legacy DB: %s", e)
            result["errors"] += 1
            return result

        for row in rows:
            req_num = row["req_num"] if "req_num" in row.keys() else ""
            if not req_num:
                result["skipped"] += 1
                continue
            existing = self.get_request_by_num(req_num)
            if existing:
                result["skipped"] += 1
                continue
            try:
                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                with self._tx() as c:
                    c.execute("""
                        INSERT INTO requests
                            (req_type,req_num,full_name,emp_email,short_id,emp_num,
                             role,req_email,app_name,ia_action,ia_codes,notes,status,
                             created_at,closed_at,due_date)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """, (
                        self._safe(row, "req_type",  "Add"),
                        req_num,
                        self._safe(row, "full_name"),
                        self._safe(row, "emp_email"),
                        self._safe(row, "short_id"),
                        self._safe(row, "emp_num"),
                        self._safe(row, "role"),
                        self._safe(row, "req_email"),
                        self._safe(row, "app_name"),
                        self._safe(row, "ia_action", "Add"),
                        self._safe(row, "ia_codes"),
                        self._safe(row, "notes"),
                        self._safe(row, "status", "Open"),
                        self._safe(row, "created_at", ts),
                        self._safe(row, "closed_at"),
                        self._safe(row, "due_date"),
                    ))
                    rid = c.lastrowid

                    # Convert legacy audit_log text into structured entries
                    old_log = self._safe(row, "audit_log")
                    if old_log:
                        for line in old_log.splitlines():
                            line = line.strip()
                            if not line:
                                continue
                            c.execute(
                                "INSERT INTO audit_log "
                                "(request_id,timestamp,action,new_value) VALUES(?,?,?,?)",
                                (rid, ts, "legacy", line))
                result["imported"] += 1
            except Exception as e:
                logger.warning("Import: failed for req_num=%s: %s", req_num, e)
                result["errors"] += 1

        # Import templates — INSERT OR REPLACE so your old templates always
        # win over the seeded defaults (Option A: your data > shipped defaults).
        try:
            for row in src.execute("SELECT * FROM templates").fetchall():
                try:
                    with self._tx() as c:
                        c.execute(
                            "INSERT OR REPLACE INTO templates (name,app_name,ia_codes,notes) "
                            "VALUES(?,?,?,?)",
                            (row["name"], row["app_name"] or "",
                             row["ia_codes"] or "", row["notes"] or ""))
                except Exception:
                    pass
            for row in src.execute("SELECT * FROM email_templates").fetchall():
                try:
                    with self._tx() as c:
                        c.execute(
                            "INSERT OR REPLACE INTO email_templates (name,body) VALUES(?,?)",
                            (row["name"], row["body"] or ""))
                except Exception:
                    pass
        except Exception as e:
            logger.warning("Import: could not import templates: %s", e)

        src.close()
        return result

    @staticmethod
    def _safe(row: sqlite3.Row, col: str, default: str = "") -> str:
        try:
            v = row[col]
            return str(v) if v is not None else default
        except (IndexError, KeyError):
            return default

    # ── Snippets ──────────────────────────────────────────────────────────────

    def list_snippets(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, title, content, sort_order FROM snippets "
            "ORDER BY sort_order, title"
        ).fetchall()
        return [{"id": r["id"], "title": r["title"],
                 "content": r["content"], "sort_order": r["sort_order"]}
                for r in rows]

    def save_snippet(self, title: str, content: str,
                     sort_order: int = 0, snippet_id: Optional[int] = None) -> None:
        with self._tx() as c:
            if snippet_id:
                c.execute(
                    "UPDATE snippets SET title=?, content=?, sort_order=? WHERE id=?",
                    (title, content, sort_order, snippet_id))
            else:
                c.execute(
                    "INSERT OR REPLACE INTO snippets (title,content,sort_order) "
                    "VALUES(?,?,?)",
                    (title, content, sort_order))

    def delete_snippet(self, snippet_id: int) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM snippets WHERE id=?", (snippet_id,))

    # ── Duplicate / open-request detection ───────────────────────────────────

    def find_open_for_employee(
        self,
        full_name: str = "",
        emp_num:   str = "",
        exclude_id: Optional[int] = None,
    ) -> list[Request]:
        """Return non-Closed requests matching full_name OR emp_num,
        excluding the current record so we don't warn about itself."""
        name_parts, params = [], []
        if full_name.strip():
            name_parts.append("full_name = ?")
            params.append(full_name.strip())
        if emp_num.strip():
            name_parts.append("emp_num = ?")
            params.append(emp_num.strip())
        if not name_parts:
            return []
        sql = ("SELECT * FROM requests WHERE LOWER(TRIM(status)) != 'closed' "
               f"AND ({' OR '.join(name_parts)})")
        if exclude_id:
            sql += " AND id != ?"
            params.append(exclude_id)
        sql += " ORDER BY created_at DESC LIMIT 10"
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_request(r) for r in rows]

    # ── Data validation & repair ──────────────────────────────────────────────

    _VALID_STATUSES = {"Open", "In Progress", "Pending", "Closed"}

    def find_inconsistencies(self) -> list[dict]:
        """Scan every request and return a list of issue dicts.

        Each dict has keys:
          request   – the Request object
          issues    – list of (code, description) tuples
          fixes     – dict of field -> suggested_value (auto-fixable items)
        """
        results = []
        rows = self.conn.execute(
            "SELECT * FROM requests ORDER BY created_at DESC"
        ).fetchall()
        for row in rows:
            req    = self._row_to_request(row)
            issues = []
            fixes  = {}

            # 1. Non-standard or whitespace-padded status
            raw_status = str(row["status"] or "")
            if raw_status != raw_status.strip():
                issues.append(("status_whitespace",
                    f"Status has leading/trailing whitespace: {raw_status!r}"))
                fixes["status"] = raw_status.strip() or "Open"
            elif raw_status.strip() not in self._VALID_STATUSES:
                issues.append(("status_invalid",
                    f"Status is not a standard value: {raw_status!r}"))
                fixes["status"] = "Open"

            # 2. Closed record without closed_at timestamp
            eff_status = raw_status.strip().lower()
            if eff_status == "closed" and not req.closed_at:
                issues.append(("closed_at_missing",
                    "Status is Closed but closed_at is empty (causes SLA artefacts)"))
                ts = req.created_at or datetime.now()
                fixes["closed_at"] = ts.strftime("%Y-%m-%d %H:%M:%S")

            # 3. Non-closed record with past due_date but NULL closed_at
            if eff_status != "closed" and req.due_date:
                if req.due_date < datetime.now() and not req.closed_at:
                    issues.append(("overdue_open",
                        "Request is overdue and still open"))

            # 4. Empty required-ish fields
            if not req.full_name.strip():
                issues.append(("empty_full_name", "Full Name is empty"))
            if not req.app_name.strip():
                issues.append(("empty_app_name", "Application Name is empty"))

            if issues:
                results.append({
                    "request": req,
                    "issues":  issues,
                    "fixes":   fixes,
                })
        return results

    def repair_record(self, req_id: int, field_values: dict) -> None:
        """Apply a dict of {field: value} corrections to a single record."""
        if not field_values:
            return
        allowed = {
            "status", "full_name", "app_name", "emp_email", "short_id",
            "emp_num", "role", "req_email", "ia_action", "ia_codes",
            "notes", "closed_at", "due_date", "req_type",
        }
        safe = {k: v for k, v in field_values.items() if k in allowed}
        if not safe:
            return
        set_clause = ", ".join(f"{k}=?" for k in safe)
        with self._tx() as c:
            c.execute(
                f"UPDATE requests SET {set_clause} WHERE id=?",
                list(safe.values()) + [req_id])
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            c.execute(
                "INSERT INTO audit_log (request_id,timestamp,action,new_value) "
                "VALUES(?,?,?,?)",
                (req_id, ts, "repaired",
                 "; ".join(f"{k}={v!r}" for k, v in safe.items())))

    def repair_all_auto(self) -> int:
        """Apply all auto-fixable corrections. Returns the number of records fixed."""
        fixed = 0
        for item in self.find_inconsistencies():
            if item["fixes"]:
                self.repair_record(item["request"].id, item["fixes"])
                fixed += 1
        return fixed

    # ── Import preview / validation ───────────────────────────────────────────

    def preview_import(self, legacy_path: str) -> dict:
        """Read a legacy DB and return a validation report WITHOUT importing.

        Returns a dict:
          rows        – list of row-level dicts (req_num, full_name, app_name,
                        status, created_at, will_import, issues)
          total       – total record count in legacy DB
          importable  – records that will be inserted (new req_num)
          skipped     – records that already exist in this DB
          warnings    – records with data quality issues (can still import)
        """
        try:
            src = sqlite3.connect(legacy_path)
            src.row_factory = sqlite3.Row
        except sqlite3.Error as e:
            return {"error": str(e)}

        try:
            raw_rows = src.execute(
                "SELECT * FROM requests ORDER BY created_at DESC"
            ).fetchall()
        except sqlite3.Error as e:
            src.close()
            return {"error": f"Cannot read requests table: {e}"}

        rows_out = []
        importable = skipped = warnings = 0

        for row in raw_rows:
            req_num    = self._safe(row, "req_num")
            full_name  = self._safe(row, "full_name")
            app_name   = self._safe(row, "app_name")
            status     = self._safe(row, "status", "Open")
            created_at = self._safe(row, "created_at")

            # Will this row be imported?
            exists = bool(
                self.conn.execute(
                    "SELECT 1 FROM requests WHERE req_num=? LIMIT 1",
                    (req_num,)
                ).fetchone()
            ) if req_num else False

            row_issues = []
            if not req_num:
                row_issues.append("Missing Request #")
            if not full_name:
                row_issues.append("Empty Full Name")
            if not app_name:
                row_issues.append("Empty App Name")
            raw_s = (status or "").strip()
            if raw_s and raw_s not in self._VALID_STATUSES:
                row_issues.append(f"Non-standard status: {raw_s!r}")

            if exists:
                skipped += 1
            else:
                importable += 1
            if row_issues:
                warnings += 1

            rows_out.append({
                "req_num":    req_num or "(empty)",
                "full_name":  full_name,
                "app_name":   app_name,
                "status":     status,
                "created_at": created_at[:16] if created_at else "",
                "will_import": not exists and bool(req_num),
                "issues":     row_issues,
            })

        src.close()
        return {
            "rows":       rows_out,
            "total":      len(raw_rows),
            "importable": importable,
            "skipped":    skipped,
            "warnings":   warnings,
        }

    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error as e:
            logger.warning("DB close error: %s", e)

"""The database: one SQLite file. Tables and the small helpers that read and write them."""
import datetime
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id            INTEGER PRIMARY KEY,
    folder        TEXT UNIQUE NOT NULL,   -- the job's "00. Draftwright" folder
    name          TEXT NOT NULL,
    address       TEXT DEFAULT '',
    client        TEXT DEFAULT '',
    jurisdiction  TEXT DEFAULT '',
    phase         TEXT DEFAULT '',
    last_movement TEXT DEFAULT '',        -- YYYY-MM-DD
    needs_review  TEXT DEFAULT '',        -- what the import could not read with confidence
    has_log       INTEGER DEFAULT 1,
    imported_at   TEXT DEFAULT '',
    overrides     TEXT DEFAULT ''         -- comma list of fields typed by hand; import never overwrites them
);
CREATE TABLE IF NOT EXISTS open_items (
    id         INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source     TEXT NOT NULL DEFAULT 'manual',   -- 'import' or 'manual'
    kind       TEXT NOT NULL DEFAULT 'open',     -- 'open', 'waiting', 'next'
    text       TEXT NOT NULL,
    waiting_on TEXT DEFAULT '',
    blocking   INTEGER DEFAULT 0,
    opened     TEXT DEFAULT '',
    closed     TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS permits (
    id          INTEGER PRIMARY KEY,
    project_id  INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    number      TEXT DEFAULT '',
    agency      TEXT DEFAULT '',
    kind        TEXT DEFAULT '',          -- building, grading, planning, fire...
    status      TEXT DEFAULT '',          -- not submitted, in plan check, corrections, approved, issued, finaled
    submitted   TEXT DEFAULT '',
    issued      TEXT DEFAULT '',
    expires     TEXT DEFAULT '',
    fees_total  REAL DEFAULT 0,
    fees_paid   REAL DEFAULT 0,
    notes       TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS key_dates (
    id         INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source     TEXT NOT NULL DEFAULT 'manual',
    label      TEXT NOT NULL,
    date       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sheets (
    id           INTEGER PRIMARY KEY,
    project_id   INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    sheet        TEXT NOT NULL,
    title        TEXT DEFAULT '',
    status       TEXT DEFAULT '',
    last_revised TEXT DEFAULT ''
);
"""

EDITABLE_PROJECT_FIELDS = ("name", "address", "client", "jurisdiction", "phase", "last_movement")
PERMIT_FIELDS = ("number", "agency", "kind", "status", "submitted", "issued", "expires", "fees_total", "fees_paid", "notes")
ITEM_FIELDS = ("kind", "text", "waiting_on", "blocking", "opened", "closed")
DATE_FIELDS = ("label", "date")


def connect(path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con


def today():
    return datetime.date.today()


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def project_summary(con, p, on=None):
    """One dashboard row for a project."""
    on = on or today()
    pid = p["id"]
    items = rows(con.execute("SELECT * FROM open_items WHERE project_id=? AND closed=''", (pid,)))
    open_items = [i for i in items if i["kind"] == "open"]
    waiting = [i for i in items if i["kind"] == "waiting"]
    nxt = [i for i in items if i["kind"] == "next"]
    dates = rows(con.execute(
        "SELECT label, date FROM key_dates WHERE project_id=? AND date>=? ORDER BY date", (pid, on.isoformat())))
    permits = rows(con.execute("SELECT * FROM permits WHERE project_id=? ORDER BY id", (pid,)))
    sheets = rows(con.execute("SELECT status FROM sheets WHERE project_id=?", (pid,)))
    days = None
    if p["last_movement"]:
        try:
            days = (on - datetime.date.fromisoformat(p["last_movement"])).days
        except ValueError:
            pass
    sheet_counts = {}
    for s in sheets:
        key = sheet_status_key(s["status"])
        sheet_counts[key] = sheet_counts.get(key, 0) + 1
    return {
        "id": pid,
        "project": p["name"],
        "address": p["address"],
        "phase": p["phase"],
        "last_movement": p["last_movement"],
        "days_since_movement": days,
        "waiting_on": [w["text"] for w in waiting],
        "blocking_items": [i["text"] for i in open_items if i["blocking"]],
        "open_items": len(open_items),
        "next_step": nxt[0]["text"] if nxt else "",
        "next_date": dates[0] if dates else None,
        "permits": [{"number": x["number"], "agency": x["agency"], "status": x["status"],
                     "fees_owed": round((x["fees_total"] or 0) - (x["fees_paid"] or 0), 2)} for x in permits],
        "sheets": sheet_counts,
        "has_log": bool(p["has_log"]),
        "needs_review": [n for n in p["needs_review"].split(" | ") if n],
    }


def sheet_status_key(status):
    s = (status or "").upper()
    # The tracker's status cell starts with the current status; older history follows it.
    for key in ("REOPENED", "READY FOR REVIEW", "IN PROGRESS", "NOT STARTED", "SUPERSEDED", "APPROVED"):
        if s.startswith(key):
            return key.lower()
    return "other"


def dashboard(con, on=None):
    """Every project, most in need of attention first."""
    out = [project_summary(con, p, on) for p in con.execute("SELECT * FROM projects")]

    def rank(r):
        days = r["days_since_movement"]
        return (-len(r["blocking_items"]), -(days if days is not None else 99999), r["project"].lower())
    out.sort(key=rank)
    return out


def project_detail(con, pid):
    p = con.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        return None
    d = dict(p)
    d["summary"] = project_summary(con, p)
    for table, order in (("open_items", "closed, kind, id"), ("permits", "id"),
                         ("key_dates", "date"), ("sheets", "id")):
        d[table] = rows(con.execute(f"SELECT * FROM {table} WHERE project_id=? ORDER BY {order}", (pid,)))
    return d

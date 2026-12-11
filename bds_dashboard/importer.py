"""Reads each job's "00. Draftwright" folder and loads what it finds into the database.

Only jobs whose PROJECT.md names Bennett Design Studio are imported.
Anything the import cannot read with confidence is listed under needs_review, never guessed.
Rows typed by hand (permits, manual items and dates, overridden fields) are never touched.
"""
import datetime
import os
import re

FIRM = "Bennett Design Studio"
WORKSPACE = "00. Draftwright"
DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
SKIP_DIRS = {"archive", "communications", "generators", "reports", "standards", "node_modules", "__pycache__"}


# ---------- reading markdown ----------

def read(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def sections(text):
    """[(heading, body)] for every ## heading, in order."""
    parts = re.split(r"^##\s+(.*)$", text, flags=re.M)
    return [(parts[i].strip(), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def find_section(text, *names):
    for heading, body in sections(text):
        h = heading.lower()
        if any(h.startswith(n.lower()) for n in names):
            return body
    return ""


def bullets(body):
    """Top-level list lines (- item or 1. item), without the marker."""
    out = []
    for line in body.splitlines():
        m = re.match(r"^(?:-|\*|\d+\.)\s+(.*\S)", line)
        if m:
            out.append(m.group(1).strip())
    return out


def bold_field(text, name):
    """Value of a line like '- **Name:** value'."""
    m = re.search(r"^\s*-\s*\*\*" + re.escape(name) + r"[^*]*\*\*\s*(.*)$", text, re.M | re.I)
    return m.group(1).strip() if m else ""


def plain_field(text, name):
    """Value of a line like '- Name: value' (the plugin's Handoff Log template)."""
    m = re.search(r"^\s*-\s*" + re.escape(name) + r"\s*:\s*(.*)$", text, re.M | re.I)
    return m.group(1).strip() if m else ""


def tables(text, must_have):
    """Markdown tables whose header has the given columns, in file order.

    Each is (rows as dicts, superseded) where superseded is True when the text between the
    last ## heading and the table carries a "> ... SUPERSEDED" banner (a record-only table).
    """
    out, cur, lead = [], [], []
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            cur.append(line)
            continue
        if cur:
            header = [c.strip().lower() for c in cur[0].strip().strip("|").split("|")]
            if all(any(k in h for h in header) for k in must_have) and len(cur) > 2:
                rows = []
                for r in cur[2:]:
                    cells = [c.strip() for c in r.strip().strip("|").split("|")]
                    if any(cells):
                        rows.append(dict(zip(header, cells)))
                superseded = any(l.startswith(">") and "SUPERSEDED" in l.upper() for l in lead)
                out.append((rows, superseded))
            cur = []
        if line.startswith("## "):
            lead = []
        lead.append(line)
    return out


def last_table(text, must_have):
    found = tables(text, must_have)
    return found[-1][0] if found else []


def sheet_list(tracker):
    """Current sheet list: every live sheet table merged in order, later rows winning."""
    merged = {}
    for rows, superseded in tables(tracker, ("sheet", "status")):
        if superseded:
            continue
        for r in rows:
            key = r.get("sheet", "")
            if key:
                merged.setdefault(key, {}).update({k: v for k, v in r.items() if v})
    return list(merged.values())


# ---------- one job ----------

def is_bennett(project_md):
    return FIRM.lower() in project_md.lower()


def parse_job(ws_dir, on=None):
    """Everything the import can read from one 00. Draftwright folder."""
    on = on or datetime.date.today()
    project_md = read(os.path.join(ws_dir, "PROJECT.md"))
    handoff = read(os.path.join(ws_dir, "SESSION_HANDOFF.md")) or read(os.path.join(ws_dir, "HANDOFF-LOG.md"))
    decisions = read(os.path.join(ws_dir, "DECISIONS_LOG.md"))
    tracker = read(os.path.join(ws_dir, "SHEET_TRACKER.md"))
    review = []

    job_dir = os.path.dirname(ws_dir)
    m = re.search(r"^#\s*(?:Project\s*[–—-]\s*)?(.+)$", project_md, re.M)
    name = m.group(1).strip() if m else os.path.basename(job_dir)

    address = bold_field(project_md, "Address")
    client = bold_field(project_md, "Owner") or bold_field(project_md, "Client")
    jurisdiction = bold_field(project_md, "Jurisdiction")
    for label, val in (("address", address), ("client", client), ("jurisdiction", jurisdiction)):
        if not val:
            review.append(f"{label} not found in PROJECT.md")

    # Phase: only when a log states it. Never inferred.
    phase = plain_field(handoff, "Phase") or bold_field(project_md, "Phase")
    if not phase:
        review.append("phase not stated in the logs; set it by hand")

    # Last movement: the latest of the log files' save dates and the latest dated decision.
    stamps = []
    for fn in ("SESSION_HANDOFF.md", "HANDOFF-LOG.md", "DECISIONS_LOG.md", "SHEET_TRACKER.md", "PROJECT.md", "CAD_NOTES.md"):
        p = os.path.join(ws_dir, fn)
        if os.path.exists(p):
            stamps.append(datetime.date.fromtimestamp(os.path.getmtime(p)))
    for heading, _ in sections(decisions):
        d = DATE_RE.search(heading)
        if d:
            try:
                stamps.append(datetime.date.fromisoformat(d.group(1)))
            except ValueError:
                pass
    stamps = [s for s in stamps if s <= on]
    last_movement = max(stamps).isoformat() if stamps else ""

    items = []
    # Open items: the freeform "Open ... items" section, or the template's Open Items table.
    open_body = find_section(handoff, "Open [VERIFY] items", "Open items")
    table = last_table(open_body, must_have=("item",)) if open_body else []
    if table:
        for r in table:
            closed = next((v for k, v in r.items() if "closed" in k), "")
            if closed and closed not in ("-", "—"):
                continue
            text = next((v for k, v in r.items() if "item" in k), "")
            blk = next((v for k, v in r.items() if "blocking" in k), "")
            items.append({"kind": "open", "text": text,
                          "blocking": int(blk.lower().startswith(("y", "block")))})
    else:
        for b in bullets(open_body):
            items.append({"kind": "open", "text": b, "blocking": int("BLOCKING" in b.upper())})

    # Waiting on: a "Waiting on" section, or the template's "- Waiting on:" line.
    waiting = bullets(find_section(handoff, "Waiting on"))
    if not waiting:
        w = plain_field(handoff, "Waiting on")
        waiting = [w] if w else []
    for w in waiting:
        for part in [p.strip() for p in w.split(";") if p.strip()]:
            items.append({"kind": "waiting", "text": part, "blocking": 0})
    holds = plain_field(handoff, "Holds / blockers")
    if holds and holds.lower() not in ("none", "-", "—", "n/a"):
        items.append({"kind": "open", "text": holds, "blocking": 1})

    for n in bullets(find_section(handoff, "Next actions", "Next steps")) or \
            [x for x in [plain_field(handoff, "Next steps (in order)") or plain_field(handoff, "Next steps")] if x]:
        items.append({"kind": "next", "text": n, "blocking": 0})

    # Upcoming dates mentioned in the waiting / next sections.
    dates = []
    for it in items:
        if it["kind"] in ("waiting", "next"):
            for d in DATE_RE.findall(it["text"]):
                try:
                    if datetime.date.fromisoformat(d) >= on:
                        dates.append({"label": it["text"][:80], "date": d})
                except ValueError:
                    pass

    sheets = []
    for r in sheet_list(tracker):
        sheets.append({"sheet": r.get("sheet", ""), "title": r.get("title", ""),
                       "status": r.get("status", ""), "last_revised": r.get("last revised", "")})

    if not handoff:
        review.append("no SESSION_HANDOFF.md")
    return {
        "folder": ws_dir, "name": name, "address": address, "client": client,
        "jurisdiction": jurisdiction, "phase": phase, "last_movement": last_movement,
        "needs_review": " | ".join(review), "has_log": 1, "items": items,
        "dates": dates, "sheets": sheets,
    }


# ---------- finding jobs ----------

def find_workspaces(root, max_depth=4):
    """Every '00. Draftwright' folder under root (job folders sit at <root>/<year>/<job>/)."""
    root = os.path.abspath(root)
    base = root.rstrip(os.sep).count(os.sep)
    for dp, dirs, _ in os.walk(root):
        depth = dp.count(os.sep) - base
        if os.path.basename(dp) == WORKSPACE:
            dirs[:] = []
            yield dp
            continue
        if depth >= max_depth:
            dirs[:] = []
        dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in SKIP_DIRS]


def run_import(con, roots, on=None):
    """Scan the roots and update the database. Returns a short report."""
    report = {"imported": [], "skipped_not_bennett": [], "missing_project_md": []}
    for root in roots:
        for ws in find_workspaces(root):
            pmd = read(os.path.join(ws, "PROJECT.md"))
            if not pmd:
                report["missing_project_md"].append(ws)
                continue
            if not is_bennett(pmd):
                report["skipped_not_bennett"].append(ws)
                continue
            save_job(con, parse_job(ws, on))
            report["imported"].append(ws)
    con.commit()
    return report


def save_job(con, job):
    now = datetime.datetime.now().isoformat(timespec="seconds")
    row = con.execute("SELECT id, overrides FROM projects WHERE folder=?", (job["folder"],)).fetchone()
    fields = ("name", "address", "client", "jurisdiction", "phase", "last_movement", "needs_review", "has_log")
    if row:
        pid = row["id"]
        manual = {f for f in (row["overrides"] or "").split(",") if f}
        upd = [f for f in fields if f not in manual]
        con.execute(f"UPDATE projects SET {', '.join(f + '=?' for f in upd)}, imported_at=? WHERE id=?",
                    [job[f] for f in upd] + [now, pid])
    else:
        cur = con.execute(
            f"INSERT INTO projects (folder, {', '.join(fields)}, imported_at) VALUES (?, {', '.join('?' * len(fields))}, ?)",
            [job["folder"]] + [job[f] for f in fields] + [now])
        pid = cur.lastrowid
    # Imported rows are replaced each time; manual rows stay.
    con.execute("DELETE FROM open_items WHERE project_id=? AND source='import'", (pid,))
    con.execute("DELETE FROM key_dates WHERE project_id=? AND source='import'", (pid,))
    con.execute("DELETE FROM sheets WHERE project_id=?", (pid,))
    for it in job["items"]:
        con.execute("INSERT INTO open_items (project_id, source, kind, text, blocking) VALUES (?, 'import', ?, ?, ?)",
                    (pid, it["kind"], it["text"], it["blocking"]))
    for d in job["dates"]:
        con.execute("INSERT INTO key_dates (project_id, source, label, date) VALUES (?, 'import', ?, ?)",
                    (pid, d["label"], d["date"]))
    for s in job["sheets"]:
        con.execute("INSERT INTO sheets (project_id, sheet, title, status, last_revised) VALUES (?, ?, ?, ?, ?)",
                    (pid, s["sheet"], s["title"], s["status"], s["last_revised"]))
    return pid

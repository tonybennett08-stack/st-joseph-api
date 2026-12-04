"""Tests use made-up jobs only; no client files are kept in the repository."""
import datetime
import json
import os
import tempfile
import textwrap
import unittest

from bds_dashboard import db, importer, server

TODAY = datetime.date(2026, 12, 4)

FREEFORM_PROJECT = """# Project – Sample Chapel (Test Parish)
## Project
- **Address / APN:** 1 Sample Road
- **Owner:** Test Parish
- **Jurisdiction:** Sample County
- **Preparer on the title block:** Bennett Design Studio
"""
FREEFORM_HANDOFF = """# Session Handoff
## Status
- IN PROGRESS: review
## Open [VERIFY] items
- Code basis (DESIGN-BLOCKING for the cover sheet).
- Which area convention goes on the cover sheet.
## Waiting on the user / others
- Choice of the next sheet; structural engineer reply by 2026-12-20.
## Next actions
1. Build the roof plan.
2. Get two contractor quotes.
"""
DECISIONS = """# Decisions
## 2026-10-28 (concept)
- x
## 2026-11-10
- y
"""
TRACKER = """# Sheet Tracker
> **OLD SCHEME SUPERSEDED.** kept for the record.

| Sheet | Title | Status | Last revised |
|---|---|---|---|
| A2.1 | Old enlarged plan | NOT STARTED | |

## New set
| Sheet | Title | Status | Last revised |
|---|---|---|---|
| A1.0 | Site plan | APPROVED 2026-10-28 | 2026-10-28 |
| A2.0 | Floor plan | REOPENED 2026-11-10 | 2026-11-10 |

## Later revision
| Sheet | Title | Status | Revision |
|---|---|---|---|
| A2.0 | FLOOR PLAN | READY FOR REVIEW | R6 |
"""
TEMPLATE_HANDOFF = """# Project Handoff Log — 9 Template Lane ADU
## Current Status
- Phase: Plan check
- Last updated: 2026-11-01, by Tony
- Next steps (in order): respond to corrections
- Waiting on: City plan checker for round 1 comments, since 2026-10-15
- Holds / blockers: none
## Open Items
| # | Item | Blocking | Closed |
|---|---|---|---|
| 1 | Title 24 report | yes | |
| 2 | Soils letter | no | 2026-10-20 |
| 3 | Door schedule | no | |
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(textwrap.dedent(text))


def set_mtime(path, day):
    t = datetime.datetime.combine(day, datetime.time(12)).timestamp()
    os.utime(path, (t, t))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        ws = os.path.join(self.root, "2026", "02. Sample Chapel", "00. Draftwright")
        write(os.path.join(ws, "PROJECT.md"), FREEFORM_PROJECT)
        write(os.path.join(ws, "SESSION_HANDOFF.md"), FREEFORM_HANDOFF)
        write(os.path.join(ws, "DECISIONS_LOG.md"), DECISIONS)
        write(os.path.join(ws, "SHEET_TRACKER.md"), TRACKER)
        for fn in os.listdir(ws):
            set_mtime(os.path.join(ws, fn), datetime.date(2026, 11, 20))
        self.chapel_ws = ws

        ws2 = os.path.join(self.root, "2026", "03. Template ADU", "00. Draftwright")
        write(os.path.join(ws2, "PROJECT.md"), "# Project – 9 Template Lane ADU\n- Whose storage: this firm (Bennett Design Studio)\n")
        write(os.path.join(ws2, "HANDOFF-LOG.md"), TEMPLATE_HANDOFF)
        for fn in os.listdir(ws2):
            set_mtime(os.path.join(ws2, fn), datetime.date(2026, 11, 1))

        ws3 = os.path.join(self.root, "2026", "04. Other Firm Job", "00. Draftwright")
        write(os.path.join(ws3, "PROJECT.md"), "# Project – Other\n- Whose storage: Via Rosa Design Studio\n")
        write(os.path.join(ws3, "SESSION_HANDOFF.md"), FREEFORM_HANDOFF)
        self.other_ws = ws3

        self.con = db.connect(":memory:")
        self.report = importer.run_import(self.con, [self.root], on=TODAY)

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def row(self, name):
        return next(r for r in db.dashboard(self.con, TODAY) if r["project"] == name)


class ImportTests(Base):
    def test_only_bennett_jobs_imported(self):
        self.assertEqual(len(self.report["imported"]), 2)
        self.assertEqual(self.report["skipped_not_bennett"], [self.other_ws])
        names = {r["project"] for r in db.dashboard(self.con, TODAY)}
        self.assertEqual(names, {"Sample Chapel (Test Parish)", "9 Template Lane ADU"})

    def test_freeform_handoff(self):
        r = self.row("Sample Chapel (Test Parish)")
        self.assertEqual(r["address"], "1 Sample Road")
        self.assertEqual(r["last_movement"], "2026-11-20")
        self.assertEqual(r["days_since_movement"], 14)
        self.assertEqual(r["open_items"], 2)
        self.assertEqual(len(r["blocking_items"]), 1)
        self.assertEqual(r["waiting_on"], ["Choice of the next sheet", "structural engineer reply by 2026-12-20."])
        self.assertEqual(r["next_step"], "Build the roof plan.")
        self.assertEqual(r["next_date"]["date"], "2026-12-20")
        self.assertIn("phase not stated in the logs; set it by hand", r["needs_review"])

    def test_sheet_tracker_merges_live_tables_and_skips_superseded(self):
        r = self.row("Sample Chapel (Test Parish)")
        self.assertEqual(r["sheets"], {"approved": 1, "ready for review": 1})
        pid = r["id"]
        sheets = {s["sheet"]: s for s in db.project_detail(self.con, pid)["sheets"]}
        self.assertNotIn("A2.1", sheets)
        self.assertEqual(sheets["A2.0"]["last_revised"], "2026-11-10")

    def test_template_handoff(self):
        r = self.row("9 Template Lane ADU")
        self.assertEqual(r["phase"], "Plan check")
        self.assertEqual(r["open_items"], 2)  # the closed soils letter is left out
        self.assertEqual(r["blocking_items"], ["Title 24 report"])
        self.assertEqual(r["waiting_on"], ["City plan checker for round 1 comments, since 2026-10-15"])
        self.assertEqual(r["next_step"], "respond to corrections")

    def test_dashboard_order_blockers_then_oldest(self):
        order = [r["project"] for r in db.dashboard(self.con, TODAY)]
        # both have one blocker; the ADU has gone longer without movement
        self.assertEqual(order, ["9 Template Lane ADU", "Sample Chapel (Test Parish)"])


class ApiTests(Base):
    def call(self, method, path, body=None):
        code, payload = server.route(self.con, method, path, lambda: body or {}, [self.root])
        self.con.commit()
        return code, json.loads(json.dumps(payload, default=str))

    def test_permit_and_fees(self):
        pid = self.row("9 Template Lane ADU")["id"]
        code, p = self.call("POST", f"/api/projects/{pid}/permits",
                            {"number": "BLD-2026-0412", "agency": "City", "status": "in plan check",
                             "fees_total": 4200, "fees_paid": 1500})
        self.assertEqual(code, 201)
        self.assertEqual(self.row("9 Template Lane ADU")["permits"][0]["fees_owed"], 2700)
        code, _ = self.call("PATCH", f"/api/permits/{p['id']}", {"fees_paid": 4200})
        self.assertEqual(self.row("9 Template Lane ADU")["permits"][0]["fees_owed"], 0)

    def test_manual_rows_and_overrides_survive_reimport(self):
        pid = self.row("Sample Chapel (Test Parish)")["id"]
        self.call("PATCH", f"/api/projects/{pid}", {"phase": "Design development"})
        self.call("POST", f"/api/projects/{pid}/items", {"text": "Call the parish", "blocking": 1})
        self.call("POST", f"/api/projects/{pid}/dates", {"label": "Parish meeting", "date": "2026-12-10"})
        importer.run_import(self.con, [self.root], on=TODAY)
        r = self.row("Sample Chapel (Test Parish)")
        self.assertEqual(r["phase"], "Design development")
        self.assertIn("Call the parish", r["blocking_items"])
        self.assertEqual(r["next_date"]["label"], "Parish meeting")

    def test_close_item(self):
        pid = self.row("9 Template Lane ADU")["id"]
        _, it = self.call("POST", f"/api/projects/{pid}/items", {"text": "Send fee check"})
        self.call("PATCH", f"/api/items/{it['id']}", {"closed": "2026-12-04"})
        self.assertEqual(self.row("9 Template Lane ADU")["open_items"], 2)

    def test_manual_project_without_log(self):
        code, d = self.call("POST", "/api/projects", {"name": "Quinn Sunroom", "phase": "Proposal"})
        self.assertEqual(code, 201)
        self.assertFalse(d["summary"]["has_log"])

    def test_bad_requests(self):
        pid = self.row("9 Template Lane ADU")["id"]
        with self.assertRaises(server.BadRequest):
            self.call("PATCH", f"/api/projects/{pid}", {"folder": "x"})
        with self.assertRaises(server.BadRequest):
            self.call("POST", f"/api/projects/{pid}/items", {})
        self.assertEqual(self.call("GET", "/api/projects/999")[0], 404)


if __name__ == "__main__":
    unittest.main()

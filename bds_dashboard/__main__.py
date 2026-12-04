"""Command line:  python -m bds_dashboard <command>

  import   re-read every job's "00. Draftwright" folder
  show     print the dashboard as a table
  serve    start the JSON service on this computer
"""
import argparse
import json
import os

from . import db, importer, server

DEFAULT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard.db")


def show(con):
    rows = db.dashboard(con)
    if not rows:
        print("No projects yet. Run:  python -m bds_dashboard import --root <projects folder>")
        return
    print(f"{'Project':38} {'Phase':16} {'Days':>4} {'Blk':>3} {'Open':>4}  Waiting on")
    for r in rows:
        days = "?" if r["days_since_movement"] is None else r["days_since_movement"]
        wait = "; ".join(r["waiting_on"])[:70] or ("(no log)" if not r["has_log"] else "")
        print(f"{r['project'][:38]:38} {(r['phase'] or '(not set)')[:16]:16} {days:>4} "
              f"{len(r['blocking_items']):>3} {r['open_items']:>4}  {wait}")
        if r["next_step"]:
            print(f"{'':38} next: {r['next_step'][:90]}")
        for p in r["permits"]:
            print(f"{'':38} permit {p['number'] or '(no number)'} {p['agency']} {p['status']}"
                  + (f", ${p['fees_owed']:,.2f} owed" if p["fees_owed"] else ""))
        if r["needs_review"]:
            print(f"{'':38} needs review: {'; '.join(r['needs_review'])[:90]}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m bds_dashboard")
    ap.add_argument("command", choices=("import", "show", "serve"))
    ap.add_argument("--root", action="append", default=[],
                    help="projects folder to scan (repeatable). Default: BDS_PROJECTS_ROOT")
    ap.add_argument("--db", default=os.environ.get("BDS_DASHBOARD_DB", DEFAULT_DB))
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--json", action="store_true", help="with show: print JSON")
    a = ap.parse_args(argv)
    roots = a.root or [r for r in os.environ.get("BDS_PROJECTS_ROOT", "").split(os.pathsep) if r]

    if a.command == "serve":
        server.serve(a.db, roots, a.port)
        return
    con = db.connect(a.db)
    if a.command == "import":
        if not roots:
            ap.error("give --root <projects folder> or set BDS_PROJECTS_ROOT")
        rep = importer.run_import(con, roots)
        print(f"Imported {len(rep['imported'])} Bennett project(s).")
        for k, label in (("skipped_not_bennett", "Skipped (PROJECT.md does not name Bennett Design Studio)"),
                         ("missing_project_md", "Skipped (no PROJECT.md)")):
            for w in rep[k]:
                print(f"  {label}: {w}")
    elif a.json:
        print(json.dumps(db.dashboard(con), indent=2))
    else:
        show(con)
    con.close()


if __name__ == "__main__":
    main()

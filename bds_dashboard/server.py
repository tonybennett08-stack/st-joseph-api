"""A small JSON web service over the database. Runs on this computer only (127.0.0.1).

GET    /api/dashboard                  every project, most urgent first
GET    /api/projects/<id>              one project, everything about it
POST   /api/projects                   add a project by hand (no Draftwright folder yet)
PATCH  /api/projects/<id>              fix a field by hand (name, address, client, jurisdiction, phase, last_movement)
POST   /api/projects/<id>/permits      add a permit       PATCH/DELETE /api/permits/<id>
POST   /api/projects/<id>/items        add an open item   PATCH/DELETE /api/items/<id>   (close: {"closed": "2026-12-04"})
POST   /api/projects/<id>/dates        add a key date     PATCH/DELETE /api/dates/<id>
POST   /api/import                     re-read the Draftwright folders
"""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import db, importer


class BadRequest(Exception):
    pass


def _clean(body, allowed):
    unknown = set(body) - set(allowed)
    if unknown:
        raise BadRequest(f"unknown field(s): {', '.join(sorted(unknown))}")
    return {k: body[k] for k in allowed if k in body}


def make_handler(db_path, roots):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # keep the console quiet
            pass

        def _send(self, code, payload):
            data = json.dumps(payload, indent=2, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if not n:
                return {}
            try:
                body = json.loads(self.rfile.read(n))
            except json.JSONDecodeError:
                raise BadRequest("body is not valid JSON")
            if not isinstance(body, dict):
                raise BadRequest("body must be a JSON object")
            return body

        def _dispatch(self, method):
            con = db.connect(db_path)
            try:
                code, payload = route(con, method, self.path.split("?")[0].rstrip("/"), self._body, roots)
                con.commit()
            except BadRequest as e:
                code, payload = 400, {"error": str(e)}
            finally:
                con.close()
            self._send(code, payload)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PATCH(self):
            self._dispatch("PATCH")

        def do_DELETE(self):
            self._dispatch("DELETE")

    return Handler


CHILD_TABLES = {"permits": ("permits", db.PERMIT_FIELDS),
                "items": ("open_items", db.ITEM_FIELDS),
                "dates": ("key_dates", db.DATE_FIELDS)}


def route(con, method, path, body, roots):
    if method == "GET" and path == "/api/dashboard":
        return 200, db.dashboard(con)

    if method == "POST" and path == "/api/import":
        if not roots:
            raise BadRequest("no project folders configured; start the server with --root")
        return 200, importer.run_import(con, roots)

    if method == "POST" and path == "/api/projects":
        b = _clean(body(), db.EDITABLE_PROJECT_FIELDS)
        if not b.get("name"):
            raise BadRequest("name is required")
        cur = con.execute(
            f"INSERT INTO projects (folder, has_log, overrides, {', '.join(b)}) VALUES (?, 0, ?, {', '.join('?' * len(b))})",
            ["manual:" + b["name"], ",".join(b)] + list(b.values()))
        return 201, db.project_detail(con, cur.lastrowid)

    m = re.fullmatch(r"/api/projects/(\d+)", path)
    if m:
        pid = int(m.group(1))
        p = con.execute("SELECT overrides FROM projects WHERE id=?", (pid,)).fetchone()
        if not p:
            return 404, {"error": "no such project"}
        if method == "GET":
            return 200, db.project_detail(con, pid)
        if method == "PATCH":
            b = _clean(body(), db.EDITABLE_PROJECT_FIELDS)
            if b:
                over = sorted({f for f in (p["overrides"] or "").split(",") if f} | set(b))
                con.execute(f"UPDATE projects SET {', '.join(k + '=?' for k in b)}, overrides=? WHERE id=?",
                            list(b.values()) + [",".join(over), pid])
            return 200, db.project_detail(con, pid)

    m = re.fullmatch(r"/api/projects/(\d+)/(permits|items|dates)", path)
    if m and method == "POST":
        pid = int(m.group(1))
        if not con.execute("SELECT 1 FROM projects WHERE id=?", (pid,)).fetchone():
            return 404, {"error": "no such project"}
        table, fields = CHILD_TABLES[m.group(2)]
        b = _clean(body(), fields)
        if table == "open_items" and not b.get("text"):
            raise BadRequest("text is required")
        if table == "key_dates" and not (b.get("label") and b.get("date")):
            raise BadRequest("label and date are required")
        cols = ["project_id"] + list(b)
        cur = con.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                          [pid] + list(b.values()))
        return 201, dict(con.execute(f"SELECT * FROM {table} WHERE id=?", (cur.lastrowid,)).fetchone())

    m = re.fullmatch(r"/api/(permits|items|dates)/(\d+)", path)
    if m and method in ("PATCH", "DELETE"):
        table, fields = CHILD_TABLES[m.group(1)]
        rid = int(m.group(2))
        row = con.execute(f"SELECT * FROM {table} WHERE id=?", (rid,)).fetchone()
        if not row:
            return 404, {"error": "not found"}
        if method == "DELETE":
            con.execute(f"DELETE FROM {table} WHERE id=?", (rid,))
            return 200, {"deleted": rid}
        b = _clean(body(), fields)
        if b:
            con.execute(f"UPDATE {table} SET {', '.join(k + '=?' for k in b)} WHERE id=?", list(b.values()) + [rid])
        return 200, dict(con.execute(f"SELECT * FROM {table} WHERE id=?", (rid,)).fetchone())

    return 404, {"error": "not found"}


def serve(db_path, roots, port=8765):
    db.connect(db_path).close()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(db_path, roots))
    print(f"Dashboard backend running at http://127.0.0.1:{port}/api/dashboard  (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass

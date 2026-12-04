# Bennett Design Studio – Project Dashboard (backend)

One place to see every Bennett Design Studio job at a glance: phase, what it is waiting on and
from whom, days since anything last moved, blocking items, permits and fees, and upcoming dates.
Via Rosa work is not included.

## How it works, in plain terms

- **Where the facts come from.** Each job keeps its records in a `00. Draftwright` folder
  (`PROJECT.md`, `SESSION_HANDOFF.md`, `DECISIONS_LOG.md`, `SHEET_TRACKER.md`). The import reads
  those and fills in the dashboard. It only takes jobs whose `PROJECT.md` names Bennett Design Studio.
- **Nothing is guessed.** If a log does not state something (for example the phase), the project is
  marked *needs review* and you set it by hand.
- **What you type by hand is kept.** Permit numbers and fees, extra open items, key dates, and any
  field you correct are never overwritten by the next import.
- **Last movement** is the most recent save of the job's Draftwright files or the latest dated
  decision, whichever is later.
- **Storage** is one file, `dashboard.db`, next to this README. It stays on your computer and is not
  put in the repository.
- **No installs.** It uses only Python itself (3.9 or newer).

## Everyday use (Windows)

Double-click `dashboard.bat`. It re-reads the job folders and prints the table, most urgent first:
blocking items, then the longest without movement.

Or from a command prompt in this folder:

```
python -m bds_dashboard import --root "C:\Users\tonyb\Dropbox\01.Projects"
python -m bds_dashboard show
python -m bds_dashboard serve --root "C:\Users\tonyb\Dropbox\01.Projects"
```

`serve` starts the service a dashboard screen will read from, at
`http://127.0.0.1:8765/api/dashboard`. It answers only on this computer.

## The service (for the dashboard screen)

| Ask | Does |
|---|---|
| `GET /api/dashboard` | every project, most urgent first |
| `GET /api/projects/<id>` | one project with all items, permits, dates and sheets |
| `POST /api/projects` | add a job that has no Draftwright folder yet |
| `PATCH /api/projects/<id>` | correct name, address, client, jurisdiction, phase or last movement |
| `POST /api/projects/<id>/permits` | add a permit: number, agency, kind, status, submitted, issued, expires, fees_total, fees_paid, notes |
| `POST /api/projects/<id>/items` | add an open item: text, waiting_on, blocking, opened |
| `POST /api/projects/<id>/dates` | add a key date: label, date (YYYY-MM-DD) |
| `PATCH` / `DELETE /api/permits/<id>`, `/api/items/<id>`, `/api/dates/<id>` | change or remove one; close an item with `{"closed": "2026-12-04"}` |
| `POST /api/import` | re-read the Draftwright folders |

## Known limits

- Jobs without a `00. Draftwright` folder are not found automatically; add them with `POST /api/projects`.
- Sheet status comes from the tables in `SHEET_TRACKER.md`. A status change written only in prose
  (not in a table row) is not picked up.

## Tests

```
python -m unittest discover -s tests
```

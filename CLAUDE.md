# st-joseph-api
<!-- Hard cap: 40 lines. Every line here is resent on EVERY turn. To add one, delete one. Edit via /save only. -->

## Commands
<!-- install / run / test / lint — one line each, added by /save the first time each is used -->

## Conventions
<!-- only what is NOT obvious from reading the code -->

## Gotchas
<!-- only what has already cost us a cycle -->

## How to work here
- Terse. Answer the question. No preamble, no recap, no options I didn't ask for.
- The diff is the report — never describe changes I can already see.
- Read narrow: `git ls-files | grep`, then `sed -n 'A,Bp'`. No whole-file dumps, no re-reading what's already in context.
- Uncertainty that changes the work → one-line question. Otherwise assume, proceed, and say the assumption once.
- Deep context lives in `.claude/docs/` and loads only via `/ctx`. Never preload it.

## Budget
Every turn resends the whole conversation, so a long session costs more per turn than a short one.
One task per session: `/ship` → `/wrap` → `/clear`. Run `/lean` when unsure whether to keep going.

---
description: Load deep context for one area, on demand only
argument-hint: [area — e.g. auth, db, routes, handoff]
allowed-tools: Bash(ls:*), Bash(cat:*), Bash(git ls-files:*), Bash(grep:*), Bash(sed:*), Read, Grep, Glob
disable-model-invocation: true
---
Area: $ARGUMENTS  (blank = repo shape only)

Available docs: !`ls .claude/docs/ 2>/dev/null || echo "(none yet)"`

1. If a doc above matches the area, read that file and stop. It is the answer.
2. Otherwise locate the area with `git ls-files | grep`, then read only the ranges that matter — never a whole file to "get oriented".
3. Report: entry point, data flow, and the 2-3 things that would trip someone up. Nothing else.
4. If you learned something durable and non-obvious, offer it as one `/save` line. Don't write it unprompted.

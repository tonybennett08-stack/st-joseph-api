---
description: Token triage — what is burning context, and whether to clear
allowed-tools: Bash(git status:*), Bash(git diff:*), Bash(git branch:*)
disable-model-invocation: true
---
In flight: !`git status --short`

Report in 6 lines or fewer:
1. What this session still has open — the task, and any work not yet committed.
2. The biggest context sinks so far: large reads, long tool output, abandoned paths.
3. Verdict — CONTINUE (unfinished work that genuinely depends on this history) or CLEAR (done, or restartable from CLAUDE.md + `/ctx`).
4. If CLEAR: say "run /wrap first".

No fixes, no code, no apology. Just the call.

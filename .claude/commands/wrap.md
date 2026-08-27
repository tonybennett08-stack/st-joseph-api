---
description: Write a cheap handoff for the next session, then hand back
allowed-tools: Bash(git:*), Bash(mkdir:*), Read, Write, Edit
disable-model-invocation: true
---
Uncommitted: !`git status --short`
Branch: !`git branch --show-current`

1. Overwrite `.claude/docs/handoff.md`, 15 lines max:
   - **Done** — what landed, as file paths.
   - **Next** — the single next action, concrete enough to start cold.
   - **Traps** — what already failed and why, so it isn't retried.
   Nothing else. No narrative, no code, no restating the diff.
2. Anything durable that outlives this task → route it through `/save`.
3. Tell me in one line: committed or not, and the exact thing to type next session.

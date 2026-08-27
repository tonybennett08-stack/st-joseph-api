---
description: Persist one durable fact to CLAUDE.md or .claude/docs, deduped and capped
argument-hint: <the fact worth remembering>
allowed-tools: Bash(cat:*), Bash(wc:*), Bash(mkdir:*), Read, Edit, Write
---
Fact: $ARGUMENTS

Route it:
- Changes what you'd do on MOST tasks (a command, a convention, a gotcha) → the matching section of CLAUDE.md, as ONE line.
- Longer, or specific to one area → `.claude/docs/<area>.md`, which only `/ctx` ever loads.
- Already implied by existing lines or plainly visible in the code → write nothing, say "already covered".

Rules:
- CLAUDE.md is capped at 40 lines. At the cap, name the line you'd delete and wait for my call.
- One fact per line. No prose, no examples, no new headings.
- Confirm with the single line you wrote and where. Do not print the file back to me.

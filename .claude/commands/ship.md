---
description: Validate, commit, and push the current work
argument-hint: [commit message]
allowed-tools: Bash
disable-model-invocation: true
---
Branch: !`git branch --show-current`
Changes: !`git status --short`

1. Run the repo's own checks from CLAUDE.md > Commands. If none are recorded, find them once, run them, then `/save` the line so this is free next time.
2. Fix what they flag. A failure unrelated to this change: say so in one line and stop — don't widen the diff.
3. Commit all the work above. Message: $ARGUMENTS — if blank, write one yourself: imperative, one line, no body unless the *why* is non-obvious.
4. `git push -u origin <current branch>`. Never push to main.
5. Report one line: commit subject and branch. No diff recap.

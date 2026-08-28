#!/usr/bin/env python3
"""PreToolUse hook: cap the output of known-unbounded Bash commands.

Reads the hook payload on stdin. When a command matches a high-volume,
read-only pattern and carries no limiter of its own, it is rewritten to
pipe through `head -c CAP` so one call cannot flood the context window.
Anything else passes through untouched, including commands that already
bound their own output -- adding `head`, `tail`, `wc`, `-maxdepth` or
`-n N` opts a command out.
"""
import json
import re
import sys

CAP = 12000  # bytes ~= 3k tokens

NOISY = re.compile(
    r"""(^|[;&|]\s*)(
          (env|printenv)\s*$
        | ps\s+(aux|-ef)
        | ls\s+-\w*R
        | find\s
        | (npm|pnpm|yarn)\s+(ls|list)
        | pip3?\s+(list|freeze)
        | git\s+log(?!.*\s-\d)
        | du\s
        | tree\s
        | dmesg
        | journalctl
    )""",
    re.X,
)

LIMITED = re.compile(r"(\b(head|tail|wc|jq)\b|-maxdepth|--max-count|\s-n\s*\d)")


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return  # malformed payload: stay out of the way

    if payload.get("tool_name") != "Bash":
        return

    tool_input = payload.get("tool_input") or {}
    cmd = tool_input.get("command")
    if not isinstance(cmd, str) or not cmd.strip():
        return
    if LIMITED.search(cmd) or not NOISY.search(cmd):
        return

    updated = dict(tool_input)
    updated["command"] = f"{{ {cmd.rstrip().rstrip(';')} ; }} 2>&1 | head -c {CAP}"
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "updatedInput": updated,
        },
        "systemMessage": f"cap-bash-output: capped to {CAP} bytes",
        "suppressOutput": True,
    }))


if __name__ == "__main__":
    main()

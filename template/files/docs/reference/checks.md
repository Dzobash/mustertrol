# Check inventory

Run `make check` locally, from both Git hooks and in any CI.
Python 3.11+, git, make and the exact scanner in tools/scanner-pin.json are required.
Missing tools or external patterns fail closed as NOT RUN.

Formatting, local links, instruction drift, privacy tiers 2/3, secret scan,
Conventional history and tailored tools/project_checks.py run in order.
The scanner does not claim history-secret scanning, complete privacy, external
link availability, anchor validation, dependency vulnerability scanning or
forge enforcement. Record their separate evidence and any missing checks.
Human review and dependency-maintenance evidence are never automated passes.

## Scanner setup and known limit

The check uses `.tools/betterleaks/betterleaks` first, then `betterleaks` or
`betterleaks-v1` on PATH. Either must report the pinned version. An existing
local copy with the wrong version blocks the check; PATH cannot hide it.
The check never downloads. The user chooses `make scanner` (Linux x64/arm64,
repository-local SHA-256-verified archive) or their own reviewed install route.
An AI needs explicit permission to run setup. Setup refuses a different existing
file. Archive signature verification is separate and is NOT RUN by this script.

Betterleaks v1.10.0 uses its unchanged built-in rules. It can miss a secret
containing `false`, starting with `true`, or ending with `null`, regardless of
letter case. A passing scan therefore does not prove that secrets are absent.
There is no local filter correction. Review this limit when a stable release
contains [fix 415](https://github.com/betterleaks/betterleaks/pull/415), or v2
becomes stable. The three known dependency alerts were accepted as not present
in the released binary by inspection; re-check them on every update.

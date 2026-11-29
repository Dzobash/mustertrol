# 0046: Tailor gitignore and mise.toml

Status: Accepted (owner, 2026-11-29)

## Context

A project's tool pins and ignore rules are not the same in every repository.
Keeping `mise.toml` and `.gitignore` as fixed files blocked both.

## Decision

From `round-2s-v1`, `mise.toml` and `.gitignore` are tailored, not fixed.
The AI writes `mise.toml` with the project's pins. The scanner pin stays in
`tools/scanner-pin.json`. The AI starts `.gitignore` from the template's
required lines and adds the project's own, such as `.venv/`, `node_modules/`,
`target/` and `dist/`. `make check` fails, and names each missing line, when
any of these required lines is absent:

```text
__pycache__/
*.pyc
.cache/
.env
.tmp/
.tools/
```

It also fails when a later `!` line re-includes one of them. On update, a
file that moved from fixed to tailored stays the user's file. For
`.gitignore`, add the required lines the check names.

## Rejected options

Leaving both files fixed forces one pin set and one ignore list on every
project. Dropping the required ignore lines would let caches, env files and
local tools be committed. Rewriting the user's file on update would discard
project rules.

## Consequences

The manifest selection changes with this version, so `template_version`
changes ([ADR 0045](0045-template-version-scheme.md)). The example keeps
tailored copies that pass the same checks. Tool copies stay byte-equal.

## Clarification (2026-11-29, round 2s fixes)

The starter also ignores `.env.*` and permits `!.env.example`. These are safe
starting defaults, not additional required lines. The safe example exception
passes the negation check. The check covers every scanned `.gitignore`,
including nested ones, and accepts `**/<name>` for a required `<name>` line.
It remains conservative about exceptions beneath ignored parents (T2-5).

## Clarification (2026-11-29, second round 2s fix)

Version `round-2s-v3` checks every `.gitignore` whose parent directory Git
does not ignore. The file may be tracked, untracked or ignored itself. Git
decides which parent directories are ignored; the check does not descend
into them. This replaces the scanned-file inventory boundary above. A NUL
byte in a checked ignore file fails with its file name. Bracketed slashes
stay inside a pattern's final path component. T2-5 remains open.

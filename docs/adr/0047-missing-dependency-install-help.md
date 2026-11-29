# 0047: Keep a missing tool as NOT RUN and explain install routes

Status: Accepted (owner, 2026-11-29)

## Context

A missing dependency or tool must not become a pass. People still need a
practical way to install what the project pinned, including inside the
project folder when they agree.

## Decision

A missing dependency or tool fails the check as NOT RUN. The AI relaxes that
only through an ADR the user accepts, never on its own. It tells the user
what is missing, why it is needed, the pinned version and the
maintenance-check result, then two or three install routes with exact
commands and one recommendation. After the user says OK, the AI may install
inside the project folder, for example a `.venv/` or `node_modules/`, which
`.gitignore` ignores. Agents never run `sudo`, `apt` or global installs.
Offer these only as user-run commands after the maintenance check. Never use, run or offer
STD-32's never-list routes, including `curl | sh` or unpinned `latest`, to anyone.

## Rejected options

Treating a missing tool as a pass hides an unchecked result. Letting the AI
skip the check without an accepted ADR drops the gate. Letting the AI run
system-wide installs exceeds the project folder and STD-32.

## Consequences

Kickoff and the update guide keep NOT RUN for anything unavailable.
Project-local installs wait for an explicit OK. A future relaxation is a new
accepted ADR, with scope and a way back.

## Dated note: 2026-11-29

Round 2s changed two parts of the decision wording in place. It clarified
that agents never run host or global installs and may offer them only as
user-run commands after the maintenance check. It also clarified that
STD-32's never-list routes must never be used, run or offered to anyone.
This note records both wording changes; it adds no new install permission.

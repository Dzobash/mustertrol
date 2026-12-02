# 0003: Use make, mise and pre-commit

Status: Accepted
Superseded-by: 0024, 0029

## Context

Hook, developer and CI commands must agree.

## Decision

Use make check everywhere; mise.toml pins tools; the pre-commit framework invokes the same gate.

## Rejected options

Separate tools.yml duplicates pins; just or bespoke entry points disregard the owner decision.

## Consequences

Unavailable tools fail loudly. Installation and hook verification are explicit setup work.

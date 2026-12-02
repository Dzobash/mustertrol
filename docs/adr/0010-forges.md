# 0010: Separate forge from visibility

Status: Accepted
Superseded-by: 0029

## Context

Public projects can use Forgejo; private projects can use GitHub.

## Decision

v1 targets GitHub and Forgejo fully, Gitea at smoke depth, Actions only. Ask visibility independently.

## Rejected options

GitHub-only fails the ops use case; adding Woodpecker now expands the test matrix.

## Consequences

Installing a forge is out of scope. Live capability tests are required before claiming enforcement.

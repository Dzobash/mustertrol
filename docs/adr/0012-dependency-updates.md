# 0012: Use forge-appropriate dependency automation

Status: Accepted

## Context

Infrastructure includes images, providers and charts, not just application packages.

## Decision

Use Renovate except when Dependabot is chosen on GitHub; self-host Renovate for Forgejo/Gitea. Track updater maintenance too.

## Rejected options

Dependabot everywhere is not portable; no automation lets pins age silently.

## Consequences

A restricted bot account and isolated scheduled execution need owner setup. Automation proposes, not approves.

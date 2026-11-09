# Self-hosted forge operations

## When to use

An owner chooses Forgejo or Gitea. This is a documented option, not an installer.

## Approach

Plan isolated disposable runners without production credentials, a restricted scheduled Renovate bot, forge registry retention, secret rotation, forge database/repo/package backups and a tested restore. Prefer VPN access.

## When not to use

Do not point template test jobs at the homelab. Do not expose privileged runners to untrusted PRs.

## Cost

Budget operator time, storage/offsite backup, upgrades and updater maintenance; a free licence is not zero cost.

## Exit cost

Migration includes users, issues, LFS, packages, webhooks, runner registration, secrets and tested restore.

## Limits

Record actual version and test Actions, CODEOWNERS, OIDC capability and backup RPO/RTO on an isolated environment before relying on them.

This is an option. The owner selects it only through an ADR.

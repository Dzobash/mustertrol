# Secrets handling

## When to use

A system needs credentials or protected config.

## Approach

Compare external short-lived credentials, SOPS-encrypted inventory, and an approved secret manager. Keep values out of ADRs and CI logs.

## When not to use

Do not call encryption permission to grant every AI tool access. Do not send private signing metadata to public transparency logs.

## Cost

External systems add operations and availability dependencies; SOPS adds key distribution and tested recovery.

## Exit cost

Encrypted files are portable only if keys survive; a manager migration needs rotation and dual-running plans.

## Limits

OIDC is preferred where the installed forge supports and tests it, never assumed.

This is an option. The owner selects it only through an ADR.

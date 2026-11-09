# Shared pipeline repository

## When to use

Two repositories duplicate a pipeline and change it together.

## Approach

Compare local duplication, a versioned shared workflow repo, and a reusable tool image. Ask at kickoff; default to local pipelines by owner decision.

## When not to use

Do not extract before duplication or centralize credentials with code reuse.

## Cost

Shared code lowers repeated maintenance but adds release/version and availability coordination.

## Exit cost

Consumers must pin references; returning to local code means copying and taking ownership.

## Limits

A shared pipeline repository is bootstrapped separately; no fleet generation is implied.

This is an option. The owner selects it only through an ADR.

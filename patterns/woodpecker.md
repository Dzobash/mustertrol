# Alternative CI with Woodpecker

## When to use

Actions is a poor fit and the owner wants to assess another CI.

## Approach

Compare Actions and Woodpecker, runner isolation, secret routing, forge integration and maintenance. Record an ADR before replacing the gate runner.

## When not to use

Not generated in v1. Do not claim portability because YAML looks similar.

## Cost

Another server/plugin/runner surface increases operating work.

## Exit cost

Keep make check portable; migrate triggers, credentials and publish evidence separately.

## Limits

No Woodpecker configuration or installation is selected by this pattern.

This is an option. The owner selects it only through an ADR.

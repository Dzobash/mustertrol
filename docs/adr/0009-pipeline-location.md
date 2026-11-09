# 0009: Ask where pipelines live

Status: Accepted

## Context

Pipeline extraction too early adds coordination cost.

## Decision

Ask at kickoff; default to this repo. Consider a shared pipeline repo after two repos duplicate a pipeline, through an ADR.

## Rejected options

Always-shared adds a dependency immediately; never-shared duplicates maintenance.

## Consequences

A shared repo is generated separately and linked, not managed as a fleet.

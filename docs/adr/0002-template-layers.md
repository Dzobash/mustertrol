# 0002: Compose core, one profile and stacks

Status: Accepted
Superseded-by: 0028, 0029

## Context

Software and operations share process but produce different outputs.

## Decision

Use Copier with core, one output-based profile (software/infrastructure/docs), and optional composable stacks.

## Rejected options

One monolith duplicates irrelevant checks; a separate homelab profile duplicates infrastructure.

## Consequences

A website shipping an image uses software plus static-site. One repository per generation.

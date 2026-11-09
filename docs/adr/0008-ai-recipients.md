# 0008: Allow AI data recipients separately from tools

Status: Accepted

## Context

A CLI may send data to different services. Private does not imply cloud approval.

## Decision

Record named providers/endpoints and map each selected tool to an allowed recipient. Never give disallowed tools clones or credentials.

## Rejected options

A tool-only list misses remote routing; permission files alone cannot enforce confidentiality.

## Consequences

AGENTS.md is the source of rules. Generated tool files only import it. Adapter drift and forbidden settings need checks in the generator milestone.

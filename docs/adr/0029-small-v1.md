# 0029: Ship a small Linux-first version 1

Status: Accepted (owner, 2026-11-09)
Supersedes: 0002, 0003, 0004, 0010, 0014, 0024
Superseded-by: 0030

Supersedes: 0002 layers/stacks; 0003 and 0024 template gate tooling; 0004 starter activation; 0010 forge matrix; 0014 module delivery.

## Context

The owner confirmed section 0.6 on 2026-11-09. Aim for a first useful check in about an hour.

## Decision

Activate six starter standards: one check command; secret/personal-data scanning; ADRs; independent review; pinned dependencies and maintained tools; honest check results. Other catalogue entries are available and activated by user ADR. Default to four questions: output, location (including no forge), visibility and AI tools. Show all remaining recommendations before confirmation; no invented answer where none is recommended. Full interview or user answers file overrides the quick path. Use make, plain Git hooks and a mise pin file as the one built-in v1 tooling route. No stacks, fixed forge files, Copier, container module, visual identity module, forge test containers or scan dashboards. Linux tested; macOS untested; Windows unsupported.

## Rejected options

The earlier pilot-sized stack matrix has high maintenance and delays real use. A tiny undocumented skeleton lacks safety. A six-standard starter costs some manual tailoring; users can add standards and tooling with ADRs.

## Consequences

Generated AGENTS.md stays below about 150 lines. The AI recommends language/tooling after discovery, with maintenance evidence and user choice, and wires checks into make check. README for strangers, example repository, update guide and real-project strong/cheaper-model trials remain future work, not claimed here. Licence stays Proposed; no publication is authorized.

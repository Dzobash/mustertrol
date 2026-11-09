# 0020: Keep this build free of infrastructure spend

Status: Accepted

## Context

This round is a local implementation with no remote or forge actions. No live
service is being operated and no external infrastructure is authorized.

## Decision

Use local scratch and disposable local tool containers. No paid compute,
domains, hosted services or production credentials. The budget is no spend
beyond the existing development machine and owner-authorized tool use.

## Rejected options

A hosted forge, cluster or CI runner would add spend and credentials before the
owner chooses operations. Reusing a homelab violates the test boundary.

## Consequences

Operator time, storage and image maintenance still cost effort. Runtime SLOs,
backup RPO/RTO, alerts, deployments, drift and incidents are not applicable to
this local template build yet. Before a hosted release or deployment, accept
new budget and operational-readiness ADRs; this decision is not a permanent
exemption from later maturity levels.

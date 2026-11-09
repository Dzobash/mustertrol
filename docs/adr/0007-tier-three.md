# 0007: Designate infrastructure data paths

Status: Accepted

## Context

Operational inventories need real values but surrounding code and docs should be portable.

## Decision

Real site IPs, hostnames and MACs belong only in exact files named by an ADR. Elsewhere block public repos and warn private ones.

## Rejected options

Blocking all private inventories prevents useful ops; ignoring private data risks later exposure.

## Consequences

Use documentation addresses, example.com, home.arpa and /home/you. SOPS can protect designated files. Detection remains heuristic.

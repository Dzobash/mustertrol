# 0061: Allow public trailer addresses in the routing file

Status: Accepted (owner, 2026-12-05)

## Context

`AGENTS.md` links `.agents/routing.md`, the model routing rules for delegated
work. Its model table gives the exact `Co-Authored-By:` trailer for each model,
including the public `noreply` addresses of Anthropic, OpenAI, Google and
DeepSeek, which end in `.com`. The tier-3 infrastructure heuristic treats any dotted `.com` name as a possible
private hostname, so `make check` fails on that file. These addresses are
public vendor commit identities, not personal or infrastructure data.

## Decision

The owner chose, in chat on 2026-12-05, to exempt exactly one file from the
tier-3 heuristic: `.agents/routing.md`. `project.json` lists it in
`tier3_files` and names this ADR in `tier3_adr`. Tiers 1 and 2 still scan it.

## Rejected options

- Remove the addresses from the routing file: no exemption, but the exact
  trailer strings that `AGENTS.md` points to would no longer be in the repo.
- Leave the change uncommitted: the routing rules would not reach `main`.

## Consequences

Any value in `.agents/routing.md` that tier 3 would catch, such as a real
hostname or IP address, is no longer caught there. Only public vendor
addresses belong in that file; review its diffs for anything else. Revisit
when the exemption format changes or the file gains content other than
routing rules.

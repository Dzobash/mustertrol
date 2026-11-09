# Known issues

- Licence, mustertrol identity and disclosure route remain Proposed.
- Generation, tool adapters, forge workflows, stack checks and update round-trip
  are not shipped at the foundation/catalogue stage.
- Tier-3 detection is heuristic; source URLs and single-label hosts need human review.
- The quality gate does not yet check external links, Markdown anchors, full
  Python style, dependency licences/vulnerabilities or Git-history secrets.
- Container architecture and kernel behavior need testing on each supported host.
- No CI, native hook installation or forge enforcement has been verified.

Fixes need reproducing checks. Upstream workarounds require a tested ADR
exception with owner role and removal condition.

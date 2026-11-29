# First hour

- [ ] Confirm complete answers, target, scope, initial requirements and glossary.
- [ ] Resolve release-blocking ADRs; licence/contact may stay Proposed until publication.
- [ ] Confirm forge or none, visibility and the AI receiving-data allowlist.
- [ ] Compare and maintenance-check language/tools; user decides.
- [ ] Copy selected fixed files unchanged; write tailored files and version/answers.
- [ ] Run make check; the user initializes and fills external patterns, never the AI.
- [ ] Obtain reviewed pinned tools through the allowed route; missing means NOT RUN.
- [ ] In the new repository run make setup and verify plain hooks use make check.
- [ ] With a forge, document current capabilities and authorize settings separately.
- [ ] Without a forge, record PRs/CI/native security/update bots as not applicable.
- [ ] Verify language/content checks fail on a representative bad input.
- [ ] Inspect the diff for private data, commit with model attribution, review exact SHA.
- [ ] Follow chosen autonomy and the separate branch/merge workflow.
- [ ] Record time to first passing gate and friction; never weaken a failed check.

Only seven starter standards are active initially. Activate other catalogue
entries by user ADR when needed; maturity levels do not activate everything.

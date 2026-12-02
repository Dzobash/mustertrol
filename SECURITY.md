# Security

Private vulnerability reporting is enabled on GitHub. Use the private form
for security problems. Do not open a public issue.

<https://github.com/Dzobash/mustertrol/security/advisories/new>

You will get an answer within a week, on a best-effort basis. Once releases
begin, only the latest release receives fixes.

Never send secrets, personal-pattern files or private repository content to an
unapproved provider. Only the scanner reads the external tier-2 pattern file.
Missing file blocks; an empty file warns on every run. Infrastructure details
outside ADR-designated files block public repositories and warn on private ones.

No production credentials belong on agents or runners. Untrusted PRs receive no
secrets. Private signing must not use public transparency logs. Report the
affected exact revision and a redacted reproduction; do not paste sensitive
values. See [privacy](docs/reference/privacy.md) and the
[threat model](docs/explanation/threat-model.md).

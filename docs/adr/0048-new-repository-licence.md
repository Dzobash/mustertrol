# 0048: Recommend MIT and private security reporting for new repositories

Status: Accepted (owner, 2026-11-29)

## Context

A new repository must not publish without a licence, and it must not send
security reports to a public issue. The user still chooses both.

## Decision

Ask, and leave both Proposed until the user chooses. Never choose silently.
Recommend MIT, plus a tailored `SECURITY.md`: no public issues for security
problems; report through the forge's private reporting. On GitHub, that is
private vulnerability reporting at
`https://github.com/<owner>/<repo>/security/advisories/new`, which the user
turns on in the repository settings. On another forge, read that forge's
current documentation. With no forge, use a private contact the user names.
Suggest a reply within a week, best effort; the user chooses the reply time.
Say that only the latest release receives fixes. On GitHub, the issue form
may link security reports to the private form.

## Rejected options

Apache-2.0, another licence the user names, or not yet. Not yet blocks
publication. Choosing a licence or a contact without asking is rejected.
Inventing a personal address for the user is rejected.

## Consequences

Publication waits until the user accepts a licence and a private reporting
route. This template's own licence is MIT ([ADR 0015](0015-licence.md)).
Publishing this template still needs the owner's authorization. Its own
reporting route is [ADR 0019](0019-security-contact.md).

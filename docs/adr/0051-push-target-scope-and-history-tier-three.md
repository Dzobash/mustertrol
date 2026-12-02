# 0051: Check pushed history for tier 3 and trust only the push target

Status: Accepted (owner, 2026-11-30)
Amends: 0007, 0049

This amends [ADR 0049](0049-photo-and-document-metadata.md) for the pushed-blob
scope and [ADR 0007](0007-tier-three.md) for where tier 3 runs.

## Context

Review round 3 (Sol) and the owner reported four gaps; eight independent
verifiers from five providers reproduced them on `0c4975e` with synthetic data:

1. Tier 3 read only current files. A value committed and removed by a later
   commit passed every check, but the push still sent the old commit.
2. For a new branch, the metadata scan excluded commits reachable from any
   remote-tracking ref. A dirty image already on a private backup remote could
   reach a public remote unchecked on its first push. The round-2t decision to
   stop old dirty blobs from blocking new branches is still wanted.
3. The pushed-blob fix line said "amend or add a commit". A cleanup commit never
   clears the finding, and amending reviewed commits is not allowed.
4. An Inkscape PNG failed tier 3 (its software note names Inkscape's website)
   with no remedy, because the privacy scan ran before the metadata check.

## Decision

- Pre-push runs tier 3 over the same added or changed blobs as the metadata
  scan. Public projects fail, private projects warn, unknown visibility counts
  as public, and accepted exact `tier3_files` stay exempt.
- The hook passes Git's remote name to the scan. A new branch excludes only
  commits reachable from that remote's tracking refs (`--remotes=<name>`). A
  URL, unknown name, glob character or nested remote name excludes nothing.
- Pushed findings name the commit that added the blob and say that only a
  rewrite removes it; a reviewed commit needs the owner's OK and a new review.
- `make check` runs the metadata check before the privacy scan, and tier 3 adds
  a `make strip-metadata` hint for media and binary files.

## Rejected options

- Tier-3 patterns as extra Betterleaks rules: no added cost, but the rules
  cannot express documentation ranges and reserved names, so they would flood
  with false findings. Exit cost: remove the rules.
- Check every pushed commit on a new branch: simplest, but old dirty blobs
  already public would again block every new branch (the round-2t problem).
- Document the gaps only: no work, but values and metadata could still leak.
- Allowlist Inkscape's website: weakens tier 3 for every file; stripping the
  metadata is the actual fix.

## Consequences

Pre-push reads each pushed blob twice (metadata, tier 3); no new dependency or
cost. A project's first push, or a push to a URL, may now report tier-3 values
or metadata in older history; the remedy is an owner-approved rewrite or an
accepted exact-path exemption. Tracking refs are trusted as they are; a stale
or hand-set ref can still hide a commit the target lacks. Commit and tag
messages get no tier-3 scan. Verification: `tests/test_strip_metadata.py`,
`tests/test_privacy.py` and `tests/test_check.py` cases fail without the change.
Exit cost: revert the hook argument, the scope helper and the tier-3 call.

## Note (2026-11-30, review of b7703e3)

Tracking refs are filled by fetching `remote.<name>.url`, so they only show what
the push target has when Git's push URL equals that single URL and no
`pushurl` is set (both compared after URL rewriting); otherwise nothing is
trusted. Remote names containing `/`, and a name another remote nests under,
are not trusted. Pushed-blob fix lines name the file and every commit that adds
that version, and pushed tier-3 findings omit the cleanup hint for today's file.
Commits skipped through trusted refs are counted in a WARN line. Finding lines
escape control characters and undecodable bytes in file names. Pre-push I/O
roughly doubles, since each pushed blob is read for both checks. `tier3_files`
must be a list of exact paths; anything else fails as a named error.

## Note (2026-12-01, council on the re-review of 62d2385)

Sol's re-review showed that tracking refs cannot prove where they were fetched
from: after `git remote set-url origin <new public repository>` the old private
refs stay and the URLs match. The owner was away and had authorized a council
decision. Options: (A) ask the push target with `git ls-remote`; (B) never
trust tracking refs, checking every pushed commit of a new branch; (C) keep the
trust and document the residual. Opus and Mistral Large chose a gated A, Sol
chose B (no second connection that might prompt). Decision, by majority, with
Sol's concern contained: local tracking refs only decide whether asking is
worthwhile. When they would exempt commits, the hook runs `git ls-remote` on
Git's push URL without credential helpers, terminal or SSH passphrase prompts,
with empty input and a 30-second timeout, and skips only commits reachable from
advertised tips present locally. Any failure checks every pushed commit. This
replaces the earlier "tracking refs are trusted as they are" consequence. Cost:
one network round trip on such pushes; exit cost: remove the call, which makes
every new branch fully checked (option B).

Council review of e5c6fcf (Sol): the query uses the remote's name, not Git's
already rewritten push URL, so URL rewriting is not applied twice; askpass
programs and lazy fetching are disabled; the query runs in its own process
group, which is killed on timeout; answers over 4 MiB or 2,000 refs check every
pushed commit. Council review (Opus): a configured proxy or own SSH command
skips the query (its isolated environment would connect directly), file names
escape invisible format characters, and an SSH agent may still ask to confirm
a key.
Council round 3 (Sol): a remote's `uploadpack` (or `proxy`, `receivepack`, `vcs`)
setting and configuration passed through the environment also skip the query,
and a timed-out query no longer waits for a child that left its process group.
Council round 4 (Sol, Opus): an inherited `GIT_CONFIG` or `GIT_NAMESPACE` also
skips the query, and rerouting keys are read both as the user sees them and as
the isolated query does.
Council round 5 (Sol): only plain transports are queried (https, http, ssh, git,
file, `user@host:path`, absolute paths); a remote helper such as `ext::` can
route the query and the push to different repositories and gets a full check.

## Note (2026-12-01, council reconsideration after round 6)

Six review rounds found ways for the gated query to skip a commit the receiver
lacks. The last, demonstrated with local repositories, was a shallow target that
advertises a tip whose ancestors it does not hold, and an HTTP server may route
the query and the push to different backends. An advertised tip does not prove
the target holds its history, so more guards could only narrow this, not close
it. The council reconsidered: Opus and Sol chose option B. A new branch now has
every pushed commit checked, whichever remote it goes to; the query, its guards
and the hook's use of the remote name are removed. An updated branch is still
checked from its previous commit on. This supersedes the 2026-12-01 decision for
option A above and its later hardening notes. Cost: findings already on the
target block new branches until an owner-approved rewrite or an exact-path
exemption in an ADR; Proposed ADR 0052 offers a narrower, owner-decided
exemption by exact blob ID. Exit cost: none beyond this note.

## Note (2026-12-01, ADR 0052 accepted)

The owner accepted [ADR 0052](0052-exempt-exact-published-blobs.md). Exact
already-public versions listed in `published_blobs` no longer block a new
branch; earlier notes in this ADR that call it Proposed describe the state at
their date.

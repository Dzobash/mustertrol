# Releasing

Releases are cut from `main`, which must always pass its gate. The template
version follows [SemVer 2.0.0](https://semver.org) per
[ADR 0055](adr/0055-semver-template-version.md): unreleased work on `main`
carries pre-release versions (`0.y.z-dev.<n>`), and a release version is
`0.y.z`. Publishing a release needs the owner's explicit authorization, like
every change to the public repository ([AGENTS.md](../AGENTS.md)); do not run
a step that writes to the forge without it.

Checklist:

1. **Open the release pull request.** Set the release version `0.y.z` in
   `template/manifest.json`, `template/version-lock.json` and
   `examples/integer-total/project.json`
   ([ADR 0055](adr/0055-semver-template-version.md)). In
   [CHANGELOG.md](../CHANGELOG.md), give the **Unreleased** section the release
   version and today's date, and start a fresh empty **Unreleased** section
   above it. The pull request follows the same squash-only title rule as any
   other ([ADR 0056](adr/0056-squash-only-prs-with-title-check.md)).
2. **Merge it and verify the exact `main` commit.** After the squash merge,
   wait for the `check` run on `main` to pass and record the exact commit SHA
   it ran on — not the moving `main` tip, because a later push does not
   invalidate a release already verified on its own SHA.
3. **Get the owner's authorization** for publishing this exact version and
   SHA.
4. **Tag that SHA** with `v<0.y.z>` and push the tag
   ([ADR 0055](adr/0055-semver-template-version.md)). The tag is what makes
   the release; nothing else re-identifies it later.
5. **Publish the release** on the forge from that tag, using the dated
   changelog section as the release notes.
6. **Close the milestone** of that release. By then no issue stays open in
   it: each one was fixed, moved to another milestone, or moved to the
   backlog with a recorded decision.

After the release, choose the next planned version by impact
([ADR 0055](adr/0055-semver-template-version.md)): a fixed-file-only change
starts the next patch series (`0.y.(z+1)-dev.1`); an answer-key or selection
change starts the next minor series (`0.(y+1).0-dev.1`).

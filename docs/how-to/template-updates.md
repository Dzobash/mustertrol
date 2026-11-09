# Pull template improvements

```text
clean committed repo --> update branch --> pinned Copier update
                                         |
                              resolve + inspect every diff
                                         |
                         make check --> exact-commit local review
```

Once generation is shipped, preserve `.copier-answers.yml` with `_src_path` and
`_commit`. Never edit that file to simulate an update. Keep a local template
clone at the recorded path. Fetch and review a release tag separately.

The direct wrapper update command is disabled by ADR 0026. The intended
`copier update --vcs-ref <reviewed-tag>` operation must execute inside an
audited recipe's writable run folder. It must not mount a second repository
writable. Source-path recording, output handling and the offline round trip
remain unimplemented; do not treat a raw host Copier command as a fallback.

The planned skip list protects repo-owned ADRs, requirements, README, changelog,
inventory, application source and the owner-edited policy. Template-owned check
scripts, adapter generator and CI are merged and reviewed. The answers file is
Copier-owned. Never use blanket overwrite to resolve a conflict.

Inspect `git status`, conflict markers and `.rej` files. Read both sides and
resolve intent manually, including deleted/renamed files. Reconcile changed
policy with the current generator; regenerate tool adapters. Run `make check`.
Record upgrade behavior, commit and obtain independent local review on that
SHA before pushing. Stop if the gate or source provenance is unclear.

To abandon an update, inspect the changed and new files, then restore only
those paths from the pre-update commit. Do not use a blanket destructive reset
when other work may exist. Copier update is not a Git merge; `git merge --abort`
does not undo it.

Ownership and conflict behavior need a real update test before this feature
can be called shipped. [Copier's update contract](https://copier.readthedocs.io/en/stable/updating/).

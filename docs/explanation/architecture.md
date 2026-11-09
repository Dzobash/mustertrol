# Architecture

```text
standards (outcomes) --> kickoff (options + owner) --> ADRs (choices)
                                                    |
                                        core + profile + stacks
                                                    |
                                            one repository
```

Core supplies the process. One profile follows what the repository produces:
software, infrastructure or documentation. Optional stacks add checks and
examples without choosing a deployment location, domain or vendor.

Diátaxis separates learning tutorials, task how-tos, exact references and
explanations. Operations documentation belongs alongside code: architecture,
runbooks, inventory, change procedures and incident reviews.

mustertrol is a Copier template, not a fleet manager or forge installer. A
larger system uses it once per repository and links related repositories.
Template updates are reviewed changes, not automatic policy replacements.

The host/container boundary is ADR 0026: one runner owns the command arguments,
limits and audit ledger. Build scopes and host kernel proofs precede image
execution. Tests exercise refusals with fakes; only a committed live run can
establish platform support. Copier generation stays disabled until the audited
supply-chain recipe and its input/output handling are ready.

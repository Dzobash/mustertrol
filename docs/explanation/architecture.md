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

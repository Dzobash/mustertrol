# Bootstrap from fixed files

Follow [KICKOFF.md](../../KICKOFF.md): four questions by default, full interview
on request, or user-supplied answers. Show every answer, compare language/tools
with cost and exit cost, and wait for confirmation before creating one target.
No generator, engine or container is needed for creation.

The [manifest](../../template/manifest.json) selects unchanged fixed files.
Write the tailored README, ADRs, requirements, project.json and project checks;
write CI from current forge documentation only if a forge is selected. Pins
and scanner provisioning need the dependency-maintenance review. No host
installs by agents; a missing scanner is NOT RUN and blocks a passing gate.

In the generated repository, run make check, let the user run privacy-init for the
external rules file, install plain hooks with make setup, and run the same
gate again. Agents never read or recreate the real external file. See
[privacy](../reference/privacy.md) for the boundary. Record results honestly,
inspect the diff and make the first Conventional Commit with model attribution.
Follow the chosen review, publication and main-workflow answers.

mustertrol's own [container how-to](containers.md) is development-only. It is
not part of creating a new repository. For reviewed branch updates, follow
[UPDATING.md](../../UPDATING.md);
[ADR 0044](../adr/0044-reviewed-template-updates.md) remains Proposed.
No automated update mechanism is shipped here.

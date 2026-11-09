# First repository walkthrough

Imagine a small public documentation site. Its audience needs a running website,
so the profile is **software**, with the optional static-site stack. A repository
that only stores Markdown would use **docs**. Neither choice decides hosting.

Compare a static build deployed by a forge job, a container promoted by digest,
and a manually hosted build. State operator time, monetary cost and what moving
away would cost. Ask the owner to choose; record the decision in an ADR.

Choose GitHub, Forgejo or Gitea independently from public/private visibility.
Choose allowed AI recipients separately from the CLI tools. Leave an undecided
domain or cluster as Proposed; use `example.com` only as an illustration.

Follow [bootstrap](../how-to/bootstrap.md), then the
[first-hour checklist](../how-to/first-hour.md). A successful first gate is local
evidence; it does not prove a real deployment, runner or tested restore.

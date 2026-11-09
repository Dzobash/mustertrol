# Kickoff: start one repository

This is the guide an AI follows when told **"use mustertrol to start a new
repository"**. A human without AI can use the same steps and the
[bootstrap how-to](docs/how-to/bootstrap.md).

**Current status:** milestones 1–3 provide the foundation, catalogue and guide.
The Copier template, generated adapters, stacks and forge CI are not shipped.
You can complete discovery and record draft decisions now; do not claim a
generated repository or run a nonexistent release. No licence or release tag
has been approved. Check the [known issues](docs/reference/known-issues.md).

```text
discover --> compare options + costs --> owner decides --> ADRs
                                                          |
                      show exact Copier answers <---------+
                                 |
                  owner confirms --> hardened Copier copy
                                 |
             first make check --> privacy-init --> green gate
                                 |
               first-hour setup --> commit --> exact-SHA local review
```

## 1. Discover

Ask a few connected questions at a time. Reuse answers already given; do not
turn the interview into a form dump. Ask permission before reading unrelated
private files. Never read the external personal-pattern file.

1. What does this repository produce, who uses it, and what means **done**?
   What is explicitly out of scope? Capture stable initial requirement IDs and
   a short glossary. Is this one repository or a boundary in a larger system?
   Record related repositories as links only; bootstrap each separately.
2. What constraints matter: operating systems, existing systems, budget and
   operator time, skills to learn, portability, recovery and exit needs?
   Which decisions are already made, and by whom?
3. Which profile follows the **output**: software, infrastructure or docs?
   A website shipping a running image is software plus static-site, not docs.
   Which optional stacks are actually needed: Hugo/static-site, OpenTofu,
   Kubernetes? None is a valid answer. A stack does not select a deployment.
4. Which forge and actual installed version? GitHub, Forgejo or Gitea in v1;
   ask public/private **separately**. Public Forgejo is valid. Gitea is smoke
   depth only. Another forge remains Proposed, not a GitHub impersonation.
5. What may receive this repository's data? List **providers/endpoints** and
   then map AI CLI tools to them. An empty AI list means human-only work.
   Tool names and "private" do not grant data permission. Do not clone into
   disallowed tools or give them credentials. Files alone cannot prevent that.
6. Where do pipelines live? The owner-decided default is this repository.
   Discuss a shared repository after two repos duplicate a pipeline; do not
   create it implicitly. Choose dependency automation: Renovate, or Dependabot
   only on GitHub. Self-hosted Renovate needs its own restricted maintenance.
7. Does it have a public face? Offer visual identity **now / later / never**
   for any profile. "Now" starts several directions and an owner ADR, not a
   preset logo. A -trol family is an optional pattern, never an obligation.
8. What data or writes exist? Identify irreplaceable state, risky entry points,
   secrets lifecycle, real inventory/vars files and who owns operations.
   Name exact tier-3 paths in an ADR; possibly encrypt them with SOPS. Ask the
   owner to initialize personal patterns; agents must not inspect them.
9. Start at maturity 1. What must be true before first release/deploy (2), and
   before others rely on it (3)? Identify the smoke set, affected requirements,
   highest-risk manual tests and what cannot be tested here.

Never request secrets or real personal/infrastructure values just to answer
the interview. Use RFC 5737 / RFC 3849 documentation addresses, `example.com`,
`home.arpa` and `/home/you` in examples.

## 2. Compare 2–3 options

For every material unresolved architecture or tool choice, present a compact
comparison. Recommend one with reasons tied to the discovered constraints.
Include a simpler option when useful. Make cost and reversibility visible:

| Option | Fit and downside | Monetary + operator cost | Exit cost / recovery |
| --- | --- | --- | --- |
| A | Explain using the owner's requirements | Include maintenance, upgrades, storage | Explain data/state and migration work |
| B | Explain the tradeoff | Include credential and backup work | Explain switching and rollback |
| C, if useful | Explain why it is different | Include complexity as well as money | Explain lock-in and a feasible exit |

The table is a comparison format, not an architecture. Read
[patterns](PATTERNS.md) for options with fit, limits and costs. A pattern's
example, a previous project's choice or the presence of a stack file is never
an owner decision. Do not preselect a cluster location, domain, log backend,
GitOps product, secret system, language or hosting vendor.

## 3. Wait for decisions and write ADRs

The owner decides. Record one choice per ADR using the
[template](docs/adr/template.md): context, status, choice, rejected alternatives,
consequences, ongoing cost, exit cost and review/revisit trigger. Distinguish an
existing owner decision from a new proposal. Do not mark your own recommendation
Accepted. Only the owner's decision does that.

Required choices must be resolved before generation. Nonessential undecided
choices become **Proposed** ADRs without silently populating answers. A licence,
security contact, deployment location or domain may stay Proposed, but that
must block the relevant publication/deployment rather than invent a value.
Opt-outs name standard ID, scope, reason, owner role, compensating control,
review date and re-entry condition; owner acceptance is required.

Record draft ADRs in authorized scratch space before generation. Keep the target
absent for the wrapper. Once generated, copy the approved records into its
repo-owned `docs/adr/` without replacing the generated index or policy blindly.
Do not modify mustertrol's own ADRs to record a consumer's decisions.

## 4. Show exact Copier answers

Build an answer table/data file from the owner's decisions. Show it in full
before running Copier. No secrets, personal patterns or sensitive endpoints in
the committed answers. Separate the receiving service's identity from any
credential used to access it.

At minimum show project name/description, output profile, stacks, forge,
visibility, maturity, AI tools, receiving-provider/endpoint allowlist and each
tool's recipient, review route, pipeline location, dependency automation,
visual-identity timing, designated tier-3 paths and their ADR. See the
[question reference](docs/reference/questions.md). Include every skipped/open
choice and its Proposed ADR. Match the actual questionnaire; do not invent
unsupported flags or use `--defaults` to guess required choices.

Review routing depends on **providers**, not the number of CLIs. One tool gets
a fresh reviewer session with no prior chat. Several tools require a different
provider on the data allowlist. If the allowed set cannot provide one, stop
and record the review gap; do not add a provider or claim independence.

The owner confirms the final answers and target. This is the final approval
point before generation; do not ask again for routine reversible steps already
authorized by that confirmation.

## 5. Generate through the container

Check that the selected release actually contains `copier.yml`, its template
tree and documented checks. If not, stop with "generation NOT RUN". Check the
licence before redistribution. Use a reviewed local clone and release tag;
fetch remote sources with Git separately, inspect them, then run offline.

```sh
cd /path/to/mustertrol
./mustertrol image-build
./mustertrol new ../my-project --vcs-ref <reviewed-tag>
```

The wrapper runs `copier copy --vcs-ref <reviewed-tag> /template /target` with
only those two mounts, the template read-only. The image comes from a
digest-pinned slim-trixie base, a signed Debian snapshot and the complete Python
hash lock. It runs non-root, capabilities dropped, network disabled and root
filesystem read-only. Prefer rootless Podman; select Docker explicitly with
`MUSTERTROL_ENGINE=docker` if needed. Linux amd64 is the current audited wheel
closure; do not imply another architecture is verified.

The wrapper's interactive questionnaire must match the shown answers. Stop on
a mismatch rather than accepting a new default. No executable template tasks
or `--trust` bypass. Generation must preserve literal Go/HCL/Helm braces in
plain files through `_templates_suffix: .jinja`.

## 6. First check and first hour

In the new repository, follow [bootstrap](docs/how-to/bootstrap.md):

```sh
git init -b main
make check
make privacy-init
# The owner fills the external file; agents never read it.
make check
```

The first check must fail if personal patterns are missing. Empty initialization
passes with a warning **every run**, not a claim of privacy completeness. A
missing scanner or tool fails as NOT RUN. Do not disable a hook or remove a
check to make the first run green. Record time to first green gate and friction.

Use [first hour](docs/how-to/first-hour.md) for hooks, protections, labels,
CODEOWNERS, disclosure, first milestone and manual cases. Test actual installed
forge behavior; no unsupported OIDC or review-enforcement claim. Use isolated
disposable test infrastructure, never the owner's homelab or production.
Untrusted PRs get no secrets. Private repos do not use public signing logs.

Record generated template revision, answers, accepted/Proposed ADRs, check
results, unrun checks and next milestone. Commit a coherent foundation using
Conventional Commits. Before **every push, any visibility**, obtain an
independent local exact-commit review. A fix changes the SHA and needs review
again. Publication still requires owner authorization.

For later changes, use [Copier updates](docs/how-to/template-updates.md) on a
clean branch. Protect repo-owned files, resolve conflicts manually, regenerate
adapters, run the same gate and review the exact result before publication.

## Post-review requirements

Before recommending any dependency, apply the AGENTS.md maintenance check and
STD-32. Record source evidence and owner decisions in ADRs. Ask which AI tools
are used from the complete supported list, not just installed tools. Project
memory defaults off where supported; opt-in needs an ADR. Check the selected
forge's current security documentation for the actual plan and visibility,
record enabled/missing controls and reasons, and plan the local scheduled scan.

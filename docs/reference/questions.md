# Choose how the new repository will work

The quick path asks four questions: what it produces, where it lives, whether
it is public or private, and which AI tools and data recipients are allowed.
Reuse a user-supplied answers file rather than repeating answered questions.
The [kickoff guide](../../KICKOFF.md) explains the recorded terms and the
creation process. Use this full interview when the user asks for it.

Ask open questions as plain text that allows a free answer, not as a
choice-only form. In the plan, put open questions first, with one line per
item. Keep maintenance evidence in the decision records.

Every recommendation below is a proposal. Show the three lists from kickoff:
**Comes with the template** (seven standards and fixed tools, explained for
this project), **Your answers** (user-given or AI recommendation), and
**What the AI would pick itself** (every language, library, documentation and
layout choice, with alternatives and reasons). Built-ins are shown, not asked;
they can change later with a decision record. Even obvious choices are listed.
The user replies once with OK or the lines to change. Create nothing until then.
Explain money, setup and operating costs, and
how much work switching away would take. Questions with no recommendation
must be answered or stay open if nothing depends on them. Never infer consent.

## What are you making, and where will it live?

Ask what the project produces and who will use it. Propose `purpose` and a
`profile` of software, infrastructure or documentation from the output.
Start `maturity` at 1. Extra tooling adds maintenance, and changing the output
can change the checks. No language stack is selected by the template; offer
two or three approaches, explain their costs and recommend one.

Ask which hosted Git service to use, or whether the repository should remain
a local folder (`forge: "none"`). There is no default service. Hosting adds
accounts and operating costs; moving later means moving issues and settings
as well as code. Local Git avoids those service costs.

Ask whether `visibility` is public or private, independently of its location.
There is no default. Public disclosure can be hard to reverse; private work
adds access management. Neither choice weakens privacy or review requirements.

Ask which `ai_tools` to use, or none for human-only work. Separately ask which
providers and endpoints may receive the data (`ai_data_allowlist`), and map
every tool to an allowed recipient (`ai_recipients`). There is no default
permission. AI services can cost money; switching requires reviewing data
handling and tool adapters. Never request real secrets or identifying values
in this interview. Record recipient identities safely; do not invent them.

## When should the agent ask, and how should changes reach main?

Offer `strict`, `normal` or `full-auto` for `autonomy`. Strict waits for a plan
approval before edits. Normal proceeds with authorized reversible work and
asks before pushes, forge writes, production changes or destructive actions.
Full auto proceeds within the authorized scope without routine approval pauses.
Recommend normal: approval takes time, while more automation needs a clearer
scope. Changing the choice later is recorded in a new ADR.

Ask separately about `main_workflow`. Offer a task branch with the user's
approval to merge (`branch-owner`), a branch the agent may merge after checks
and review (`branch-agent`), or work directly on main (`direct-main`). Recommend
`branch-owner` at every autonomy level, including full auto. Branches add merge
effort; recovery uses history. With a forge, use pull requests. Without one,
review and merge locally. Autonomy does not decide the merge method.

Offer review before every push (`before-push`) or after pushing on a pull
request (`after-push`) for `review_timing`. Recommend before push: it costs a
local review session but avoids publishing first. Every change still needs
independent review of an exact commit. Another allowed provider is preferred;
when only one is available, use a fresh session without prior chat and record
the weaker route. Independent reviewers do not share findings.

Offer one or more `reviewers`. Recommend one, and more for risky changes or
when repeated rounds find new problems. Each adds review cost. The selected
number does not itself establish provider independence. A fix changes the
commit and needs a new review. Record changes to these choices in ADRs.

## Which tools and checks should be used?

For `container_engine`, offer `none`, rootless Podman or Docker. Recommend
`none` in version 1, and do not require this answer: no consumer runner module
ships. Other choices add setup and operating work, and switching means moving
image and workflow assumptions. Keep `container_runner: false`. Recording an
engine grants no ability or permission to run it. Future container work needs
one reviewed entry point; agents never type container commands.

For `secret_scanner`, recommend stable Betterleaks after its maintenance check.
Another reviewed scanner is an option, but needs a separate implementation
change. Offer `make scanner` for a verified repository-local archive or a
user-managed route from the project's current README. Read the
[kickoff scanner section](../../KICKOFF.md#let-the-user-choose-how-to-obtain-the-scanner)
for costs, pinning limits and the accepted v1.10.1 secret-detection limit. The user
chooses; the AI needs explicit permission to download. Either route must
provide exactly the version in `tools/scanner-pin.json`. A moving `latest`,
branch or package default is insufficient. If the user has not chosen the
scanner route, leave it as an explicit open question: `make scanner` or a
user-managed install? The AI never fills this answer in. Confirming the rest
of the plan does not choose it. Missing tools fail as NOT RUN. The AI relaxes
that only through an ADR the user accepts, never on its own. Say what is
missing, why it is needed, the pinned version and the maintenance-check
result. Offer two or three install routes with exact commands and one
recommendation. After the user says OK, the AI may install inside the project
folder, for example a `.venv/` or `node_modules/`, which `.gitignore` ignores.
Agents never run `sudo`, `apt` or global installs. Offer these only as user-run
commands after the maintenance check. Never use, run or offer STD-32's never-list routes,
including `curl | sh` or unpinned `latest`, to anyone. See
[ADR 0047](../adr/0047-missing-dependency-install-help.md).

Version 1 supplies one built-in route for `task_runner` and `hook`: make, and
plain Git hooks through local `core.hooksPath`. It requires little setup.
Replacing it later requires rewiring and reviewing the same gate locally, in
hooks and in CI; do not rewrite fixed files during creation. `mise.toml` is
tailored. The AI writes the project's tool pins there. The scanner pin stays
in `tools/scanner-pin.json`. `.gitignore` is tailored too. Start from the
template's required lines and add the project's own, such as `.venv/`,
`node_modules/`, `target/` and `dist/`. `make check` names each required line
that is missing, and it fails when a later `!` line re-includes one. See
[ADR 0046](../adr/0046-tailored-gitignore-and-mise.md).
The six required lines are `__pycache__/`, `*.pyc`, `.cache/`, `.env`, `.tmp/`
and `.tools/`. The [negation check has a conservative limit](known-issues.md#t2-5-conservative-ignore-negation-check).

For `dependency_updates`, compare Renovate and, on GitHub, Dependabot after
checking their current maintenance and forge support. Recommend the route
appropriate to the chosen forge. A bot adds service or configuration work;
switching moves that configuration. Without a forge it is not applicable.
No named service or example is automatically approved.

For `scheduled_scan`, offer none, a forge job, or the user's own local scanner.
Recommend a forge job where the service offers one. Scheduling adds worker
and operating costs; moving a job requires revalidation. A local scan remains
an option without a forge; a forge scan job does not. Direct-dependency human
maintenance checks and automated transitive scans remain separate obligations.

A CI pipeline is the sequence of automated checks on the forge. For
`pipeline_location`, offer this repository or a shared repository.
Recommend this repository to avoid coupling. Local copies can duplicate work;
a shared pipeline adds coordination. Leaving the shared route means copying
and pinning the relevant logic. Without a forge, CI is not applicable.

## What remains a user decision?

Ask which `licence` and private security contact to use. Leave both Proposed
until the user chooses; never choose silently. Do not publish unlicensed work.
Recommend MIT, plus
a tailored `SECURITY.md`: do not open public issues for security problems;
report them through the forge's private reporting. On GitHub, that is private
vulnerability reporting at
`https://github.com/<owner>/<repo>/security/advisories/new`, which the user
turns on in the repository settings. On another forge, read that forge's
current docs. With no forge, use a private contact the user names. Suggest a
reply within a week, on a best-effort basis; the user chooses the reply time.
Say that only the latest release receives fixes. Alternatives are Apache-2.0,
another licence, or not yet. Not yet blocks publication. On GitHub, the issue
form may link security reports to the private form. Relicensing later requires
checking rights. This template's own code and docs are MIT
([ADR 0015](../adr/0015-licence.md)). Publishing this template still needs the
owner's authorization. The recommendation for new repositories is
[ADR 0048](../adr/0048-new-repository-licence.md).

For `tool_memory`, offer off or on with an accepted ADR. Recommend off. Turning
it on needs privacy review and a separately reviewed adapter change; turning
it off later can require deleting stored data. Do not edit global or personal
instructions. Tool files only import AGENTS.md or use its native support.

Ask whether `visual_identity` is wanted now, later or never. There is no
default; doing it now costs design time. Version 1 has no visual-identity module.

Ask whether exact infrastructure files need designation in `tier3_files`.
There is no default exception. Each designated path must be named by an
accepted `tier3_adr`, with scope, reason, owner role, compensating control and
review date. Review costs time; replacing identifying values can remove the
need for an exception. Outside those files, infrastructure details warn for
private projects and block public ones. Personal-pattern matches block both.

Optionally ask whether any photo or document must keep metadata. Recommend
no exceptions (`metadata_files: []`, `metadata_adr: null`): no review upkeep.
An exception needs exact paths in an accepted ADR, adds review work and warns
each run. Removing it later means cleaning the files; never infer an exception.
The AI runs `make strip-metadata FILE=path` only after the user's OK.

Ask the user to select the external personal-pattern file, represented by
`tier2_path` in the answers. There is no default storage choice. Never commit
the real path or contents; record "external user-managed path" and let the
user set `PROJECT_PRIVACY_FILE` locally. Moving it changes local configuration.
Only the privacy scanner and user-run helper read it. The user runs
`make privacy-init` in a private real terminal. Typed values and local offers
are visible; the closing summary contains only counts. The user can add values
or explicitly convert legacy literals. Agents never run
it. See [personal rules](../../template/files/docs/reference/personal-rules.md)
for help. Empty rules warn on every check and prove no personal-data coverage.
`make history-scan` checks secrets and personal rules over local history. The
push hook checks every pushed commit scope; use the manual scan in the chosen
scan schedule too.

Record `produces_runtime` from what the project actually outputs. If anything
runs, `logging_applicability` is required, regardless of profile. If nothing
runs, logging is not applicable, for any profile. Runtime records need fixed
messages, named values, decision reasons, stdout and a lossless JSON form;
no logging service is selected. The kickoff guide explains the full rule.

When `forge` is none, record pull requests, CI, native forge security, update
bots and forge scan jobs as not applicable, never passed. Local privacy,
review, version pins and honest evidence still apply. Read the actual hosted
forge's current security documentation for its version, plan and visibility
when one is selected, and record enabled and unavailable features and reasons.

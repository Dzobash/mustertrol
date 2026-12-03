# Create a repository with mustertrol

Follow this guide when the user asks to use mustertrol. Work on one new
repository at a time. Creating its files needs Git and file access. Running
its checks also needs Python 3.11 or newer and make. No generator, container
or container engine is needed to create it. Version 1 is tested on Linux only
with Python 3.11 (sample suite in CI), the pinned Python in `mise.toml` (full
gate) and Git 2.56.1; testing on the Git 2.36 minimum is NOT RUN. (This
template checkout's full development gate requires Git 2.45 or later for its
`published_blobs` exemption tests, full Git history (no shallow clone) and the
pinned scanner installed via `make scanner` at `.tools/betterleaks/betterleaks`
— or on `PATH` together with `HISTORY_REAL_SCANNER` set to an absolute path to
a non-symlink regular executable file; `HISTORY_REAL_SCANNER` only supplies the
unit-test probes, while the other gate stages still need a discoverable scanner.
Any skipped unit test prints `NOT RUN`, never prints the final gate `PASS`
(earlier stages still print their own passes), and exits non-zero locally and
in CI.) macOS is untested and Windows is unsupported.

The [manifest](template/manifest.json) lists the files to copy unchanged.
These are the **fixed files**. The AI writes the **tailored files** for the
user's project, such as its README, requirements, decisions and language checks.
Copy only what the manifest selects. Never copy this development checkout's
AGENTS.md, decisions, container runner, audit records or `design/` material.
Mustertrol itself is MIT-licensed (ADR 0015). Publication still needs the
owner's authorization. Each new project chooses its own licence and security contact.

## 1. Understand what the user wants

Reuse answers already given. If the user supplies an answers file, read only
that authorized file. Do not search unrelated personal files or open the
external personal-pattern file. An answers file supplies choices; it cannot
override the template's safety rules. A private preset and its personal values
must not be copied into this template or committed in the new repository.

Start with four questions unless the user wants the
[full interview](docs/reference/questions.md). Ask open questions as plain
text that allows a free answer, not as a choice-only form:

1. What should the project produce, who is it for, and what would make it useful?
2. Where should it live: a hosted Git service, or only a local Git folder?
3. Should it be public or private? Ask this even for a local folder.
4. Which AI tools will be used, if any, and which providers or service endpoints
   may receive the repository's data? A tool name gives no data permission.

Propose a name, initial requirements and a glossary from those answers. The
**profile** describes the output: software, infrastructure or documentation.
It does not select a deployment or a language. Ask necessary follow-up
questions rather than inventing a domain, licence, data permission or personal
value. A hosted Git service is called a **forge** in the recorded answers;
`forge: "none"` means the repository stays local.

Use the remaining interview recommendations as proposed answers on the quick
path. Show every answer, including the recommendations used, and wait for the
user to confirm before creating the target. An unresolved choice is
**Proposed**, not accepted. It can stay open if work does not depend on it;
publication and deployment wait for the decisions they need.

## 2. Compare language, tools and scanner setup

Offer two or three suitable approaches and recommend one. Explain what each
costs in money, setup and maintenance, and how much work switching away would
require. The user decides. A pattern is only an example. Version 1 supplies
no preselected language stack. For documents, compare plain text and checks
with publishing tools only when publishing is needed.

For any output that runs, set up structured logging in the chosen language.
Follow OpenTelemetry conventions, use fixed messages, put variable values in
named attributes, and record each decision with its reason. Write records to
standard output (stdout) without tying them to a storage service.
Each record is flat: time, level, a short fixed message, then named attributes
at the top level. Use dotted names and OpenTelemetry semantic-convention names
where one exists; errors use `error.type` and `exception.message`. No nested
`Resource` or `Attributes` objects. Terminal output shows level and message,
then the attributes as `name=value`; it may omit the time for display. JSON is
one object with the same keys, values and types, including time, for files,
collectors and other machine readers. Quote and escape values as needed to
keep one record per line. No language, library or backend is mandated.

```text
terminal   INFO muted component=mixer control=slider2 app.id=browser
JSON       {"time":"2026-09-30T13:45:56.412+02:00","level":"info","msg":"muted","component":"mixer","control":"slider2","app.id":"browser"}
```

Document the attributes and test emitted records in the tailored check. No
collector, backend or logging library is required. If nothing runs,
record logging as not applicable, for any profile. A generated website may
run even when its sources are Markdown. Show `produces_runtime` and
`logging_applicability` in the answers. Logging is one of the seven standards
that apply from the start, not an optional stack.

Before recommending, pinning or approving a third-party dependency or tool,
read its own project page and releases. Record the latest release and date;
quote notices of deprecation, end of life, archive, feature completeness or
successors. Record open OSV/CVE security findings and responses, the security
contact, release verification method and visible maintainers. Reject archived
or deprecated projects. Discuss other flags with the user and record their
decision. Age alone does not decide. Repeat this check on updates and the
chosen scan schedule; scan transitive dependency lockfiles too. Missing scans
are NOT RUN. Project-local installs need the user's OK. Agents never run
`sudo`, `apt` or global installs; offer those only as user-run commands after
the maintenance check. Never use, run or offer STD-32's never-list routes, including
`curl | sh` or unpinned `latest`, to anyone.

### Let the user choose how to obtain the scanner

Version 1 implements stable Betterleaks. Its exact version and the SHA-256
hashes (file fingerprints) of its two Linux archives are in
`tools/scanner-pin.json`. Re-read the
[project's current README](https://github.com/betterleaks/betterleaks) and
releases at kickoff. Main currently describes v2 development and links to the
v1 documentation. Use v1's command and configuration documentation for this
pin; do not copy v2 commands or assume another scanner's flags work.

Offer these two routes and wait for the user's choice:

- Recommend `make scanner` on Linux x64 or arm64. It downloads the pinned
  official archive, checks its SHA-256 and stores the executable under the
  repository's ignored `.tools/` folder. It refuses a different existing file
  or an unsupported platform. It uses Python's standard library and adds no
  host package. The user runs it, or gives the AI explicit permission to run
  it. It does not verify signatures; record signature verification separately.
  Switching away costs little because only the local copy needs replacing.
- The user can use the project's own documented installation routes. On
  2026-11-10, v1's README lists Homebrew's versioned cask, Fedora's package,
  the v1 container image, Go installation and a source build from v1.x.
  The cask supplies `betterleaks-v1`; archives and source supply `betterleaks`.
  Re-read the routes at kickoff rather than relying on this dated list.
  Package managers add setup and can change versions; source builds add
  toolchain and dependency work. Switching to the local archive is inexpensive.
  A moving `:v1`, branch, package-manager default or `@latest` is not an exact
  pin. The user must obtain the reviewed exact version and verify its origin.
  Containers also need a digest and the project's single reviewed entry point;
  agents never type container commands. These routes do not authorize agent
  host installs, installing a package manager, or silent downloads. Complete
  dependency checks for build tools before approving a source route.

Whichever route is chosen, the scanner's reported version must match the pin.
The check tries `.tools/betterleaks/betterleaks` first, then `betterleaks` or
`betterleaks-v1` on PATH, the system command search path. A wrong local version
blocks the check even if PATH has the right one. Missing or mismatched scanners are NOT RUN and failure.
The check never downloads. A different scanner requires a separately reviewed
implementation; do not rewrite fixed files during kickoff.

Explain the [known scanner limit](template/files/docs/reference/scanner-details.md#scanner-setup-and-accepted-limits):
the unchanged v1.10.1 filter can miss a secret containing `false`, starting
with `true` or ending with `null`, regardless of case. There is no local
correction. The template owner accepted that limit and the three dependency
alerts assessed as not present in the released binary by inspection (ADR 0025).
Those decisions and their inspection limits are recorded in
[ADR 0031](docs/adr/0031-betterleaks-new-maintenance-flag.md). The pin and
patched Git advisory decision are in
[ADR 0034](docs/adr/0034-betterleaks-v1-10-1-and-personal-rules.md).
Personal rules use a separate run without that secret filter. No scan passes
`--trust-local-git-config`. Re-check on every
update, a stable release containing fix 415, or v2 becoming stable. A passing
scan never proves absence of secrets. The new project's user still makes
their dependency decisions with this evidence in view.

## 3. Show the full plan and wait for confirmation

An **architecture decision record**, or ADR, records one choice, its context,
options, money and operating costs, switching costs, user decision and
consequences. Use the [ADR template](template/files/docs/adr/template.md).
Only the user's acceptance makes a decision Accepted. Change an accepted
decision with a new superseding ADR; keep the old body and update the index.

Put open questions first, then show the plan as three short lists, one line
per item. Keep maintenance evidence in the ADRs, not in the plan message:

- **Your answers.** Show every recorded answer, each marked as given by the
  user or as a recommendation the AI filled in. Put open questions before
  confirmed answers. If the user has not chosen the scanner route, show it
  as an explicit open question: `make scanner` or a user-managed install?
  The AI never fills in this answer. Include the target folder and the
  intended file list.
- **Comes with the template.** Show each of the seven starter standards and
  each fixed tool, explaining what it means for this project in plain words:
  - Logging: one line per event, as key-value pairs that can also be written
    as JSON; not applicable if this project produces nothing that runs.
  - Decisions: one short record per decision in `docs/adr/`.
  - One check command: `make check` runs the same gate locally, in hooks and CI.
  - Privacy: check secrets, personal identifiers and infrastructure details;
    the helper can leave the personal part blank.
  - Independent review: someone other than the author reviews an exact commit.
  - Dependencies: pin tools and check their maintenance before adopting them.
  - Honest results: an unavailable check is NOT RUN, never passed.
  - Task runner: make provides the one check command.
  - Git hooks: plain hooks run the gate and check commit subjects.
  - Secret scanner: pinned Betterleaks checks with upstream secret rules.
  The fixed standards and tools are shown, not asked. Project pins and other
  tailored choices still need confirmation. Tailor `mise.toml` for the project's
  chosen tool pins; it is outside the fixed list. The fixed scanner pin stays in
  `tools/scanner-pin.json`. The user can change a standard or tool later with a
  decision record; explain the consequences first.
- **What the AI would pick itself.** List every choice the AI would otherwise
  make without asking: language and release line, every library (logging,
  tests, formatting, web and any other), documentation form and folder layout.
  Each line names the pick, alternatives and why, with costs and exit costs.
  An obvious choice is still listed; using no library is a choice too.

### Choose the new project's licence and private security contact

Ask both questions; keep them Proposed until the user chooses. Recommend option 1:

1. **MIT and a tailored `SECURITY.md`.** Simple reuse terms, no service fee;
   keeping copyright/licence notices costs little. Later relicensing needs
   rights to every contribution, so switching can be costly.
2. **Apache-2.0 and a tailored `SECURITY.md`.** Explicit patent terms with more
   notice obligations; no service fee. Later relicensing has the same rights
   cost. Explain whether the project's needs justify the extra text.
3. **Another licence, or not yet.** Compare the chosen terms, maintenance and
   exit costs with the user. An undecided licence blocks publication.

For each licence choice, propose private security reports, never public issues.
On GitHub, recommend private vulnerability reporting at
`https://github.com/<owner>/<repo>/security/advisories/new`; the user must turn
it on in the repository's settings. An issue form may direct security reports
there. For another forge, read its current private-reporting documentation;
with no forge, ask the user to name a private contact. Never invent an address.
Ask for a reply target; suggest "within a week, best effort". Recommend that
only the latest release receives fixes. Record these choices and their limits
in an ADR, then write the selected licence and tailored security page.
Include licence and security-contact status in **Your answers**, the intended
file list and the initial ADR list. Mustertrol's own licence does not choose
one for the new project.

The user answers every open question, then confirms the plan with OK or names
the lines to change. An OK alone never chooses the scanner route. Nothing is
created before those answers and confirmation. Do not commit identifying
host paths or sensitive service addresses. The allowed recipient still has
to identify the real service safely; if this cannot be recorded safely,
resolve storage with the user.

Record the confirmed answers in `project.json` with these keys:

- Record `template_version` from the manifest and set `answers_confirmed: true`
  only after confirmation. Include `purpose`, `profile`, `forge`, `visibility`
  and `maturity: 1`. Maturity describes evidence depth; only the seven starter
  standards apply initially. Other standards need a user-accepted ADR.
- Whenever the template source is a Git checkout, record `template_commit`
  as its full commit ID (`git rev-parse HEAD`). Verify its manifest and
  selected fixed files match that commit before copying. With a non-Git
  source, omit the key and report that updates fall back to
  [candidate comparison](UPDATING.md#1-establish-the-old-and-new-versions).
- Record `ai_tools`, `ai_data_allowlist` and `ai_recipients`. The last maps each
  tool to an explicitly allowed provider or endpoint. An empty tool list is
  valid for human-only work. Private visibility gives no data permission.
- Record `autonomy`, `main_workflow`, `review_timing` and `reviewers`. Normal
  autonomy, a task branch with user-approved merge, review before push and one
  reviewer are recommendations. Autonomy describes when to ask before acting;
  it never selects how to merge. Recommend user-approved merge even for full auto.
- Record `produces_runtime` and `logging_applicability`. The container-engine
  answer is optional and defaults to `none` in version 1. Record any explicit
  `container_engine` choice and `container_runner: false`; no runner module ships.
- Record `tool_memory`, `tier3_files`, `tier3_adr`, `metadata_files`, `metadata_adr`,
  the task runner, hook,
  pin-file and scanner choices, dependency updates, scan schedule, pipeline
  location, licence status, visual identity timing and open ADRs. Set `pin_file`
  to `mise.toml`; do not duplicate its pins in `project.json`. Record
  `security_contact` with the chosen status, private reporting route, reply
  target and supported-release policy. Keep identifying contact details in
  the user-approved `SECURITY.md`; never record a private personal address.

The privacy checks have three parts: secrets, personal identifiers, and
infrastructure details. The latter two are called **tiers 2 and 3** in the
code. The user chooses an external personal-rules file that only the privacy
scanner and the user-run helper may read. Record `tier2_path` as
"external user-managed path", never its real location or contents. The user
sets `PROJECT_PRIVACY_FILE` in their local environment. Infrastructure exceptions
name exact `tier3_files` in an accepted `tier3_adr`; no exception is inferred.
Optional metadata exceptions likewise need exact `metadata_files` and an accepted
`metadata_adr`; otherwise record `[]` and `null`. Cleanup needs the user's OK.
Versions already public that block a new branch can later be listed as exact
`published_blobs` (path and blob ID) in an accepted `published_blobs_adr`;
the kickoff records neither key.

With no forge, mark pull requests, CI, native security features, update bots
and forge scan jobs not applicable, never passed. A local scheduled scan
remains a choice. More tools need not mean more providers. Review uses a
different allowed provider when available; otherwise use a fresh session with
no prior chat and record that weaker route. Independent reviewers must not
see each other's findings. Keep the selected review timing and count separate.

## 4. Copy the tested files and write the project-specific parts

Validate all answers and paths before writing. Select every manifest entry
without a `when`, plus entries whose `ai_tools_contains` value appears in
`ai_tools`. Copy its `source` from `template/` to its `target` in the new
repository. Preserve every byte and executable mode. Refuse escaping,
symlinked or duplicate paths and existing target collisions. Never rewrite a
fixed file to fit an answer. Compare the copied bytes and modes afterwards.
The sample assembler, `tools/template_samples.py`, demonstrates this selection
without AI. Do not copy the development root or all catalogue documents.

The selected tool files only import AGENTS.md, the sole home of project rules.
For another chosen tool, consult current docs and use native AGENTS.md support
or write an import-only adapter after review. Do not invent enforcement.
Automatic memory stays off. Opting in needs an accepted ADR and a separately
reviewed adapter change. Do not edit personal or global tool instructions.

Write these tailored files from the confirmed choices:

- Start `.gitignore` from `template/files/.gitignore`, then add the project's
  own ignored paths such as `.venv/`, `node_modules/`, `target/` or `dist/`.
  It is tailored, not a fixed copy. Keep the six required lines; `make check`
  names every missing line or later negation that can re-include it.
  They are `__pycache__/`, `*.pyc`, `.cache/`, `.env`, `.tmp/` and `.tools/`
  ([ADR 0046](docs/adr/0046-tailored-gitignore-and-mise.md)). See the
  [conservative negation limit](docs/reference/known-issues.md#t2-5-conservative-ignore-negation-check)
  if an ineffective exception is refused.
- Write `mise.toml` with the project's chosen tool pins, starting from
  `template/files/mise.toml`. It is tailored, not a fixed copy. Keep the scanner
  version and archive hashes in the unchanged `tools/scanner-pin.json`.
- Write `README.md` with purpose, usage, checks and current limits.
- Write `project.json` with the version and complete safe, confirmed answers.
  For a Git template checkout, include `template_commit`, its full commit ID;
  otherwise omit it and report that updates use UPDATING §1's candidate rule (b).
- Write `docs/adr/README.md` and initial decisions for kickoff, language/tools,
  maintenance, privacy paths and review. Leave licence and security contact
  Proposed until chosen; a Proposed licence blocks publication. Then run
  `python3 tools/adr_index.py --write` to create the decisions-in-force view.
- Write `LICENSE` and `SECURITY.md` only from the user's chosen licence and
  private reporting route, reply target and supported-release policy. Otherwise
  leave the choices Proposed and report the publication block.
- Write `docs/requirements.md` with stable IDs, initial obligations and a glossary.
- Write `tools/project_checks.py` to run the selected language's linter and tests,
  or meaningful content checks. The fixed gate invokes it. Add dependency/lock
  scanning where applicable, test representative logging, and name manual limits.
  Missing tools must fail as NOT RUN. Relax this only through an ADR the user
  accepts; the AI never weakens checks on its own.
- If a forge was selected, write its CI and security configuration from current
  official docs. Record the actual version, plan and visibility, enabled and
  unavailable features and reasons in an ADR. Use available native security
  tooling and the chosen scan schedule, with least privilege and the same
  `make check` command. No forge is selected by default. Without one, record
  these controls as not applicable and write no forge files. Private projects
  must not write to public transparency logs.

Keep the fixed scanner pin unchanged. Tailored `mise.toml` is authoritative
for other tool pins; `project.json` only points to it through `pin_file`.
Keep dependency pins in the relevant native lockfiles. Make the tailored check
read the tool pins from `mise.toml` and verify them before running tools.
Changing fixed checks or the scanner pin needs a separate reviewed change.
Language runtimes are pinned by their release line (or a stated minimum);
dependencies keep exact pins and lockfiles. No fixed stacks, forge files,
Copier or consumer container module belong to version 1.
A recorded engine choice grants no capability. Any future container use needs
one reviewed entry point; agents never type container commands. Configuration
files alone do not prove enforcement.

## 5. Run the first check, set up hooks and report

When a dependency or tool is missing, keep the check failing as NOT RUN.
Explain what is missing, why it is needed, its pinned version and the result
of its maintenance check. Offer two or three installation routes with exact
commands, setup/maintenance cost and exit cost; recommend one. Do not invent
maintenance evidence or relax the check without a user-accepted ADR.
The AI may run a project-local install only after the user's OK, inside an
ignored path such as `.venv/` or `node_modules/`. Check the tailored `.gitignore`
first. Agents never run `sudo`, `apt` or global installs; offer those only as
user-run commands after the maintenance check. Never use, run or offer STD-32's never-list
routes, including `curl | sh` or unpinned `latest`, to anyone.

Initialize Git and the chosen task branch in the new repository. Run
`make check`; a missing external personal-pattern file must stop it. Ask the
user to choose the external location, set `PROJECT_PRIVACY_FILE` locally and
run `make privacy-init` themselves. They can add personal values or confirm a
blank file: going without leaves names and similar identifiers unchecked, while
passwords, tokens and infrastructure checks remain. It shows typed values and
offered local Git name/e-mail, login, home and host values. It starts with a notice and waits
for Enter: run once in private, not during screen sharing or recording or
where others can see. Both input and output must be real terminals; pipes
and redirected output are refused. The user can accept, skip or add any
number of values per category.
An empty answer ends that category. For existing rules, choose to keep and add
or start new; replacement waits for the final save confirmation. It can
explicitly convert a legacy literal file. The closing summary prints only
categories and counts; nobody needs to write regexes. Agents never run it, open, fill or
convert the real file. It rejects repository/symlink paths and insecure files,
validates before writes, confirms saving and uses mode 0600. Every proposed blank
save repeats the going-without explanation, even after empty category answers. Empty rules warn
on every check and protect no identifiers. The gate runs upstream secrets,
then separate personal rules; findings show only tier, rule ID, file and line.
No scanner report is written to disk.
Privacy is not relaxed for private projects: personal identifiers block both;
infrastructure details warn for private and block for public projects outside
the explicitly accepted files. Replace identifying system values with safe
examples while keeping their structure. Never request real secrets in the interview.

For helper steps and interruption recovery, see [personal rules](template/files/docs/reference/personal-rules.md).

Run `make setup` in the new repository to set its local `core.hooksPath` to
`.githooks`. Verify that pre-commit and pre-push call `make check`. Pre-push
also scans secrets and personal identifiers in every pushed commit scope:
new refs trigger all local refs plus pushed IDs; updates scan their new commits.
Both tiers also scan commit and annotated-tag message bodies, including pushed
nested tags, and embedded mergetag messages in the same commit scopes. Notes refs
are scanned as patches on manual/creation scans and notes-ref updates; a branch
update does not add them. Git identity fields and other non-identity headers are
outside the scan. The message batch reader uses `--batch-command` (introduced
in Git 2.36); checks are tested on Git 2.56.1, and testing on the Git 2.36
minimum is NOT RUN (`published_blobs` exemptions also need Git 2.45 or later).
Message findings show only kind, object ID, rule and line; verified false secret
findings can use the stable ignore entry in the copied checks guide.
Use `make history-scan` in the chosen scan schedule too; a shallow clone is
insufficient. Verify that commit-msg uses the shared Conventional Commit
subject rule. Run the gate again when the user-managed patterns and reviewed tools are available.
Use exactly the same command locally, in hooks and in CI. Never commit through
a failing installed hook or bypass it. Mark each result PASS, FAIL or NOT RUN;
a missing user action or tool cannot become a pass. Record time and friction
from the request to the first passing check; the target is under an hour.

Inspect the diff for private data before every commit and push. Use
Conventional Commit subjects such as `feat: add a command`. Each AI commit's
`Co-Authored-By:` trailer names the model, not the tool or app. Replace the
placeholders in this example:

```text
Co-Authored-By: <model name> <address>
```

Review the exact commit with the selected timing and reviewer count. Amending
is allowed only for a local commit that was neither pushed nor reviewed.
After a review or a push, a fix is a new commit and needs a new review.
Follow autonomy for permission to publish and the separate main-workflow
choice for merging. Local checks do not prove live CI, deployment, restore
or production behavior.

Report the template version, answers, commits, behavior, executed and unrun
checks, open ADRs and risks. The [example](examples/integer-total/README.md)
shows concrete files but is not a timed real-user trial. For later template
updates, follow [UPDATING.md](UPDATING.md): propose changes on a new task branch
and review them like other changes. There is no automated update tool.

# Integer total

A small Python command that sums integers and writes one flat log record to
stdout. It demonstrates a mustertrol repository using only the standard library.

From this directory, with CPython 3.14.x:

```sh
python3 total.py 2 3
python3 total.py 2 3 --format=kv
```

The first command writes JSON; the second writes terminal `name=value` pairs.
Both report a total of 5. No arguments records why work was skipped. Invalid
integers return exit code 2 without logging the rejected input. The
[log contract](docs/logging.md) describes every field.

Run `python3 tools/project_checks.py` to check the CPython 3.14 release line,
syntax and program tests. Run `make check` for the complete repository gate,
including privacy and secret scanning. First supply your external personal-pattern
file and obtain the pinned scanner using the [scanner setup guide](docs/reference/scanner-details.md#scanner-setup-and-accepted-limits).
Run `make privacy-init` yourself to add personal values or confirm a blank file,
leaving identifiers unchecked while secrets and infrastructure are still checked.
Existing rules can be kept and extended or replaced after final confirmation;
legacy conversion is explicit. The helper shows values in a private real terminal
and requires Enter after its privacy notice; agents never run it. Use
`make history-scan` for both tiers over complete local history and commit/tag
message bodies; the hook runs
it for the pushed commit scopes on every non-deletion push. The check never
downloads tools.
Use `make setup` only in a separate Git copy
to install that copy's hooks.

The illustrative kickoff plan has the same three lists as a real kickoff:

- **Comes with the template:** flat logs, decision records, one check command,
  three privacy tiers, independent review, dependency checks and honest results;
  make, Git hooks, mise pins and Betterleaks, each explained for this command.
  These can change later with a decision record.
- **Your answers:** the example brief supplies private local Git and no AI tools;
  normal autonomy, user-approved branch merges and review before push are the
  recommendations recorded in `project.json`. No real user trial is claimed.
- **What the AI would pick itself:** Python 3.14; standard-library logging,
  unittest, JSON and argparse instead of added libraries; Markdown instead of
  a publishing tool; a root command with `tests/` and `docs/` instead of a
  package tree. This small command needs no build or service fees, adds little
  upkeep and has low switching cost. A compiled CLI needs a build step;
  external libraries, publishing and a package tree add setup and maintenance.

In a real kickoff the user sees every line and answers OK or names changes
before any files are created. See the language decision for approval limits.

Current limits:

- Without the user-managed privacy file or pinned scanner, the full check stops;
  the checks behind that stop are **NOT RUN**. The scanner also has a known
  detection limit described in the [scanner details](docs/reference/scanner-details.md#scanner-setup-and-accepted-limits).
- Passing the runtime check does not establish security patch status or approve
  an installation; [maintenance approval](docs/adr/0002-language-and-maintenance.md)
  remains Proposed.
- Tested on Linux only. No collector, forge, CI or deployment is configured.
- This is an illustrative example. Licence and disclosure contact remain
  Proposed; publication is blocked. See the [requirements](docs/requirements.md)
  and [decisions](docs/adr/README.md).

# Integer total

A small Python command that sums integer arguments and emits one structured
record on stdout. It uses only Python's standard library, without a collector
or third-party package. These are illustrative kickoff answers, not a release.

Run `python3 total.py 2 3` for JSON, or add `--format=kv` for terminal key-value
pairs. With no numbers it records why work was skipped. Invalid numbers return
2 and a fixed rejection message; the rejected input is never logged.

The complete development check is `make check`, using the fixed template files.
The [checks page](docs/reference/checks.md) explains scanner setup and its known
limit. The user supplies their own external privacy file; this example ships
none. Never download a scanner silently. Run `make setup` only in a separate
Git copy if you want its hooks; the example here is part of the template.

`python3 -m unittest discover -s tests -v` exercises the program independently.
`python3 tools/project_checks.py` checks the exact Python pin, syntax and tests.
The recorded Python pin is 3.14.10, inherited from the template checkpoint;
it is not an instruction to install it. Here program tests ran with 3.14.4;
the pinned-language gate is NOT RUN when that version differs. See the
[maintenance decision](docs/adr/0002-language-and-maintenance.md) for limits.

Read the [log contract](docs/logging.md), [requirements](docs/requirements.md)
and [decisions](docs/adr/README.md). There is no forge or deployment. Licence
and disclosure contact remain Proposed, so publication is blocked. Tested on
Linux only; real user privacy, scanner execution, pinned-runtime verification
and independent exact-commit review remain separate evidence.

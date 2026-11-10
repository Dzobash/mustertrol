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
file and obtain the pinned scanner using the [checks guide](docs/reference/checks.md).
The check never downloads tools. Use `make setup` only in a separate Git copy
to install that copy's hooks.

Current limits:

- Without the user-managed privacy file or pinned scanner, the full check stops;
  the checks behind that stop are **NOT RUN**. The scanner also has a known
  detection limit described in the checks guide.
- Passing the runtime check does not establish security patch status or approve
  an installation; [maintenance approval](docs/adr/0002-language-and-maintenance.md)
  remains Proposed.
- Tested on Linux only. No collector, forge, CI or deployment is configured.
- This is an illustrative example. Licence and disclosure contact remain
  Proposed; publication is blocked. See the [requirements](docs/requirements.md)
  and [decisions](docs/adr/README.md).

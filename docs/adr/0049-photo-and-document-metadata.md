# 0049: Fail on photo and document metadata and offer cleanup

Status: Accepted (owner, 2026-11-29)

## Context

Secret scanning skips some media and documents. Those files can disclose
identity, devices, locations and earlier content through their metadata.

## Decision

Check photos and documents in the current tracked and nonignored untracked
inventory, including Git-binary files. Findings name kinds and places only.
Metadata fails the gate, with the PDF warnings specified below. Offer cleanup;
the AI runs it only after the user's OK. Back up originals before atomic
writes and re-check them. Retaining metadata requires exact `metadata_files`
paths and an accepted `metadata_adr` that names every path; warn each run.

Remove dates from supported photos and Office/ODF properties. PDF dates and
ordinary Creator/Producer stay warnings; identifying paths fail. This records
the coordinator's date-removal recommendation, which the owner did not object
to and may still change. Keep image orientation and colour information.
Document comments and tracked changes are content and must be resolved by the
user in the application. Check embedded supported images; clean them inside
OOXML/ODF. Use only the Python standard library this round.

## Options and costs

- Fail plus cleanup (chosen): local parsing and review cost, no service or
  library fee. Original backups allow recovery. Switching means changing the
  check and its recorded policy.
- Warn only: less interruption, but permits identifying metadata to be committed.
- Strip automatically: less manual work, but changes files without the user's
  OK and may change content. Rejected.

## Open question and limits

PDF cleanup needs a maintenance-checked library and an owner decision. No
library is selected or approved here; users export clean copies for now.
Visible PDF/Office text is not compared with personal rules. Video and audio
are out of scope. Metadata already committed stays in history; removing it
needs an owner-approved history rewrite. The conservative ignore-negation
class T2-5 remains open. These checks do not prove absence of private data.

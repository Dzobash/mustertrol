# STD-01: Structured logging

## Purpose

Understand decisions without coupling to a backend.

## Levels

Starter status: **active**.

Activation level: **1**. For available standards, no level-1 duty applies until an owner ADR activates them.
Active starter standards apply from the first commit; later evidence follows maturity.

- **1 — first commit:** Use OpenTelemetry conventions, fixed messages and values as named attributes; log decisions with their reason to stdout, backend-neutral. Applies wherever the repository produces something that runs; outputs with nothing that runs are not applicable. Every log record is one line of key-value pairs that can be represented as JSON without loss; JSON is the form for machine readers.
- **Later readiness:** 2: Check the attribute reference against emitted keys and OTel conventions. 3: verify collector behavior and retention.

## Applies to

Wherever the repository produces something that runs, including software and
infrastructure runtime outputs. A repository with nothing that runs records **not applicable**, for any profile.
Do not infer that a website is docs-only because its sources are Markdown.

## How checked

Human log-contract review and chosen-language tests for fixed messages, named attributes, decision reasons and stdout. Outputs with nothing that runs record not applicable.

Human evidence is explicit; a document existing does not prove an operational
control. See [actual check coverage](../docs/reference/checks.md). Inactive higher
levels are not a claim of readiness. Tools mentioned here are examples unless
an accepted ADR chose them.

## Opt out

Use a Proposed ADR, accepted by the owner before exemption, naming STD-01, scope,
reason, owner role, compensating control, review date and re-entry condition.
The no-runtime case is not applicable by definition; record that in kickoff.
Other opt-outs need an accepted ADR. A pattern example is not an exemption.

## Record format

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

## References

[OpenTelemetry log data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
and [semantic conventions](https://opentelemetry.io/docs/specs/semconv/).
The stdout/fixed-message/reason policy is the template standard; no collector
or vendor-specific backend is required. No logging library is selected here.

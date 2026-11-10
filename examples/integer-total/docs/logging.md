# Log contract

Each invocation writes one record on stdout. JSON is the default for machines;
`--format=kv` writes the same record as `key=<JSON value>` pairs on one line.
Parsing JSON values after equals signs preserves objects, spaces and types.
The format follows the [OpenTelemetry log data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
without claiming to be an OTLP transport or requiring an SDK or collector.

| Field | Type and meaning |
| --- | --- |
| Timestamp | Integer Unix time in nanoseconds. |
| SeverityNumber / SeverityText | 9 / INFO for normal results; 13 / WARN for rejected input. |
| Body | Fixed `Total calculated`, `Work skipped` or `Input rejected` message. |
| Resource | Object with `service.name` equal to `integer-total`. |
| Attributes | Object containing the named decision attributes below. |
| input.count / result.total | Integer count and total, present for valid input. |
| decision / reason | Fixed `sum` / `integers-supplied`, `skip` / `no-input`, or `reject` / `invalid-integer`. |

Timestamp, severity, body and resource follow the OTel concepts; the attributes
for this command are application-specific. Raw input is never logged. Program
tests prove stdout, fixed messages, decision reasons and lossless formatting.
Collector behavior and retention are NOT RUN because neither is configured.

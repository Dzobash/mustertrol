# Log contract

Each invocation writes one record on stdout. JSON is the default for machines;
`--format=kv` writes level and a short fixed message, then `name=value` pairs.
Each record is flat: `time`, `level`, `msg`, then named attributes at the top
level. There are no nested `Resource` or `Attributes` objects. For example:

```text
INFO totalled time="2026-09-30T13:45:56.412+02:00" service.name=integer-total input.count=2 result.total=5 decision=sum reason=integers-supplied
{"time":"2026-09-30T13:45:56.412+02:00","level":"info","msg":"totalled","service.name":"integer-total","input.count":2,"result.total":5,"decision":"sum","reason":"integers-supplied"}
```

Terminal levels are uppercase; JSON levels are lowercase. Simple string values
are bare tokens; other strings are JSON quoted and escaped, including strings
that could be confused with JSON numbers, booleans or null. Non-string values
use JSON syntax. Both forms preserve the same keys, values and types on one
line, including escaped newlines. The fixed message is a single word.

| Field | Type and meaning |
| --- | --- |
| time | ISO 8601 timestamp with UTC offset. |
| level | `info` for normal results; `warn` for rejected input. |
| msg | Fixed `totalled`, `skipped` or `rejected` message. |
| service.name | String `integer-total`. |
| input.count / result.total | Integer count and total, present for valid input. |
| decision / reason | Fixed `sum` / `integers-supplied`, `skip` / `no-input`, or `reject` / `invalid-integer`. |
| error.type / exception.message | On rejection: `ValueError` / `expected integer arguments`; never raw exception text containing input. |

`service.name`, `error.type` and `exception.message` use OpenTelemetry names;
the decision, reason, count and total are application-specific. This flat
presentation does not claim to be an OTLP transport and needs no SDK or collector.
Raw input is never logged. Program
tests prove stdout, fixed messages, decision reasons and lossless formatting.
Collector behavior and retention are NOT RUN because neither is configured.

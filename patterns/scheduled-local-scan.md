# Scheduled local scans

Use when repositories need security monitoring independent of a forge or bot.
Do not use a runner connected to production or give it deployment credentials.
Cost: an isolated worker, database refresh, patching, alert ownership and storage.
Exit cost: OTLP records can be sent to another collector/backend unchanged.

```text
nightly timer -> isolated worker -> refreshed databases -> pinned scanners
              -> OTLP collector -> chosen backend -> missing-run alert
```

For example, a Debian LXC may use a systemd timer. This is an option, not an
infrastructure choice. Record runtime, repositories, maintenance-check schedule,
collector, retention, credentials and alert owner in an ADR before installation.
Fetch only from approved sources, without repository hooks or tasks. Use clean
disposable copies; scan unpushed local changes at the local gate as well.
Every scanner needs the same maintenance check as every other dependency.

Emit one fixed-body OpenTelemetry log per check, even on execution failure.
Use the OTel Logs data model and OTLP JSON mapping, not arbitrary JSON called
OTLP. Repo is an opaque approved alias; never a URL, home path or personal name.
Custom attributes use the mustertrol namespace. Tool failures produce not_run;
never turn them into a zero-finding pass. Separate finding severity from log
severity. An expected-run heartbeat makes absence alertable too.

```json
{
  "resourceLogs": [{
    "resource": {"attributes": [
      {"key": "service.name", "value": {"stringValue": "repository-scan"}}
    ]},
    "scopeLogs": [{
      "scope": {"name": "mustertrol.scan"},
      "logRecords": [{
        "timeUnixNano": "1794182400000000000",
        "observedTimeUnixNano": "1794182400000000000",
        "severityNumber": 9,
        "severityText": "INFO",
        "body": {"stringValue": "repository check completed"},
        "attributes": [
          {"key": "mustertrol.repo", "value": {"stringValue": "repo-01"}},
          {"key": "mustertrol.tool", "value": {"stringValue": "scanner"}},
          {"key": "mustertrol.tool.version", "value": {"stringValue": "record-actual-version"}},
          {"key": "mustertrol.check", "value": {"stringValue": "dependencies"}},
          {"key": "mustertrol.status", "value": {"stringValue": "pass"}},
          {"key": "mustertrol.finding.severity", "value": {"stringValue": "none"}},
          {"key": "mustertrol.finding.count", "value": {"intValue": "0"}}
        ]
      }]
    }]
  }]
}
```

Status vocabulary: pass, fail, not_run. Unknown count omits the count attribute
on not_run; it must not imply zero findings. No finding values, file names,
commit messages, author identities or scanner diagnostics reach telemetry.
Test a positive fixture, execution failure, missed timer and collector outage.
This pattern ships no installed timer or backend and claims no live result.

Sources checked 2026-11-09:
[OTel Logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/),
[OTLP JSON mapping](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding).

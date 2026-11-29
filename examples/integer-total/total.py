"""Sum integers; preserve the same typed record in JSON and terminal output."""
import argparse
from datetime import datetime, timezone
import json
import re


def total_record(values, timestamp):
    """Pure policy: choose the operation and record a fixed reason."""
    record = dict(time=timestamp, level="info", msg="totalled")
    record.update({"service.name": "integer-total", "input.count": len(values),
                   "result.total": sum(values), "decision": "sum",
                   "reason": "integers-supplied"})
    if not values:
        record.update(msg="skipped", decision="skip", reason="no-input")
    return record


def terminal_value(value):
    """Bare simple strings; JSON quoting preserves other values and types."""
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", value) and value not in {"true", "false", "null", "NaN", "Infinity"}:
        return value
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True)


def render(record, output_format):
    """One flat object, or level and fixed message followed by named pairs."""
    if output_format == "json":
        return json.dumps(record, separators=(",", ":"), ensure_ascii=True)
    if output_format == "kv":
        pairs = " ".join(key + "=" + terminal_value(value)
                         for key, value in record.items() if key not in {"level", "msg"})
        return record["level"].upper() + " " + record["msg"] + " " + pairs
    raise ValueError("unsupported output format")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Sum integers and log the decision")
    parser.add_argument("values", nargs="*")
    parser.add_argument("--format", choices=("json", "kv"), default="json")
    args = parser.parse_args(argv)
    try:
        values = [int(value) for value in args.values]
    except ValueError:
        record = dict(time=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                      level="warn", msg="rejected")
        record.update({"service.name": "integer-total", "decision": "reject",
                       "reason": "invalid-integer", "error.type": "ValueError",
                       "exception.message": "expected integer arguments"})
        print(render(record, args.format))
        return 2
    print(render(total_record(values, datetime.now(timezone.utc).isoformat(timespec="milliseconds")), args.format))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

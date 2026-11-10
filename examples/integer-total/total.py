"""Sum integers; preserve the same typed record in JSON and terminal output."""
import argparse
import json
import time


def total_record(values, timestamp):
    """Pure policy: choose the operation and record a fixed reason."""
    record = dict(Timestamp=timestamp, SeverityNumber=9, SeverityText="INFO",
                  Body="Total calculated", Resource={"service.name": "integer-total"},
                  Attributes={"input.count": len(values), "result.total": sum(values),
                              "decision": "sum", "reason": "integers-supplied"})
    if not values:
        record.update(Body="Work skipped")
        record["Attributes"].update(decision="skip", reason="no-input")
    return record


def render(record, output_format):
    """JSON values after each equals sign preserve nested objects and types."""
    if output_format == "json":
        return json.dumps(record, separators=(",", ":"), ensure_ascii=True)
    if output_format == "kv":
        return " ".join(key + "=" + json.dumps(value, separators=(",", ":"), ensure_ascii=True)
                        for key, value in record.items())
    raise ValueError("unsupported output format")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Sum integers and log the decision")
    parser.add_argument("values", nargs="*")
    parser.add_argument("--format", choices=("json", "kv"), default="json")
    args = parser.parse_args(argv)
    try:
        values = [int(value) for value in args.values]
    except ValueError:
        record = dict(Timestamp=time.time_ns(), SeverityNumber=13, SeverityText="WARN",
                      Body="Input rejected", Resource={"service.name": "integer-total"},
                      Attributes={"decision": "reject", "reason": "invalid-integer"})
        print(render(record, args.format))
        return 2
    print(render(total_record(values, time.time_ns()), args.format))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

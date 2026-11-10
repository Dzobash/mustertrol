import contextlib
import io
import json
import unittest
import total


def parse_pairs(text):
    level, message, text = text.split(" ", 2)
    result = {"level": level.lower(), "msg": message}
    decoder = json.JSONDecoder()
    while text:
        key, text = text.split("=", 1)
        if text.startswith('"'):
            value, consumed = decoder.raw_decode(text)
        else:
            token = text.split(" ", 1)[0]
            consumed = len(token)
            try:
                value = json.loads(token)
            except ValueError:
                value = token
        result[key] = value
        text = text[consumed:].lstrip()
    return result


class TotalTests(unittest.TestCase):
    def test_sum_and_empty_decision(self):
        record = total.total_record([2, -3, 5], 123)
        self.assertEqual(record["result.total"], 4)
        self.assertEqual(record["msg"], "totalled")
        self.assertEqual(set(record), {"time", "level", "msg", "service.name",
                                      "input.count", "result.total", "decision", "reason"})
        skipped = total.total_record([], 123)
        self.assertEqual(skipped["decision"], "skip")
        self.assertEqual(skipped["reason"], "no-input")
        self.assertEqual(skipped["msg"], "skipped")

    def test_terminal_and_json_preserve_identical_typed_records(self):
        record = total.total_record([2, 3], "2026-09-30T13:45:56.412+02:00")
        for value in ('quoted " value=with spaces\nand newline', "true", "false", "null",
                      "trueAlias", "falsehood", "null-value", "123", "NaN", "Infinity",
                      "", True, None, 42, 1.5):
            record["test.value"] = value
            self.assertEqual(json.loads(total.render(record, "json")), record)
            self.assertEqual(parse_pairs(total.render(record, "kv")), record)
            self.assertEqual(len(total.render(record, "kv").splitlines()), 1)
        self.assertTrue(total.render(record, "kv").startswith('INFO totalled time='))
        self.assertIn('service.name=integer-total input.count=2 result.total=5', total.render(record, "kv"))

    def test_cli_stdout_and_private_input_not_logged(self):
        for output_format in ("json", "kv"):
            for argv, status, message in ((["2", "3"], 0, "totalled"),
                                          ([], 0, "skipped"),
                                          (["synthetic-invalid-input"], 2, "rejected")):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    self.assertEqual(total.main(["--format=" + output_format, *argv]), status)
                self.assertEqual(err.getvalue(), "")
                self.assertEqual(len(out.getvalue().splitlines()), 1)
                record = json.loads(out.getvalue()) if output_format == "json" else parse_pairs(out.getvalue().strip())
                self.assertEqual(record["msg"], message)
                self.assertFalse(any(isinstance(v, (dict, list)) for v in record.values()))
                self.assertNotIn("synthetic-invalid-input", out.getvalue())
                if status == 2:
                    self.assertEqual(record["error.type"], "ValueError")
                    self.assertEqual(record["exception.message"], "expected integer arguments")

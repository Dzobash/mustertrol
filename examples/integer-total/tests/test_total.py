import contextlib
import io
import json
import unittest
import total


def parse_pairs(text):
    result = {}
    decoder = json.JSONDecoder()
    while text:
        key, text = text.split("=", 1)
        value, consumed = decoder.raw_decode(text)
        result[key] = value
        text = text[consumed:].lstrip()
    return result


class TotalTests(unittest.TestCase):
    def test_sum_and_empty_decision(self):
        record = total.total_record([2, -3, 5], 123)
        self.assertEqual(record["Attributes"]["result.total"], 4)
        self.assertEqual(record["Body"], "Total calculated")
        skipped = total.total_record([], 123)
        self.assertEqual(skipped["Attributes"]["decision"], "skip")
        self.assertEqual(skipped["Attributes"]["reason"], "no-input")

    def test_terminal_and_json_preserve_identical_typed_records(self):
        record = total.total_record([2, 3], 123)
        record["Attributes"]["test.value"] = 'quoted " value=with spaces\nand newline'
        self.assertEqual(json.loads(total.render(record, "json")), record)
        self.assertEqual(parse_pairs(total.render(record, "kv")), record)
        self.assertEqual(len(total.render(record, "kv").splitlines()), 1)

    def test_cli_stdout_and_private_input_not_logged(self):
        for argv, status, body in ((["2", "3"], 0, "Total calculated"),
                                   ([], 0, "Work skipped"),
                                   (["synthetic-invalid-input"], 2, "Input rejected")):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(total.main(argv), status)
            self.assertEqual(err.getvalue(), "")
            self.assertEqual(len(out.getvalue().splitlines()), 1)
            self.assertEqual(json.loads(out.getvalue())["Body"], body)
            self.assertNotIn("synthetic-invalid-input", out.getvalue())

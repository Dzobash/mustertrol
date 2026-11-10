"""Exercise the fixed check users receive, with synthetic files only."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

FIXED = Path(__file__).resolve().parents[1] / 'template/files'
sys.path.insert(0, str(FIXED / 'tools'))
spec = importlib.util.spec_from_file_location('consumer_check', FIXED / 'tools/check.py')
consumer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(consumer)


class CheckTests(unittest.TestCase):
    def test_structure_blocks_faults_in_copied_tool(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            root = Path(scratch)
            target = root / 'README.md'
            for body in ('# Title\n\n[missing](absent.md)\n', '# Title\ntrailing \n', '# Title\n<<<<<<< ours\n', '# Title'):
                target.write_text(body)
                with self.assertRaises(ValueError):
                    consumer.structure([target])
            target.write_text('# Title\n')
            consumer.structure([target])

    def test_gate_stops_before_secret_scanner_when_patterns_missing(self):
        # An assembled gate also runs this path in the sample suite. Here prove
        # that a refused privacy stage cannot reach a scanner or downstream tool.
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            (Path(scratch) / 'project.json').write_text('{"maturity": 1, "visibility": "private"}')
            with patch.object(consumer, 'source_files', return_value=[]), patch.object(consumer, 'validate'), patch.object(consumer, 'structure'), patch.object(consumer, 'instruction_check'), patch.object(consumer, 'pattern_path', return_value=Path('/synthetic/missing')), patch.object(consumer, 'scan', side_effect=ValueError('tier 2 NOT RUN')), patch.object(consumer, 'secrets') as secrets:
                with self.assertRaisesRegex(ValueError, 'NOT RUN'):
                    consumer.main()
                secrets.assert_not_called()

import importlib.util
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "analyze_telemetry", PROJECT / "scripts" / "analyze_telemetry.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class AnalyzeTelemetryTests(unittest.TestCase):
    def test_sample_summary_and_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            summary = MODULE.analyze(PROJECT / "tests" / "telemetry_sample.csv", output)
            self.assertEqual(summary["sample_count"], 3)
            self.assertEqual(summary["jitter_p99_us"]["maximum"], 6)
            self.assertEqual(summary["interrupt_to_task_p99_us"]["maximum"], 16)
            self.assertEqual(summary["minimum_ever_free_heap_bytes"], 30720)
            self.assertEqual(summary["minimum_stack_high_water_mark_words"]["periodic"], 180)
            self.assertTrue((output / "metrics.csv").exists())
            self.assertTrue((output / "SUMMARY.md").exists())

    def test_rejects_log_without_metrics(self):
        metrics, tasks = MODULE.parse_telemetry(["BOOT,test\n"])
        with self.assertRaises(ValueError):
            MODULE.summarize(metrics, tasks)


if __name__ == "__main__":
    unittest.main()

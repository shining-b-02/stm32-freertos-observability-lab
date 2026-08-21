import importlib.util
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "aggregate_hardware_runs", PROJECT / "scripts" / "aggregate_hardware_runs.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def write_run(path: Path, jitter_values: tuple[int, int], load_delta: int) -> None:
    lines = [
        "M,uptime_ms,jitter_p99_us,irq_p99_us,spi_p99_us,i2c_p99_us,free_heap,min_heap,button_drop,uart_err,spi_err,i2c_err",
        f"M,5000,{jitter_values[0]},50,90,10000,42800,42120,0,0,0,0",
        f"M,6000,{jitter_values[1]},55,100,10010,42800,42120,0,0,0,0",
        "T,5000,periodic,100,180,5,1",
        "T,5000,cpu-load,200,125,1,1",
        "T,5000,IDLE,700,100,0,1",
        "T,10000,periodic,200,180,5,1",
        f"T,10000,cpu-load,{200 + load_delta},125,1,1",
        f"T,10000,IDLE,{1600 - load_delta},100,0,1",
        "",
    ]
    path.parent.mkdir(parents=True)
    path.write_text("\n".join(lines), encoding="utf-8")


class AggregateHardwareRunsTests(unittest.TestCase):
    def test_reduce_run_computes_tail_and_runtime_share(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "load-25" / "run-01" / "raw.csv"
            write_run(raw, (24, 30), load_delta=300)
            run_input = MODULE.RunInput(25, 1, raw)

            result = MODULE.reduce_run(run_input, warmup_ms=5000)

            self.assertEqual(result["jitter_p99_us"], 30)
            self.assertEqual(result["irq_p99_us"], 55)
            self.assertEqual(result["minimum_heap_bytes"], 42120)
            self.assertAlmostEqual(result["cpu_load_runtime_share_percent"], 30.0)
            self.assertEqual(result["minimum_free_stack_words"]["cpu-load"], 125)

    def test_matrix_writes_run_dispersion_and_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "raw"
            output = Path(directory) / "report"
            write_run(root / "load-25" / "run-01" / "raw.csv", (24, 30), 300)
            write_run(root / "load-25" / "run-02" / "raw.csv", (20, 22), 400)

            result = MODULE.analyze_matrix(root, output, warmup_ms=5000)
            summary = result["summary"][0]

            self.assertEqual(summary["run_count"], 2)
            self.assertEqual(summary["jitter_p99_us_median"], 26.0)
            self.assertEqual(summary["jitter_p99_us_minimum"], 22.0)
            self.assertEqual(summary["jitter_p99_us_maximum"], 30.0)
            self.assertEqual(summary["cpu_load_runtime_share_percent_median"], 35.0)
            self.assertTrue((output / "runs.csv").exists())
            self.assertTrue((output / "summary.json").exists())
            self.assertIn("자동 집계", (output / "REPORT.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

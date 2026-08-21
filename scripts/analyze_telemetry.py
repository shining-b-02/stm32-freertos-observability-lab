#!/usr/bin/env python3
"""Normalize firmware telemetry and generate a hardware evidence summary."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path
from typing import Iterable

METRIC_COLUMNS = [
    "uptime_ms",
    "jitter_p99_us",
    "irq_p99_us",
    "spi_p99_us",
    "i2c_p99_us",
    "free_heap",
    "min_heap",
    "button_drop",
    "uart_err",
    "spi_err",
    "i2c_err",
]
TASK_COLUMNS = [
    "uptime_ms",
    "task_name",
    "runtime_us",
    "stack_min_words",
    "priority",
    "state",
]


def parse_telemetry(lines: Iterable[str]) -> tuple[list[dict[str, int]], list[dict[str, int | str]]]:
    metric_rows: list[dict[str, int]] = []
    task_rows: list[dict[str, int | str]] = []
    for fields in csv.reader(lines):
        if not fields or fields[0] in {"BOOT", ""}:
            continue
        if fields[0] == "M" and len(fields) == len(METRIC_COLUMNS) + 1:
            if fields[1] == "uptime_ms":
                continue
            metric_rows.append({name: int(value) for name, value in zip(METRIC_COLUMNS, fields[1:])})
        elif fields[0] == "T" and len(fields) == len(TASK_COLUMNS) + 1:
            values: dict[str, int | str] = {"task_name": fields[2]}
            for name, value in zip(TASK_COLUMNS, fields[1:]):
                if name != "task_name":
                    values[name] = int(value)
            task_rows.append(values)
    return metric_rows, task_rows


def summarize(metrics: list[dict[str, int]], tasks: list[dict[str, int | str]]) -> dict[str, object]:
    if not metrics:
        raise ValueError("no metric rows found")
    last = metrics[-1]
    task_min_stack: dict[str, int] = {}
    for row in tasks:
        name = str(row["task_name"])
        value = int(row["stack_min_words"])
        task_min_stack[name] = min(task_min_stack.get(name, value), value)
    return {
        "sample_count": len(metrics),
        "duration_ms": last["uptime_ms"] - metrics[0]["uptime_ms"],
        "jitter_p99_us": {
            "median": int(statistics.median(row["jitter_p99_us"] for row in metrics)),
            "maximum": max(row["jitter_p99_us"] for row in metrics),
        },
        "interrupt_to_task_p99_us": {
            "median": int(statistics.median(row["irq_p99_us"] for row in metrics)),
            "maximum": max(row["irq_p99_us"] for row in metrics),
        },
        "spi_dma_p99_us": {
            "median": int(statistics.median(row["spi_p99_us"] for row in metrics)),
            "maximum": max(row["spi_p99_us"] for row in metrics),
        },
        "i2c_probe_p99_us": {
            "median": int(statistics.median(row["i2c_p99_us"] for row in metrics)),
            "maximum": max(row["i2c_p99_us"] for row in metrics),
        },
        "minimum_ever_free_heap_bytes": min(row["min_heap"] for row in metrics),
        "final_error_counters": {
            "button_drop": last["button_drop"],
            "uart": last["uart_err"],
            "spi": last["spi_err"],
            "i2c": last["i2c_err"],
        },
        "minimum_stack_high_water_mark_words": task_min_stack,
    }


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(path: Path, summary: dict[str, object]) -> None:
    errors = summary["final_error_counters"]
    stacks = summary["minimum_stack_high_water_mark_words"]
    lines = [
        "# Hardware measurement summary",
        "",
        f"- Samples: {summary['sample_count']}",
        f"- Duration: {summary['duration_ms']} ms",
        f"- Scheduler jitter p99 max: {summary['jitter_p99_us']['maximum']} us",
        f"- Interrupt-to-task p99 max: {summary['interrupt_to_task_p99_us']['maximum']} us",
        f"- SPI DMA p99 max: {summary['spi_dma_p99_us']['maximum']} us",
        f"- I2C probe p99 max: {summary['i2c_probe_p99_us']['maximum']} us",
        f"- Minimum-ever free heap: {summary['minimum_ever_free_heap_bytes']} bytes",
        f"- Final errors: {errors}",
        "",
        "## Minimum stack high-water marks",
        "",
        "| Task | Free stack words |",
        "|---|---:|",
    ]
    for name, value in sorted(stacks.items()):
        lines.append(f"| {name} | {value} |")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def analyze(input_path: Path, output_dir: Path) -> dict[str, object]:
    with input_path.open("r", encoding="utf-8", errors="replace") as handle:
        metrics, tasks = parse_telemetry(handle)
    summary = summarize(metrics, tasks)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "metrics.csv", metrics, METRIC_COLUMNS)
    write_csv(output_dir / "tasks.csv", tasks, TASK_COLUMNS)
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    write_markdown(output_dir / "SUMMARY.md", summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        summary = analyze(args.input, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

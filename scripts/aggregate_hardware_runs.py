#!/usr/bin/env python3
"""Aggregate multiple raw STM32 telemetry runs with explicit provenance."""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Iterable, NamedTuple

try:
    from scripts.analyze_telemetry import parse_telemetry
except ModuleNotFoundError:
    from analyze_telemetry import parse_telemetry


RUN_PATTERN = re.compile(r"load-(?P<load>\d+)/run-(?P<run>\d+)/raw\.csv$")
RUN_METRICS = (
    "jitter_p99_us",
    "irq_p99_us",
    "spi_p99_us",
    "i2c_p99_us",
    "free_heap_bytes",
    "minimum_heap_bytes",
    "button_drop_final",
    "uart_err_final",
    "spi_err_final",
    "i2c_err_final",
    "cpu_load_runtime_share_percent",
)


class RunInput(NamedTuple):
    configured_load_percent: int
    run_number: int
    path: Path


def discover_runs(root: Path) -> list[RunInput]:
    runs: list[RunInput] = []
    for path in sorted(root.rglob("raw.csv")):
        relative = path.relative_to(root).as_posix()
        match = RUN_PATTERN.fullmatch(relative)
        if match is None:
            continue
        runs.append(
            RunInput(
                configured_load_percent=int(match.group("load")),
                run_number=int(match.group("run")),
                path=path,
            )
        )
    if not runs:
        raise ValueError(f"no runs found under {root}; expected load-NN/run-NN/raw.csv")
    return runs


def _post_warmup_rows(
    rows: Iterable[dict[str, int]], warmup_ms: int
) -> list[dict[str, int]]:
    selected = [row for row in rows if row["uptime_ms"] >= warmup_ms]
    if not selected:
        raise ValueError(f"no metric rows at or after warm-up {warmup_ms} ms")
    return selected


def _runtime_shares(
    tasks: list[dict[str, int | str]], warmup_ms: int
) -> dict[str, float]:
    grouped: dict[str, list[dict[str, int | str]]] = defaultdict(list)
    for row in tasks:
        if int(row["uptime_ms"]) >= warmup_ms:
            grouped[str(row["task_name"])].append(row)

    deltas: dict[str, int] = {}
    for name, rows in grouped.items():
        ordered = sorted(rows, key=lambda row: int(row["uptime_ms"]))
        if len(ordered) < 2:
            continue
        first = int(ordered[0]["runtime_us"])
        last = int(ordered[-1]["runtime_us"])
        delta = last - first
        if delta < 0:
            delta += 1 << 32
        deltas[name] = delta

    total = sum(deltas.values())
    if total <= 0:
        return {}
    return {name: value * 100.0 / total for name, value in sorted(deltas.items())}


def reduce_run(
    run_input: RunInput, warmup_ms: int = 5000
) -> dict[str, object]:
    with run_input.path.open("r", encoding="utf-8", errors="replace") as handle:
        metrics, tasks = parse_telemetry(handle)
    if not metrics:
        raise ValueError(f"no metric rows in {run_input.path}")

    selected = _post_warmup_rows(metrics, warmup_ms)
    last = selected[-1]
    runtime_shares = _runtime_shares(tasks, warmup_ms)
    stack_minimum: dict[str, int] = {}
    for row in tasks:
        if int(row["uptime_ms"]) < warmup_ms:
            continue
        name = str(row["task_name"])
        value = int(row["stack_min_words"])
        stack_minimum[name] = min(stack_minimum.get(name, value), value)

    return {
        "configured_load_percent": run_input.configured_load_percent,
        "run_number": run_input.run_number,
        "source": str(run_input.path),
        "metric_sample_count": len(selected),
        "duration_ms": selected[-1]["uptime_ms"] - selected[0]["uptime_ms"],
        "jitter_p99_us": max(row["jitter_p99_us"] for row in selected),
        "irq_p99_us": max(row["irq_p99_us"] for row in selected),
        "spi_p99_us": max(row["spi_p99_us"] for row in selected),
        "i2c_p99_us": max(row["i2c_p99_us"] for row in selected),
        "free_heap_bytes": last["free_heap"],
        "minimum_heap_bytes": min(row["min_heap"] for row in selected),
        "button_drop_final": last["button_drop"],
        "uart_err_final": last["uart_err"],
        "spi_err_final": last["spi_err"],
        "i2c_err_final": last["i2c_err"],
        "cpu_load_runtime_share_percent": runtime_shares.get("cpu-load"),
        "task_runtime_share_percent": runtime_shares,
        "minimum_free_stack_words": stack_minimum,
    }


def aggregate_runs(runs: list[dict[str, object]]) -> list[dict[str, object]]:
    grouped: dict[int, list[dict[str, object]]] = defaultdict(list)
    for run in runs:
        grouped[int(run["configured_load_percent"])].append(run)

    summaries: list[dict[str, object]] = []
    for load, members in sorted(grouped.items()):
        summary: dict[str, object] = {
            "configured_load_percent": load,
            "run_count": len(members),
        }
        for metric in RUN_METRICS:
            values = [float(member[metric]) for member in members if member[metric] is not None]
            if not values:
                summary[f"{metric}_median"] = None
                summary[f"{metric}_minimum"] = None
                summary[f"{metric}_maximum"] = None
                continue
            summary[f"{metric}_median"] = statistics.median(values)
            summary[f"{metric}_minimum"] = min(values)
            summary[f"{metric}_maximum"] = max(values)
        summaries.append(summary)
    return summaries


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    scalar_rows = []
    for row in rows:
        scalar_rows.append(
            {
                key: value
                for key, value in row.items()
                if not isinstance(value, (dict, list))
            }
        )
    fields = list(scalar_rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(scalar_rows)


def _format(value: object) -> str:
    if value is None:
        return "N/A"
    return f"{float(value):,.2f}"


def _write_report(path: Path, summaries: list[dict[str, object]], warmup_ms: int) -> None:
    lines = [
        "# STM32 hardware run 자동 집계 보고서",
        "",
        f"- Warm-up 제외 기준: `{warmup_ms} ms`",
        "- Run 대표 tail 값: warm-up 이후 rolling-p99 snapshot의 maximum",
        "- Condition 대표값: 개별 run 대표값의 median",
        "- 분산 표시: 개별 run 대표값의 minimum–maximum",
        "- Runtime share: task runtime counter의 첫·마지막 delta 비율",
        "",
        "| 설정 부하 | Run | Jitter p99 median [min, max] us | ISR→Task p99 median [min, max] us | SPI p99 median [min, max] us | cpu-load runtime share median [min, max] % |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summaries:
        def triple(name: str) -> str:
            return (
                f"{_format(row[f'{name}_median'])} "
                f"[{_format(row[f'{name}_minimum'])}, {_format(row[f'{name}_maximum'])}]"
            )

        lines.append(
            f"| {row['configured_load_percent']}% | {row['run_count']} | "
            f"{triple('jitter_p99_us')} | {triple('irq_p99_us')} | "
            f"{triple('spi_p99_us')} | "
            f"{triple('cpu_load_runtime_share_percent')} |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def analyze_matrix(root: Path, output: Path, warmup_ms: int = 5000) -> dict[str, object]:
    inputs = discover_runs(root)
    runs = [reduce_run(run_input, warmup_ms) for run_input in inputs]
    summaries = aggregate_runs(runs)
    result = {
        "schema_version": 1,
        "provenance": "computed from raw telemetry files listed in runs",
        "methodology": {
            "warmup_ms": warmup_ms,
            "per_run_tail_reduction": "maximum rolling-p99 snapshot after warm-up",
            "condition_reduction": "median across run-level values",
            "dispersion": "minimum and maximum across run-level values",
            "runtime_share": "per-task runtime counter delta divided by total task delta",
        },
        "runs": runs,
        "summary": summaries,
    }
    output.mkdir(parents=True, exist_ok=True)
    _write_csv(output / "runs.csv", runs)
    _write_csv(output / "summary.csv", summaries)
    (output / "summary.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    _write_report(output / "REPORT.md", summaries, warmup_ms)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--warmup-ms", type=int, default=5000)
    args = parser.parse_args()
    try:
        result = analyze_matrix(args.input, args.output, args.warmup_ms)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result["summary"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

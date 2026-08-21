#!/usr/bin/env python3
"""Collect reproducible evidence from cross-compiled STM32 artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command_first_line(command: list[str]) -> str:
    completed = subprocess.run(
        command,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return completed.stdout.splitlines()[0]


def gnu_size(elf_path: Path) -> dict[str, int]:
    completed = subprocess.run(
        ["arm-none-eabi-size", str(elf_path)],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    )
    fields = completed.stdout.splitlines()[-1].split()
    if len(fields) < 6:
        raise ValueError("unexpected arm-none-eabi-size output")
    return {
        "text_bytes": int(fields[0]),
        "data_bytes": int(fields[1]),
        "bss_bytes": int(fields[2]),
        "total_dec_bytes": int(fields[3]),
    }


def collect(elf_path: Path, hex_path: Path, bin_path: Path) -> dict[str, object]:
    artifacts = {}
    for name, path in (("elf", elf_path), ("hex", hex_path), ("bin", bin_path)):
        artifacts[name] = {
            "path": str(path),
            "file_bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
    return {
        "schema_version": 1,
        "measurement_scope": "cross-compiled firmware artifacts",
        "hardware_runtime_verified": False,
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "toolchain": command_first_line(["arm-none-eabi-gcc", "--version"]),
        },
        "gnu_size": gnu_size(elf_path),
        "artifacts": artifacts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--hex", type=Path, required=True)
    parser.add_argument("--bin", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    evidence = collect(args.elf, args.hex, args.bin)
    rendered = json.dumps(evidence, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Capture NUCLEO ST-LINK virtual COM telemetry without third-party packages."""

from __future__ import annotations

import argparse
import os
import select
import sys
import termios
import time
from pathlib import Path


def configure_serial(fd: int) -> None:
    attributes = termios.tcgetattr(fd)
    attributes[0] = 0
    attributes[1] = 0
    attributes[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    attributes[3] = 0
    attributes[4] = termios.B115200
    attributes[5] = termios.B115200
    attributes[6][termios.VMIN] = 0
    attributes[6][termios.VTIME] = 1
    termios.tcsetattr(fd, termios.TCSANOW, attributes)
    termios.tcflush(fd, termios.TCIFLUSH)


def capture(device: str, output: Path, duration: float) -> None:
    fd = os.open(device, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        configure_serial(fd)
        deadline = time.monotonic() + duration if duration > 0 else None
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("wb") as handle:
            while deadline is None or time.monotonic() < deadline:
                readable, _, _ = select.select([fd], [], [], 0.25)
                if not readable:
                    continue
                chunk = os.read(fd, 4096)
                if not chunk:
                    continue
                handle.write(chunk)
                handle.flush()
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
    finally:
        os.close(fd)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", required=True, help="for example /dev/cu.usbmodem... or /dev/ttyACM0")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--duration", type=float, default=60.0, help="seconds; 0 means until Ctrl-C")
    args = parser.parse_args()
    try:
        capture(args.device, args.output, args.duration)
    except KeyboardInterrupt:
        return 0
    except (OSError, termios.error) as exc:
        print(f"capture failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

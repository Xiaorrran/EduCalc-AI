#!/usr/bin/env python3
"""Send a generated UART payload txt, or a short command, to the STM32 board."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import serial
from serial.tools import list_ports


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send payload txt or command text to STM32 UART.")
    parser.add_argument("--port", help="Serial port, for example COM9.")
    parser.add_argument("--baud", type=int, default=9600, help="UART baud rate.")
    parser.add_argument("--payload", type=Path, help="Payload txt containing grayscale numbers.")
    parser.add_argument("--text", help="Short command text, for example 0, 1, 2, or a char index.")
    parser.add_argument("--append-newline", action="store_true", help="Append CRLF after sending.")
    parser.add_argument("--chunk-size", type=int, default=128, help="Bytes per write. 0 means write all at once.")
    parser.add_argument("--chunk-delay", type=float, default=0.01, help="Delay between chunks in seconds.")
    parser.add_argument("--read-seconds", type=float, default=8.0, help="Seconds to read board response.")
    parser.add_argument("--list-ports", action="store_true", help="List serial ports and exit.")
    return parser.parse_args()


def list_serial_ports() -> int:
    ports = list(list_ports.comports())
    if not ports:
        print("No serial ports found.")
        return 1
    for port in ports:
        print(f"{port.device}: {port.description}")
    return 0


def build_data(args: argparse.Namespace) -> bytes:
    if args.payload and args.text is not None:
        raise SystemExit("Use either --payload or --text, not both.")
    if args.payload:
        if not args.payload.exists():
            raise SystemExit(f"Payload not found: {args.payload}")
        data = args.payload.read_text(encoding="ascii").strip().encode("ascii")
    elif args.text is not None:
        data = args.text.encode("ascii")
    else:
        raise SystemExit("Need --payload or --text.")
    if args.append_newline:
        data += b"\r\n"
    return data


def main() -> int:
    args = parse_args()
    if args.list_ports:
        return list_serial_ports()
    if not args.port:
        raise SystemExit("Need --port, for example --port COM9.")

    data = build_data(args)
    print(f"Sending {len(data)} bytes to {args.port} at {args.baud} baud.")

    try:
        ser = serial.Serial(args.port, args.baud, timeout=0.2)
    except serial.SerialException as exc:
        print(f"Could not open serial port {args.port}: {exc}")
        print("Available ports:")
        list_serial_ports()
        print("Close XCOM/other serial tools before using this script.")
        return 3

    with ser:
        time.sleep(0.3)
        ser.reset_input_buffer()
        if args.chunk_size and args.chunk_size > 0:
            for start in range(0, len(data), args.chunk_size):
                ser.write(data[start : start + args.chunk_size])
                ser.flush()
                time.sleep(args.chunk_delay)
        else:
            ser.write(data)
            ser.flush()

        deadline = time.time() + args.read_seconds
        received = bytearray()
        while time.time() < deadline:
            chunk = ser.read(512)
            if chunk:
                received.extend(chunk)

    if received:
        print("----- board response -----")
        print(received.decode(errors="replace"))
        print("----- end -----")
    else:
        print("No response received.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Entry point: ``python -m nexus_vision`` or the ``nexus-vision`` script."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nexus-vision")
    parser.add_argument("--synthetic", action="store_true", help="use a generated test feed")
    parser.add_argument("--probe", action="store_true", help="print hardware report and exit")
    parser.add_argument("--list-cameras", action="store_true", help="probe camera indices and exit")
    args = parser.parse_args(argv)

    if args.probe:
        from nexus_vision.hardware.report_cli import print_report

        return print_report()
    if args.list_cameras:
        from nexus_vision.camera.discovery import discover_cameras

        devices = discover_cameras()
        for d in devices:
            print(f"{d.index}: {d.name} (default {d.default_width}x{d.default_height})")
        if not devices:
            print("No cameras found")
        return 0

    from nexus_vision.ui.application import run

    return run(synthetic=args.synthetic)


if __name__ == "__main__":
    sys.exit(main())

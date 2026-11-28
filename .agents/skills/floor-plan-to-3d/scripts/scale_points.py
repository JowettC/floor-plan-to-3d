#!/usr/bin/env python3
"""Convert named 2D drawing points to metres using a dimension on that drawing."""
import argparse
import json
import math
import sys
from pathlib import Path


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def distance_and_length(span):
    if not all(finite(n) for n in span):
        raise ValueError("span measurements must be finite")
    x1, y1, x2, y2, metres = span
    distance = math.hypot(x2 - x1, y2 - y1)
    if not math.isfinite(distance) or distance == 0 or metres <= 0:
        raise ValueError("a span needs two distinct endpoints and a positive length in metres")
    return distance, metres


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("points", type=Path, help='JSON object of landmark names and [x, y] drawing coordinates')
    span_args = dict(nargs=5, type=float, metavar=("X1", "Y1", "X2", "Y2", "METRES"))
    parser.add_argument("--span", required=True, **span_args)
    parser.add_argument("--check-span", action="append", default=[], **span_args,
                        help="report an independent span for comparison without changing the scale")
    parser.add_argument("--origin", nargs=2, type=float, default=(0, 0), metavar=("X", "Y"))
    args = parser.parse_args()
    try:
        distance, metres = distance_and_length(args.span)
        ratio = metres / distance
        if not math.isfinite(ratio) or ratio <= 0 or not all(map(finite, args.origin)):
            raise ValueError("origin and scale must be finite")
        points = json.loads(args.points.read_text(encoding="utf-8-sig"))
        if not isinstance(points, dict) or not points:
            raise ValueError("supply a JSON object of named landmarks")
        output = {}
        for name, xy in points.items():
            if not isinstance(xy, list) or len(xy) != 2 or not all(map(finite, xy)):
                raise ValueError(f"{name!r} needs two finite coordinates")
            output[name] = [round((n - zero) * ratio, 6) for n, zero in zip(xy, args.origin)]
        for span in args.check_span:
            dist, expected = distance_and_length(span)
            actual = dist * ratio
            print(f"Cross-check: drawing {actual:.3f} m, labelled {expected:.3f} m, "
                  f"difference {actual-expected:+.3f} m.", file=sys.stderr)
        print(json.dumps(output, indent=2, allow_nan=False))
    except (OSError, ValueError, OverflowError) as exc:
        parser.exit(2, f"Calibration error: {exc}\n")


if __name__ == "__main__":
    main()

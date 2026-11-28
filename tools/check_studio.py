#!/usr/bin/env python3
"""Check the fictional Courtyard studio model against its supplied SVG, in millimetres.

Usage: python3 tools/check_studio.py drawing.svg viewer/plan.json
Uses only the Python standard library. This check understands the studio drawing's
axis-aligned paths and its dimension labels. Other drawings need their own checks.
"""

import argparse
import json
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

TOLERANCE = 1.0
EPSILON = 0.000001


class Mismatch(ValueError):
    """The source or model differs from the expected studio drawing."""


def require(condition, message):
    if not condition:
        raise Mismatch(message)


def wall_polygons(path):
    """Read the absolute M/H/V/Z commands used by this drawing's wall hatches."""
    tokens = re.findall(r"[A-Za-z]|[-+]?(?:\d*\.\d+|\d+)", path)
    polygons = []
    i = 0
    while i < len(tokens):
        command = tokens[i]
        i += 1
        if command == "M":
            points = [(float(tokens[i]), float(tokens[i + 1]))]
            i += 2
        elif command in ("H", "V"):
            x, y = points[-1]
            value = float(tokens[i])
            points.append((value, y) if command == "H" else (x, value))
            i += 1
        elif command == "Z":
            polygons.append(points)
        else:
            raise Mismatch(f"Unsupported wall path command {command}")
    return polygons


def merged(intervals):
    result = []
    for start, end in sorted(intervals):
        if result and start <= result[-1][1] + EPSILON:
            result[-1] = (result[-1][0], max(result[-1][1], end))
        else:
            result.append((start, end))
    return result


def gaps(intervals):
    return [(left[1], right[0]) for left, right in zip(intervals, intervals[1:])]


def polygon_slice(polygons, varying, fixed):
    """Intersect the SVG wall hatches with a line running along axis varying."""
    spans = []
    for polygon in polygons:
        points = []
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            c, d = a[1 - varying], b[1 - varying]
            if min(c, d) <= fixed < max(c, d):
                f = (fixed - c) / (d - c)
                points.append(a[varying] + f * (b[varying] - a[varying]))
        ordered = sorted(points)
        require(len(ordered) % 2 == 0, "Unclosed wall hatch in SVG")
        spans.extend(zip(ordered[::2], ordered[1::2]))
    return merged(spans)


def read_drawing(filename):
    root = ET.parse(filename).getroot()
    ns = {"svg": "http://www.w3.org/2000/svg"}
    walls = []
    for el in root.findall(".//svg:path[@class='wall']", ns):
        walls.extend(wall_polygons(el.attrib["d"]))
    require(walls, "Could not find studio wall hatches in SVG")
    text = [" ".join("".join(el.itertext()).split()) for el in root.findall(".//svg:text", ns)]
    overall = [float(m[1]) for t in text if (m := re.fullmatch(r"(\d+) overall", t))]
    clear = [float(m[1]) for t in text if (m := re.fullmatch(r"(\d+) clear", t))]
    require(len(overall) == 2 and len(clear) == 3, "Expected two overall and three clear dimensions")
    opening_widths = dict((m[1], float(m[2])) for t in text if (m := re.fullmatch(r"([WD]\d+)\s*·\s*(\d+)", t)))
    require(set(opening_widths) == {"D1", "D2", "W1", "W2"}, "Four labelled openings are required")
    notes = " ".join(text)
    def dimension(pattern):
        match = re.search(pattern, notes)
        require(match, f"Missing dimension note matching {pattern}")
        return float(match[1])
    external = dimension(r"Exterior walls (\d+) thick")
    partition = dimension(r"Shared partition (\d+) thick")
    ceiling = dimension(r"ceiling height (\d+)")
    sill = dimension(r"Window sills (\d+)")
    head = dimension(r"heads (\d+)")
    xs, zs = zip(*(p for polygon in walls for p in polygon))
    origin = min(xs), min(zs)
    factor = overall[0] / (max(xs) - min(xs))
    polygons = [[((x - origin[0]) * factor, (z - origin[1]) * factor) for x, z in wall] for wall in walls]
    width, depth = overall
    require(abs((max(zs)-min(zs))*factor - depth) <= TOLERANCE, "Independent depth does not confirm the width calibration")
    return dict(width=width, depth=depth, clear=clear, external=external, partition=partition,
                ceiling=ceiling, sill=sill, head=head, polygons=polygons, opening_widths=opening_widths)


def plan_geometry(plan):
    """Convert independently specified centreline walls to millimetre bounding boxes."""
    require(plan.get("units", "m") == "m" and plan.get("scale") == "measured", "Expected a measured plan in metres")
    height = float(plan["ceilingHeight"]) * 1000
    boxes = []
    kinds = []
    for wall in plan["walls"]:
        a, b = wall["a"], wall["b"]
        dx, dz = b[0]-a[0], b[1]-a[1]
        require(min(abs(dx), abs(dz)) < EPSILON and max(abs(dx), abs(dz)) > EPSILON,
                "Studio walls must be horizontal or vertical on plan")
        along = 0 if abs(dx) > abs(dz) else 1
        across = 1-along
        length = abs(b[along]-a[along])*1000
        sign = 1 if b[along] > a[along] else -1
        half = float(wall.get("thickness", .12))*500
        def rectangle(start, end, bottom, top):
            coords = sorted((a[along]*1000+start*sign, a[along]*1000+end*sign))
            normal = (a[across]*1000-half, a[across]*1000+half)
            x, z = (coords, normal) if along == 0 else (normal, coords)
            return (x[0], bottom, z[0], x[1], top, z[1])
        cursor = 0
        for opening in sorted(wall.get("openings", []), key=lambda o:o["offset"]):
            start = opening["offset"]*1000
            end = start+opening["width"]*1000
            bottom = opening.get("sill", 0)*1000
            top = bottom+opening["height"]*1000
            if cursor < start:
                boxes.append(rectangle(cursor, start, 0, height))
            if bottom > 0:
                boxes.append(rectangle(start, end, 0, bottom))
            if top < height:
                boxes.append(rectangle(start, end, top, height))
            kinds.append((opening["type"], rectangle(start, end, bottom, top)))
            cursor = end
        if cursor < length:
            boxes.append(rectangle(cursor, length, 0, height))
    return boxes, kinds


def check_geometry(drawing, boxes, openings, explicit_openings=True):
    """Compare wall intersections and labels; origin translation has no effect."""
    require(boxes, "No structural wall geometry")
    checks = {}
    def check(name, wanted, got):
        error = abs(wanted-got)
        require(math.isfinite(error) and error <= TOLERANCE,
                f"{name}: drawing {wanted:.3f} mm, model {got:.3f} mm, error {error:.3f} mm")
        checks[name] = (wanted, got, error)

    x0 = min(b[0] for b in boxes)
    z0 = min(b[2] for b in boxes)
    def local(box):
        return (box[0]-x0, box[1], box[2]-z0, box[3]-x0, box[4], box[5]-z0)
    boxes = [local(b) for b in boxes]
    openings = [(kind, local(b)) for kind, b in openings]
    def section(axis, fixed, height):
        a = 2*axis
        b = 2-a
        return merged((box[a],box[a+3]) for box in boxes
                      if box[b] <= fixed <= box[b+3] and box[1] < height < box[4])

    w, d = drawing["width"], drawing["depth"]
    check("Outside width", w, max(b[3] for b in boxes))
    check("Outside depth", d, max(b[5] for b in boxes))
    check("Clear ceiling height", drawing["ceiling"], max(b[4] for b in boxes))
    mid = (drawing["head"]+drawing["sill"])/2
    # A pair of walls ending at intersecting centrelines can have correct overall
    # measurements and still leave a square notch at the outside corner. At this
    # height the SVG hatches give the complete solid wall outline. Compare each
    # band in which either the drawing or model could change its horizontal span.
    edges = {z for polygon in drawing["polygons"] for _, z in polygon}
    for box in boxes:
        if box[1] < mid < box[4]:
            edges.update((box[2], box[5]))
    ordered = sorted(edges)
    for near, far in zip(ordered, ordered[1:]):
        if far - near <= TOLERANCE:
            continue
        z = (near + far) / 2
        expected = polygon_slice(drawing["polygons"], 0, z)
        observed = section(0, z, mid)
        message = f"Wall footprint at depth {z:g} mm: SVG spans {expected}, model spans {observed}"
        require(len(expected) == len(observed), message)
        for source_span, model_span in zip(expected, observed):
            require(all(abs(a - b) <= TOLERANCE for a, b in zip(source_span, model_span)), message)
    # Intersect in a solid part of all three vertical walls, away from windows/doors.
    xspans = section(0, d*.25, mid)
    require(len(xspans)==3, "Expected west, partition and east walls at this section")
    zspans = section(1, w*.12, mid)
    require(len(zspans)==2, "Expected north and south walls at this section")
    for name, (a,b), target in zip(("West","Partition","East"), xspans,
                                   (drawing["external"],drawing["partition"],drawing["external"])):
        check(name+" wall thickness", target, b-a)
    for name, (a,b) in zip(("North","South"), zspans):
        check(name+" wall thickness",drawing["external"],b-a)
    for name,(a,b),val in zip(("Studio clear width","Workroom clear width","Clear room depth"),
                              gaps(xspans)+gaps(zspans),drawing["clear"]):
        check(name,val,b-a)

    # Cross-check SVG labels against its traced wall faces independently of the model.
    source_x = polygon_slice(drawing["polygons"], 0, d * .25)
    source_z = polygon_slice(drawing["polygons"], 1, w * .12)
    source_clear = gaps(source_x) + gaps(source_z)
    require(len(source_clear) == 3, "Expected three labelled clear spans in the SVG")
    for (start, end), label in zip(source_clear, drawing["clear"]):
        require(abs(end - start - label) <= TOLERANCE, "SVG clear span conflicts with its label")
    for spans, expected in ((source_x, [drawing["external"], drawing["partition"], drawing["external"]]),
                            (source_z, [drawing["external"], drawing["external"]])):
        for (start, end), label in zip(spans, expected):
            require(abs(end - start - label) <= TOLERANCE, "SVG wall thickness conflicts with its label")

    partition_x = drawing["external"]+drawing["clear"][0]+drawing["partition"]/2
    probes = [(0,drawing["external"]/2,("W1","W2")),
              (0,d-drawing["external"]/2,("D1",)),
              (1,partition_x,("D2",))]
    for axis, fixed, names in probes:
        svg_gaps=gaps(polygon_slice(drawing["polygons"],axis,fixed))
        model_gaps=gaps(section(axis,fixed,mid))
        require(len(svg_gaps)==len(model_gaps)==len(names), f"Wrong opening count at {names}")
        for name,(src0,src1),(lo,hi) in zip(names,svg_gaps,model_gaps):
            require(abs(src1-src0-drawing["opening_widths"][name])<=TOLERANCE,
                    f"SVG opening {name} conflicts with its width label")
            check(name+" clear width",drawing["opening_widths"][name],hi-lo)
            check(name+" first jamb coordinate",src0,lo)
            check(name+" second jamb coordinate",src1,hi)
            centre=(src0+src1)/2
            x,z=(centre,fixed) if axis==0 else (fixed,centre)
            vertical=merged((b[1],b[4]) for b in boxes if b[0]<=x<=b[3] and b[2]<=z<=b[5])
            is_window=name.startswith("W")
            if is_window:
                require(len(vertical)==2,f"{name}: expected wall below and above window")
                check(name+" sill",drawing["sill"],vertical[0][1])
            else:
                require(len(vertical)==1,f"{name}: expected clear entrance up to the lintel")
            check(name+" head",drawing["head"],vertical[-1][0])
            # A visible glass pane identifies a window in a live mesh; a stored
            # opening record identifies its type while validating the input JSON.
            types={kind for kind,b in openings if b[0]<=x<=b[3] and b[2]<=z<=b[5]}
            if explicit_openings:
                expected_kind = "window" if is_window else "door"
                require(types == {expected_kind}, f"{name}: expected a {expected_kind} opening")
            else:
                require(("window" in types) == is_window, f"{name}: unexpected or missing glazing")
    return checks


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drawing",type=Path)
    parser.add_argument("plan",type=Path)
    args=parser.parse_args()
    try:
        drawing=read_drawing(args.drawing)
        plan=json.loads(args.plan.read_text(encoding="utf-8"))
        checks=check_geometry(drawing,*plan_geometry(plan))
    except (OSError,ValueError,KeyError,TypeError,IndexError,ET.ParseError) as exc:
        print(f"FAIL: {exc}",file=sys.stderr)
        return 1
    print(f"{'Measurement':32} {'Drawing mm':>12} {'Model mm':>12}")
    for name,(wanted,got,_) in checks.items():
        print(f"{name:32} {wanted:12.1f} {got:12.1f}")
    error=max(item[2] for item in checks.values())
    print(f"PASS: {len(checks)} measurements and wall footprint. Largest measurement difference "
          f"{error:.3f} mm (tolerance {TOLERANCE:g} mm).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

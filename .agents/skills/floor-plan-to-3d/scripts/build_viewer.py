#!/usr/bin/env python3
"""Check a floor-plan trace and build its portable static viewer."""
import argparse
import filecmp
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "viewer"
EPS = 1e-8
WALK_RADIUS = 0.19
HEAD_CLEARANCE = 1.8


class PlanError(ValueError):
    pass


def require(ok, path, reason):
    if not ok:
        raise PlanError(f"{path}: {reason}")


def record(value, path, fields):
    require(isinstance(value, dict), path, "expected an object")
    extra = value.keys() - set(fields.split())
    require(not extra, path, "unknown field(s): " + ", ".join(sorted(extra)))


def array(value, path, minimum=0):
    require(isinstance(value, list) and len(value) >= minimum, path,
            f"expected a list with at least {minimum} item(s)")


def text(value, path):
    require(isinstance(value, str) and value.strip(), path, "expected nonempty text")


def number(value, path, positive=False):
    require(type(value) in (float, int) and math.isfinite(value), path, "expected a finite number")
    if positive:
        require(value > EPS, path, "expected a positive measurement in metres")


def point(value, path):
    require(isinstance(value, list) and len(value) == 2, path, "expected [x, z] in metres")
    for i, coordinate in enumerate(value):
        number(coordinate, f"{path}[{i}]")


def appearance(item, path):
    text(item.get("name"), f"{path}.name")
    if "color" in item:
        color = item["color"]
        require(isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color),
                f"{path}.color", "use a six-digit hex colour such as #c1b295")


def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def on_segment(a, b, p):
    if abs(cross(a, b, p)) > EPS:
        return False
    return all(min(a[i], b[i])-EPS <= p[i] <= max(a[i], b[i])+EPS for i in (0, 1))


def intersects(a, b, c, d):
    abc, abd = cross(a, b, c), cross(a, b, d)
    cda, cdb = cross(c, d, a), cross(c, d, b)
    if ((abc > EPS and abd < -EPS) or (abd > EPS and abc < -EPS)) and (
            (cda > EPS and cdb < -EPS) or (cdb > EPS and cda < -EPS)):
        return True
    return on_segment(a, b, c) or on_segment(a, b, d) or on_segment(c, d, a) or on_segment(c, d, b)


def validate_outline(vertices, path):
    array(vertices, path, 3)
    for i, vertex in enumerate(vertices):
        point(vertex, f"{path}[{i}]")
    if vertices[-1] == vertices[0]:
        vertices.pop()
    n = len(vertices)
    require(n >= 3, path, "a room needs at least three different corners")
    edges = list(zip(vertices, vertices[1:] + vertices[:1]))
    for i, (a, b) in enumerate(edges):
        require(math.dist(a, b) > EPS, path, f"edge {i} has zero length")
        c = vertices[(i+2) % n]
        require(not on_segment(a, b, c) and not on_segment(b, c, a), path,
                f"edge {i} doubles back on its neighbour")
        for j in range(i+2, n):
            if i == 0 and j == n-1:
                continue
            require(not intersects(a, b, *edges[j]), path, f"edges {i} and {j} intersect")
    area2 = sum(cross(vertices[0], a, b) for a, b in edges)
    require(math.isfinite(area2) and abs(area2) > EPS, path, "a room needs a nonzero finite area")


def validate_wall(wall, path, ceiling):
    record(wall, path, "a b thickness openings")
    for key in ("a", "b"):
        point(wall.get(key), f"{path}.{key}")
    length = math.dist(wall["a"], wall["b"])
    require(math.isfinite(length) and length > EPS, path, "wall endpoints must be different")
    number(wall.get("thickness", 0.12), f"{path}.thickness", positive=True)
    openings = wall.get("openings", [])
    array(openings, f"{path}.openings")
    for i, opening in enumerate(openings):
        here = f"{path}.openings[{i}]"
        record(opening, here, "type offset width height sill")
        require(opening.get("type") in ("door", "window", "passage"), here, "invalid opening type")
        number(opening.get("offset"), f"{here}.offset")
        number(opening.get("width"), f"{here}.width", positive=True)
        number(opening.get("height"), f"{here}.height", positive=True)
        sill = opening.get("sill", 0)
        number(sill, f"{here}.sill")
        require(sill >= 0 and sill + opening["height"] <= ceiling + EPS, here,
                "opening must fit between the floor and ceiling")
        require(opening["type"] == "window" or sill == 0, here, "doors and passages start at the floor")
        require(opening["offset"] >= 0 and opening["offset"] + opening["width"] <= length+EPS,
                here, "opening extends beyond a wall end")
    openings.sort(key=lambda item: item["offset"])
    for prev, current in zip(openings, openings[1:]):
        require(prev["offset"] + prev["width"] <= current["offset"] + EPS,
                f"{path}.openings", "openings overlap along the wall")


def inside(outline, p):
    contained = False
    for a, b in zip(outline, outline[1:] + outline[:1]):
        if on_segment(a, b, p):
            return True
        if (a[1] > p[1]) != (b[1] > p[1]):
            boundary_x = a[0] + (p[1]-a[1]) * (b[0]-a[0]) / (b[1]-a[1])
            if p[0] < boundary_x:
                contained = not contained
    return contained


def touches_box(x, z, left, right, half_depth):
    return math.hypot(max(left-x, x-right, 0), max(abs(z)-half_depth, 0)) < WALK_RADIUS


def validate_start(start, plan):
    record(start, "start", "position yaw")
    point(start.get("position"), "start.position")
    number(start.get("yaw", 0), "start.yaw")
    p = start["position"]
    require(any(inside(room["outline"], p) for room in plan["rooms"]), "start.position",
            "place the walkthrough on a room floor")
    for i, wall in enumerate(plan["walls"]):
        a, b = wall["a"], wall["b"]
        length = math.dist(a, b)
        ux, uz = (b[0]-a[0])/length, (b[1]-a[1])/length
        dx, dz = p[0]-a[0], p[1]-a[1]
        along, across = ux*dx + uz*dz, -uz*dx + ux*dz
        half = wall.get("thickness", 0.12)/2
        solid_from = 0
        gaps = [o for o in wall.get("openings", []) if o["type"] != "window" and o["height"] >= HEAD_CLEARANCE]
        for gap in gaps + [{"offset": length, "width": 0}]:
            end = gap["offset"]
            if end > solid_from + EPS:
                require(not touches_box(along, across, solid_from, end, half),
                        "start.position", f"too close to wall {i}")
            solid_from = end + gap["width"]
    for i, item in enumerate(plan.get("furniture", [])):
        dx, dz = p[0]-item["center"][0], p[1]-item["center"][1]
        yaw = math.radians(item.get("yaw", 0))
        c, s = math.cos(yaw), math.sin(yaw)
        half = item["width"]/2
        require(not touches_box(c*dx-s*dz, s*dx+c*dz, -half, half, item["depth"]/2),
                "start.position", f"too close to furniture {i}")


def validate(plan):
    record(plan, "plan", "title scale units notes ceilingHeight rooms walls furniture start")
    text(plan.get("title"), "title")
    require(plan.get("units", "m") == "m", "units", "convert lengths to metres and use m")
    require(plan.get("scale") in ("measured", "approximate"), "scale", "use measured or approximate")
    ceiling = plan.get("ceilingHeight")
    number(ceiling, "ceilingHeight", positive=True)
    array(plan.get("notes", []), "notes")
    for i, note in enumerate(plan.get("notes", [])):
        text(note, f"notes[{i}]")
    array(plan.get("rooms"), "rooms", 1)
    for i, room in enumerate(plan["rooms"]):
        path = f"rooms[{i}]"
        record(room, path, "name outline color")
        appearance(room, path)
        validate_outline(room.get("outline"), f"{path}.outline")
    array(plan.get("walls"), "walls", 1)
    for i, wall in enumerate(plan["walls"]):
        validate_wall(wall, f"walls[{i}]", ceiling)
    array(plan.get("furniture", []), "furniture")
    for i, item in enumerate(plan.get("furniture", [])):
        path = f"furniture[{i}]"
        record(item, path, "name center width depth height yaw color")
        appearance(item, path)
        point(item.get("center"), f"{path}.center")
        for key in ("width", "depth", "height"):
            number(item.get(key), f"{path}.{key}", positive=True)
        number(item.get("yaw", 0), f"{path}.yaw")
    if "start" in plan:
        validate_start(plan["start"], plan)


def object_fields(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "JSON", f"duplicate key {key!r}")
        result[key] = value
    return result


def invalid_constant(value):
    raise PlanError(f"JSON: {value} is not a finite number")


def assets(directory):
    return {p.relative_to(directory) for p in directory.rglob("*") if p.is_file()}


def build(plan, output):
    require(not output.is_symlink(), str(output), "choose a directory rather than a symbolic link")
    dest = output.resolve()
    require(TEMPLATE.is_dir() and (TEMPLATE / "index.html").is_file(), str(TEMPLATE), "viewer template missing")
    require(TEMPLATE != dest and TEMPLATE not in dest.parents, str(output), "choose a directory outside the template")
    require(not dest.exists() or dest.is_dir(), str(output), "output must be a directory")
    payload = json.dumps(plan, ensure_ascii=True, indent=2, allow_nan=False) + "\n"
    if dest.is_dir() and any(dest.iterdir()):
        # Refresh the editable plan only when this is the same standalone viewer.
        # Never follow output symlinks or replace customised assets.
        original = assets(TEMPLATE)
        generated = assets(dest)
        matches = (generated == original | {Path("plan.json")}
                   and not any(p.is_symlink() for p in dest.rglob("*"))
                   and all(filecmp.cmp(TEMPLATE / f, dest / f, shallow=False) for f in original))
        require(matches, str(output), "contains other or modified files; choose a new directory")
        target = dest / "plan.json"
        fd, scratch = tempfile.mkstemp(dir=dest, prefix=".plan-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                file.write(payload)
            os.chmod(scratch, stat.S_IMODE(target.stat().st_mode))
            os.replace(scratch, target)
        finally:
            Path(scratch).unlink(missing_ok=True)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".floor-plan-build-", dir=dest.parent) as scratch:
        ready = Path(scratch) / "viewer"
        shutil.copytree(TEMPLATE, ready)
        (ready / "plan.json").write_text(payload, encoding="utf-8")
        # Windows cannot rename over an empty directory. rmdir is also a final
        # check that no other files appeared in an existing destination.
        if dest.is_dir():
            dest.rmdir()
        ready.rename(dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="traced floor plan in JSON format")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="validate without writing any files")
    mode.add_argument("--out", type=Path, help="destination for the editable static viewer")
    mode.add_argument("--html", type=Path, help="self-contained HTML file to open directly in a browser")
    args = parser.parse_args()
    try:
        with args.plan.open(encoding="utf-8-sig") as file:
            plan = json.load(file, object_pairs_hook=object_fields, parse_constant=invalid_constant)
        validate(plan)
        if args.out:
            require(args.plan.resolve() != (args.out / "plan.json").resolve(), str(args.plan),
                    "already in the output viewer; use --check or build into a different directory")
            build(plan, args.out)
            print(f"Viewer written to {args.out.resolve()}")
        elif args.html:
            from standalone import write_viewer_html
            require(args.plan.resolve() != args.html.resolve(), str(args.html), "choose a file separate from the editable plan")
            write_viewer_html(TEMPLATE, plan, args.html)
            print(f"Viewer ready to open: {args.html.resolve()}")
        else:
            print(f'Valid: {len(plan["rooms"])} room(s), {len(plan["walls"])} wall(s).')
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        parser.exit(1, f"Floor plan: {exc}\n")


if __name__ == "__main__":
    main()

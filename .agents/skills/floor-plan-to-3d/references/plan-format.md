# Editable floor plan

Write UTF-8 JSON. Use metres for lengths and degrees for rotations. The floor lies in the X–Z plane. X increases to the right of the drawing and Z increases towards the bottom. Choose a convenient origin and keep it for the entire drawing. Coordinates may be negative. Heights start at the finished floor.

| Field | Value |
| --- | --- |
| `title` | Name shown in the viewer. |
| `scale` | `"measured"` when horizontal scale comes from a known drawing dimension, otherwise `"approximate"`. |
| `ceilingHeight` | Floor-to-ceiling height in metres. Record an assumed height in `notes`. |
| `rooms` | One or more named floor polygons. |
| `walls` | One or more straight wall segments. Add each shared partition once. |
| `units` | Optional. The supported value is `"m"`. |
| `notes` | Optional list of short strings for measurement sources, estimates or unresolved drawing details. |
| `furniture` | Optional list of dimensioned furniture blocks. |
| `start` | Optional walkthrough position and heading. |

### Floors and walls

Each room has a `name`, an `outline` of `[x,z]` corners in boundary order, and an optional `color` such as `"#cfbea6"`. A concave outline works. For a floor with a hole, such as an open lightwell, use several adjoining simple polygons around it. Register opposite sides of a doorway against the same coordinate grid. Room outlines supply floors. Use wall segments to specify where partitions actually exist.

Each wall has endpoints `a` and `b`, optional `thickness` (default 0.12 m), and optional `openings`. Endpoints run along the wall centreline. The viewer draws square-ended segments. At a rectangular exterior corner, extend one wall to the outer face of the adjoining wall and end that adjoining wall against the inner face of the first. This fills the outside corner. Measure opening offsets from the resulting endpoint. For a curve, use a series of short straight segments consistent with the drawing.

| Opening field | Meaning |
| --- | --- |
| `type` | `"door"`, `"window"`, or `"passage"` for an open connection. |
| `offset` | Distance along the wall from endpoint `a` to the nearer jamb. |
| `width` | Clear opening width along the segment. |
| `height` | Vertical gap from the sill to the head. |
| `sill` | Optional height above the floor. Defaults to zero. Doors and passages use zero. |

Openings can be listed in either order. Their spans must fit the wall, their heads must fit below or at the ceiling, and their spans must not overlap. A glass panel remains a barrier in walkthrough mode. For an opening on a diagonal wall, project the jamb onto the wall direction before measuring its offset. When reversing a wall, the new offset is `wall length − old offset − width`.

### Furniture and start

A furniture block has a `name`, a `center` point on the floor, `width` along its local X axis, `depth` along its local Z axis, and `height`. Optional `yaw` rotates around the vertical axis. At 90°, local +X points towards −Z. Set an optional `color` using six hex digits after `#`. Represent suggested furnishings separately from verified fixtures in the notes.

A start uses `{"position":[1.5,2.0],"yaw":0}`. Zero faces −Z. Place the position on a floor with space to stand. The template uses a 0.19 m walking radius and a nominal 1.8 m doorway head clearance.

### Worked drawing and trace

Compare the [dimensioned studio drawing](example/courtyard-studio.svg) with its [editable metric trace](example/courtyard-studio.json). The source labels a 6.80 m external span, while its rooms have clear internal widths of 3.80 m and 2.52 m. The 0.12 m shared wall appears once. Its 0.82 m door starts 2.52 m along the wall from the northern endpoint.

### Build and revise

Use `python3 scripts/build_viewer.py my-plan.json --check` to locate invalid fields. Use `--out /path/to/viewer` in place of `--check` to create the viewer. Rebuilding into the same generated viewer replaces its editable `plan.json` when its template assets match. If the output contains custom scripts or extra files, build into a new directory or validate the edits in the existing `plan.json`. Serve the generated directory with a local HTTP server so the browser can load ES modules and the JSON file.

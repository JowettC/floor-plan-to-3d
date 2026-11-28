---
name: floor-plan-to-3d
description: Build or revise an editable, walkable 3D home model from a user's floor-plan PDF, scan, image, hand sketch, or dimensioned drawing. Use for a measured architectural shell, a floor-plan viewer, or a furniture concept grounded in the supplied layout.
---

# Floor plan to 3D

Deliver a working viewer and the editable plan that drives it. Use the supplied drawing as the source for this home. Start with a plain architectural shell unless the request includes furnishing or finishes. When revising an existing viewer, preserve its controls and data format where practical.

## Read and trace the source

- Inspect the actual plan page or image, including dimension arrows, labels, doors and windows. A dimensioned plan usually establishes the shell. A furnished diagram or photo can help with fixture placement. If drawings conflict, identify the specific discrepancy. Respect explicit changes marked by the user.
- Pick a plan origin and orientation. Keep left/right and the side of the entrance consistent throughout. Anchor the scale to a written dimension between identifiable endpoints. For a scan, divide that length in metres by the pixel distance between those same endpoints. Cross-check another span, ideally perpendicular. With vector PDFs or SVGs, check the page scale and transforms before treating coordinates as physical lengths.
- Read what the arrows measure. An external overall width, wall-centre dimension and clear internal width produce different spans. Offset wall centrelines by half the wall thickness when using an external-face dimension. Check that chained room dimensions close across the plan, preserving recesses, shafts and exterior ledges.
- If a photo is skewed, straighten it using visible orthogonal references or reconstruct from written dimensions. If no reliable physical length is available, deliver a proportionally traced model labelled approximate, state the provisional scale, and identify one useful measurement for calibration. If the drawing itself is missing or illegible, ask for it and identify the exact missing information.
- Record walls once, including shared partitions. Set each opening's position from a named wall end and check its clear width. Model doors and passages as traversable gaps, and windows with sill and head heights. Where height, fittings or finishes are inferred, label the assumption in the plan notes. A plain shell can represent an uncertain fixture later.

For a raster trace, you can store named corners in a JSON object such as `{"entryJamb":[260,320]}`. Run `scripts/scale_points.py` against those points to get the metric coordinates. In this example, a 600-pixel span is labelled 6 m. The perpendicular 4 m span checks for distortion. Inspect any discrepancy against the drawing before using the output.

```sh
python3 /path/to/floor-plan-to-3d/scripts/scale_points.py points.json --origin 100 100 --span 100 100 700 100 6 --check-span 100 100 100 500 4
```

## Build the model

For a new single-level MVP, the bundled static viewer renders room polygons, wall thicknesses, openings and optional furniture volumes. Read [the plan format](references/plan-format.md) when writing its input. Put a metric plan JSON in the user's workspace. Keep the reference drawing there separately when needed for revision. The generated site only needs the geometry and any notes appropriate to that user.

Run the builder using its path inside this skill, passing your plan and the desired viewer directory:

```sh
python3 /path/to/floor-plan-to-3d/scripts/build_viewer.py plan.json --check
python3 /path/to/floor-plan-to-3d/scripts/build_viewer.py plan.json --out viewer
python3 -m http.server --bind 127.0.0.1 --directory viewer 8000
```

Use an available port and open the local preview through the environment's supported preview mechanism. The viewer bundles its 3D library. In a project that already has a renderer, reuse the calibrated geometry and integrate it there. For multi-level plans, keep each level's geometry and elevation distinct; supply separate level views or extend the renderer if the request needs continuous stairs.

For a renovation pass, keep the traced shell as the baseline. Put proposed wall changes and finish schemes in named variants. Size furniture from product specifications or mark it as a proxy. If the user requests realistic fixtures or furniture, replace simple volumes with properly dimensioned geometry, check the side the sink, WC and shower face, and distinguish finishes supplied with the home from proposed finishes.

## Verify and hand over

1. Compare a top view with the drawing. Follow the outside wall faces through the corners and recesses to catch gaps at joints. Check the main dimensions, which rooms share walls, opening positions and handedness where known. Verify a second dimension independently when available.
2. Test orbit, zoom, Space-drag pan and cutaway. Walk from an entry point through a real doorway, and try crossing its adjacent wall. For furniture-fit questions, check the space a moving object uses, such as a chair pulled out or a cabinet door open.
3. Give the user the preview or local launch path, the editable plan, and the small set of assumptions that matter for the next revision. Identify the edition or page of the drawing if the user supplied alternatives.

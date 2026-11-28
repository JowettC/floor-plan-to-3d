---
name: floor-plan-to-3d
description: Build or revise an editable, walkable 3D home model from a user's floor-plan PDF, scan, image, hand sketch, or dimensioned drawing. Use for a measured architectural shell, a floor-plan viewer, or a furniture concept grounded in the supplied layout.
---

# Floor plan to 3D

Deliver a model the user can open directly and retain the editable plan for later revisions. Start with the supplied drawing and a plain architectural shell unless the request includes furnishings or finishes. Perform tracing, builds, and checks yourself. Give the person a link or a double-clickable file. When revising an existing viewer, preserve its controls and data format where practical.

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

For a single-level model, the bundled viewer renders room polygons, wall thicknesses, openings and optional furniture volumes. Read [the plan format](references/plan-format.md) when writing its input. In the downloaded starter, keep the editable trace in `local/plan.json`. Keep the reference drawing separate from the files you deliver or publish.

For a downloadable model, run the builder in the user's project. Replace the tool path with the actual installed skill path.

```sh
python3 /path/to/floor-plan-to-3d/scripts/build_viewer.py local/plan.json --check
python3 /path/to/floor-plan-to-3d/scripts/build_viewer.py local/plan.json --html "My Floor Plan.html"
```

The result includes its scripts, 3D library, styles, and plan. Test it by opening the file directly. If Python is unavailable, copy `Example.html` from the downloaded project to `My Floor Plan.html` using the tools available to you. Replace only the JSON content of `<script type="application/json" id="floor-plan-data">` with the actual trace, matching the element by its ID. Encode literal less-than signs in JSON strings as `\u003c`. Verify the file shows the new rooms and measurements. Keep the example available for subsequent models.

When the user asks for a website or a hosted link, use ChatGPT Sites if the connected environment supports it. Use its publishing workflow for a static site. For example, run the same builder with `--out dist` in a dedicated site project, or copy the finished single-file model to `dist/index.html`. Package only the site files and required hosting metadata. Use the initial private audience on creation and preserve the audience when revising an existing Site unless the user asks to change it. Return the actual site URL and deployment status. For a conditional request (“if I have Sites”), deliver the double-clickable HTML if the account lacks access. If a publication attempt fails, distinguish the failed deployment from an account entitlement and give the user the working file.

In a project that already has a renderer, integrate the calibrated geometry there. For multi-level plans, keep each level's geometry and elevation distinct and supply separate level views or extend the renderer if the request needs continuous stairs.

For a renovation pass, keep the traced shell as the baseline. Put proposed wall changes and finish schemes in named variants. Size furniture from product specifications or mark it as a proxy. If the user requests realistic fixtures or furniture, replace simple volumes with properly dimensioned geometry, check the side the sink, WC and shower face, and distinguish finishes supplied with the home from proposed finishes.

## Verify and hand over

1. Compare a top view with the drawing. Follow the outside wall faces through the corners and recesses to catch gaps at joints. Check the main dimensions, which rooms share walls, opening positions and handedness where known. Verify a second dimension independently when available.
2. Test orbit, zoom, Space-drag pan and cutaway. Walk from an entry point through a real doorway, and try crossing its adjacent wall. For furniture-fit questions, check the space a moving object uses, such as a chair pulled out or a cabinet door open.
3. Link the hosted viewer or the named HTML file first. Say how to open it in ordinary language. Include the drawing and model values for key measurements and flag estimates. Keep the editable trace in the project so the user can request changes in the same chat.

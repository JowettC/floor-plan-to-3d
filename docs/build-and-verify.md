# Build and verify a model

The [main guide](../README.md) covers the desktop workflow. These commands are for contributors who want to run the builder directly. From the repository root, use Python 3.9 or later. The builder uses the standard library and bundles Three.js.

## Build the supplied studio

```sh
skill=.agents/skills/floor-plan-to-3d
example="$skill/references/example"
python3 "$skill/scripts/build_viewer.py" "$example/courtyard-studio.json" --check
python3 "$skill/scripts/build_viewer.py" "$example/courtyard-studio.json" --html "local/My Floor Plan.html"
python3 "$skill/scripts/build_viewer.py" "$example/courtyard-studio.json" --out local/studio-viewer
python3 tools/check_studio.py "$example/courtyard-studio.svg" local/studio-viewer/plan.json
```

Open the HTML file directly. The directory output is useful when deploying a static site. To preview the directory locally, run `python3 -m http.server 8766 --bind 127.0.0.1 --directory local/studio-viewer` and open [the local viewer](http://127.0.0.1:8766/).

## Check the drawing

The studio checker reads wall outlines and dimension labels from the source SVG. It checks the whole horizontal wall outline at window height and prints 29 measurement comparisons with a 1 mm tolerance. This checker is specific to the supplied studio. When checking another home, use that drawing’s dimensions and opening positions.

| Feature | Studio drawing |
| --- | ---: |
| Outside width × depth | 6,800 × 4,800 mm |
| Studio and workroom clear widths | 3,800 and 2,520 mm |
| Clear room depth | 4,440 mm |
| Exterior wall and partition thickness | 180 and 120 mm |
| Exterior entrance and partition doorway | 900 and 820 mm |
| North window widths | 1,500 and 1,200 mm |
| Window sill, opening head and ceiling height | 900, 2,100 and 2,700 mm |

The studio was retraced from its SVG in a fresh checkout. All 29 measurements agreed to the nearest millimetre. The walkthrough crossed the 820 mm doorway and stopped against the partition beside it. In a second test, Codex traced a different plan from a PNG. The printed 8.40 × 5.60 m wall-centre dimensions and 200 mm exterior walls gave an 8.60 × 5.80 m outside footprint. All 32 comparisons against the rendered walls and openings agreed to the nearest millimetre.

## Revise a trace

Keep the original drawing and editable plan under `local/` in this checkout. Follow the [plan format](../.agents/skills/floor-plan-to-3d/references/plan-format.md) for room outlines, walls, openings and furniture sizes. Run the builder again after editing. A rebuild in a generated directory updates its plan if the other files still match the template. Use a new directory if you have customised the viewer code.

[Calibration and tracing workflow](../.agents/skills/floor-plan-to-3d/SKILL.md) · [Bundled Three.js license](../.agents/skills/floor-plan-to-3d/assets/viewer/vendor/LICENSE-three.txt)

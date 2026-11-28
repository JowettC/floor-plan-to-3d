# Floor Plan to 3D

Give Codex a floor-plan drawing and get an editable, walkable model. Start with the rooms, walls, doors and windows. Once those match your drawing, you can ask Codex to try furniture or propose a different layout. The viewer runs locally and works with a mouse, keyboard or touchscreen.

![A cutaway view of the fictional two-room studio, with an opening through the shared partition and two windows on the far wall](docs/studio-view.png)

[See the dimensioned drawing](.agents/skills/floor-plan-to-3d/references/example/courtyard-studio.svg) · [Inspect the editable model](.agents/skills/floor-plan-to-3d/references/example/courtyard-studio.json)

## 1. Open the project in Codex

You’ll need Git, Python 3.9 or newer and a browser with WebGL 2. For a custom drawing, use a signed-in Codex app, IDE extension or CLI with access to your local project. The sample build uses Python’s standard library and includes its own copy of Three.js.

On this GitHub page, open **Code → HTTPS** and copy the clone URL. On macOS, Linux or Windows with Git Bash, run the following block in a terminal. Paste the copied URL and press Enter when prompted.

```sh
printf 'GitHub HTTPS clone URL: '
read -r repo_url
git clone "$repo_url" floor-plan-to-3d && cd floor-plan-to-3d
python3 --version
mkdir -p local/input
```

Open the cloned folder as a Codex project, or start the CLI by typing `codex` in that directory. In a new chat, type `$floor-plan-to-3d` to select the skill. The checkout includes the skill under `.agents/skills/`. If it doesn’t appear, confirm that you opened the folder containing this README and restart Codex. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills)

## 2. Build from your drawing

Place your PDF, PNG, JPEG or SVG in `local/input/`, or attach the file in your Codex chat. Use a legible page that includes the full perimeter. If you have multiple drawings, identify which page shows the original walls and which shows your proposed changes.

Give at least one real length with identifiable endpoints, such as “the outside faces of the west and east walls are 6.80 m apart.” A second length running the other way helps detect a stretched scan. A clear doorway width is useful if the drawing has no printed dimensions. Point out the entrance or the top of the drawing if the orientation is ambiguous.

Paste this prompt in Codex. If you attached the file, replace “the drawing in `local/input/`” with “the attached drawing.”

> Use $floor-plan-to-3d on the drawing in `local/input/`. Build a plain, single-level model with the rooms, walls, doors and windows shown. Save the editable trace as `local/plan.json` and build the viewer in `local/viewer/`. Compare the overall width, depth, room widths and opening sizes against the drawing. Show the drawing value and model value side by side, and label any assumptions.

Codex reads the drawing and prepares the metric trace. The Python builder turns that trace into a static website. Open **Plan notes** in the viewer to see the drawing references and assumptions. If the drawing has no reliable dimension, a draft can preserve the proportions and display **Approximate scale**. Supply a known length later to calibrate it.

Your inputs, editable trace and generated site can stay under `local/`, which Git ignores in this checkout. The viewer reads its geometry from its own `plan.json`. Before sharing a viewer, check the plan title, notes and room labels for details you want to keep private.

## 3. Open the viewer

From the repository root, run this in a terminal and keep it running while you explore. If Codex is running in the first terminal, use a second terminal in the same folder.

```sh
python3 -m http.server 8765 --bind 127.0.0.1 --directory local/viewer
```

Open **[the local viewer](http://127.0.0.1:8765/)** in your browser. The HTTP server lets the browser load the model and JavaScript modules. If the port is busy, use another port in both the command and the address. Press Ctrl+C in the server terminal to stop it.

| What you want to do | Control |
| --- | --- |
| See the room arrangement | Enable **Cutaway walls**. Drag to orbit. |
| Pan or zoom | Hold **Space** and drag to pan. Scroll or use **+** and **−** to zoom. On touchscreens, drag with two fingers to pan or pinch to zoom. |
| See a room at eye level | Choose **Walkthrough** or pick a room from **Walk to room…**. Drag to look around. Use **W A S D** or the touch arrows to move. |
| Get your bearings | Press **Esc** or select **Orbit** to leave walkthrough. Use **Fit plan** to reframe the model. |

## Try the complete example

You can reproduce the screenshot with the fictional studio supplied in this repo. Run these commands from the repository root. They use the published example trace and write a separate viewer under `local/studio-viewer/`.

```sh
skill=.agents/skills/floor-plan-to-3d
python3 "$skill/scripts/build_viewer.py" "$skill/references/example/courtyard-studio.json" --check
python3 "$skill/scripts/build_viewer.py" "$skill/references/example/courtyard-studio.json" --out local/studio-viewer
python3 tools/check_studio.py "$skill/references/example/courtyard-studio.svg" local/studio-viewer/plan.json
python3 -m http.server 8766 --bind 127.0.0.1 --directory local/studio-viewer
```

Open **[the studio viewer](http://127.0.0.1:8766/)**. The checker reads the dimension labels and wall outlines from the SVG, converts the model’s metres to millimetres and prints 29 comparisons. It also checks the full horizontal wall outline at window height, including the exterior corners. The supplied trace should pass with a largest measurement difference of 0.000 mm at the displayed precision. The 1 mm tolerance applies to this dimensioned example. These are useful landmarks to check side by side.

| Dimension | On the studio drawing |
| --- | ---: |
| Outside width × depth | 6,800 × 4,800 mm |
| Studio and workroom clear widths | 3,800 mm and 2,520 mm |
| Clear depth inside both rooms | 4,440 mm |
| Exterior wall and shared partition thickness | 180 mm and 120 mm |
| Exterior entrance and interior doorway widths | 900 mm and 820 mm |
| Two north window opening widths | 1,500 mm and 1,200 mm |
| Window sill, opening head and ceiling above floor | 900 mm, 2,100 mm and 2,700 mm |

Switch off **Cutaway walls** to see the full opening heights. Pick **Studio** and walk through the partition doorway into **Workroom**. The solid partition beside it should stop you. The viewer shows the two doors open. Their swing directions are recorded on the drawing and in the notes.

To try the whole tracing workflow on the same example, use an empty `local/input/` folder, copy only the studio SVG into it, and run the prompt in step 2. You can then point `tools/check_studio.py` at `local/viewer/plan.json`. This checker reads features specific to the supplied studio drawing. For another home, use that home's dimension arrows and jamb locations as the reference.

### What the end-to-end tests measured

The studio was retraced from its SVG in a fresh checkout. All 29 measurements agreed with the drawing to the nearest millimetre. A browser walkthrough passed through the 820 mm doorway and stopped against the partition beside it.

In a second test, a fresh Codex session received a different dimensioned PNG. Its 8.40 × 5.60 m dimensions ran between wall centrelines. The rendered model measured 8.60 × 5.80 m between exterior faces, as specified by the 200 mm walls. All 32 checks on the rendered walls and openings agreed to the nearest millimetre. These results apply to the two test drawings. The dimensions and legibility of a new drawing determine which measurements you can verify.

## Revise and check a design

Keep `local/plan.json` as the editable source. To try furniture, give Codex the actual width, depth and height of each piece and name its room or wall. For example, ask it to place a 1.40 × 0.70 × 0.75 m desk against a particular wall, leave the door swing clear and save the furnished option separately. The starter represents furniture as dimensioned blocks. Detailed carpentry, fixtures and finishes can be modelled in a later pass.

After editing a trace, validate it and rebuild from the repo root.

```sh
skill=.agents/skills/floor-plan-to-3d
python3 "$skill/scripts/build_viewer.py" local/plan.json --check
python3 "$skill/scripts/build_viewer.py" local/plan.json --out local/viewer
```

Reload the browser. The builder refreshes the plan in a viewer it generated. If you also customised the viewer files, choose a new output directory to preserve those edits.

Validation checks the data and opening geometry. To check accuracy, compare at least one independent span against the original drawing, measure room widths from the inside wall faces, and check where each opening starts from a known corner. Record which heights were supplied and which were estimated. The starter handles one level per viewer.

[Trace format, units and coordinate conventions](.agents/skills/floor-plan-to-3d/references/plan-format.md) · [Codex workflow and calibration helper](.agents/skills/floor-plan-to-3d/SKILL.md) · [Bundled Three.js license](.agents/skills/floor-plan-to-3d/assets/viewer/vendor/LICENSE-three.txt)

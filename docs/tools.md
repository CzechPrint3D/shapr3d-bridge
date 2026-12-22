# Tools

Your agent picks these by itself. This page is for the curious and for people who write their own prompts and skills.

## Look

| Tool | What it returns |
|---|---|
| `shapr3d_status` | app version, open windows, open dialog, permissions, a newer version of the bridge |
| `shapr3d_read_open_project` | history, dimensions and sketches of the open project |
| `shapr3d_read_design` | the same for a `.shapr` file, also without the app |
| `shapr3d_design_details` | every parameter of one step, or every curve of one sketch |
| `shapr3d_measure` | bodies with names, volume, size, holes and roundings of a STEP, BREP, STL, 3MF or OBJ file |
| `shapr3d_preview` | picture of a STEP or BREP file from any side |
| `shapr3d_screenshot`, `shapr3d_labels` | the Shapr3D window, also in the background |

## Make

| Tool | What it does |
|---|---|
| `shapr3d_create_part` | runs a [build123d](https://build123d.readthedocs.io) script, saves the part and returns its measurements and a preview |
| `shapr3d_change_dimensions` | gives existing history steps or variables new values in a copy, lets Shapr3D rebuild it and reports size, volume and failed steps |

A STEP file is always written, plus STL, 3MF or BREP if you ask for it. Existing files are kept unless the agent is told to overwrite them.

```python
# inputs = {"part": "/Users/you/export.step"}
hole = Pos(0, 0, 0) * Cylinder(10, 40)
result = part - hole
```


```json
{"changes": [{"step": "Extrusion 01", "parameter": "length", "value": 60}]}
```

For a variable: `{"step": "width", "parameter": "value", "value": 60}`. Step names or ids and parameter names come from `shapr3d_read_open_project`. Ids change when a design is opened as a new project.

## Use the app

| Tool | What it does |
|---|---|
| `shapr3d_open` | opens a file as a new project, or adds it to the open one if you ask for that |
| `shapr3d_export` | step, shapr, stl, 3mf, iges, parasolid, obj, glb, usdz, svg (needs a visible sketch), pdf (needs a drawing) |
| `shapr3d_menu` | undo, redo, close the project, anything in the View menu |
| `shapr3d_setup` | installs the helper app and asks for its permissions |
| `shapr3d_update` | installs the newest version of the bridge after you agree; on Windows it gives you the lines to run |

Shapr3D writes OBJ and GLB in metres. STL is always saved in mm, also from a project in inches. 3MF keeps the unit of the project and says so in the file.

## Command line

| Command | |
|---|---|
| `shapr3d-bridge setup` | install the helper app, allow its permissions |
| `shapr3d-bridge add NAME` | add the bridge to `claude-code`, `codex` or `opencode` |
| `shapr3d-bridge config` | settings for all other agents |
| `shapr3d-bridge doctor` | check everything and say what to do; changes nothing |
| `shapr3d-bridge update` | install the newest version |
| `shapr3d-bridge update off` | do not look for a newer version once a day; `on` allows it again |
| `shapr3d-bridge status` | state of Shapr3D and of the helper |
| `shapr3d-bridge uninstall` | remove the helper app and its permissions |

`SHAPR3D_BRIDGE_MODEL_TIMEOUT` sets how many seconds a modelling script may run (300).

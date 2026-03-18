---
name: freecad-cli
description: >
  FreeCAD CLI for bridge inspection CAD workflows. Use this skill when the user
  wants to create DXF/CAD files from bridge inspection data, PDF drawings, or
  damage annotations. Triggers on: "create DXF", "export CAD", "add crack",
  "bridge inspection", "桁下", "損傷図", "cli-anything-freecad", or any request
  to build a drawing project with damage annotations and photo references.
---

# FreeCAD CLI Skill

You have access to the `cli-anything-freecad` command-line tool for creating
bridge inspection CAD (DXF) files. The CLI manages drawing projects as JSON
state files and exports to DXF via FreeCAD.

## Prerequisites Check

Before running any commands, verify the environment:

```bash
# 1. Check CLI is installed
which cli-anything-freecad

# 2. Check FreeCAD is available
/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd --version

# 3. Quick help
cli-anything-freecad --help
```

If CLI is missing: `pip install -e /path/to/freecad/agent-harness`

## Workflow

### 1. Create a project
```bash
cli-anything-freecad drawing new --name "PROJECT_NAME" -o project.json
```

### 2. Draw structural elements
```bash
# Lines (boundary, beams, etc.)
cli-anything-freecad draw line \
  --x1 0 --y1 0 --x2 24000 --y2 0 \
  --layer structure --project project.json

# Text labels
cli-anything-freecad draw text \
  --x 10000 --y 9600 --text "烏山大橋　第1径間" \
  --layer annotations --project project.json

# Circles
cli-anything-freecad draw circle \
  --cx 500 --cy 500 -r 100 \
  --layer structure --project project.json
```

### 3. Add bridge inspection damage

**Cracks** (GA, W, J codes):
```bash
cli-anything-freecad inspect add-crack \
  --x 9000 --y 7000 \
  --width 0.2 --length 850 \
  --code GA30 --project project.json
```

**Damage markers** (X, DSE codes):
```bash
# Valid types: rust, section_loss, corrosion, exposed_rebar,
#              leakage, efflorescence, deformation, crack, spalling, other
cli-anything-freecad inspect add-damage \
  --x 5000 --y 3000 \
  --type section_loss --severity 2 \
  --code X14 --project project.json
```

**Photo reference markers**:
```bash
cli-anything-freecad inspect add-photo-ref \
  --x 9000 --y 9200 --number 18 --project project.json
```

### 4. Manage layers
```bash
# List layers
cli-anything-freecad --json layer list --project project.json

# Add custom layer
cli-anything-freecad layer add --name "custom" --color blue --project project.json
```

**Default layers:** `structure` (white), `damage` (red), `annotations` (cyan), `photo_refs` (green)

### 5. Inspect project state
```bash
cli-anything-freecad --json drawing info --project project.json
```

### 6. Export to DXF
```bash
cli-anything-freecad export dxf \
  --project project.json \
  -o output.dxf
```

## Coordinate System

- **X axis**: span direction (left → right), typically 0–24000mm for a 24m span
- **Y axis**: width direction, typically 0–9000mm
- Deck slab zone: Y = 4500–9000
- Steel member zone: Y = 0–4500
- Photo strip top: Y = 9200
- Photo strip bottom: Y = -200

## Damage Code Reference

| Code prefix | Meaning | CLI command |
|-------------|---------|-------------|
| GA | 床版ひびわれ (deck crack) | `add-crack` |
| W  | 鋼材ひびわれ (steel crack) | `add-crack` |
| J  | 継手ひびわれ (joint crack) | `add-crack` |
| X  | 断面欠損 (section loss)   | `add-damage --type section_loss` |
| DSE | 剥離 (spalling/delamination) | `add-damage --type spalling` |

## JSON Output Mode

Use `--json` for machine-readable output (agent pipelines):
```bash
cli-anything-freecad --json drawing info --project project.json
cli-anything-freecad --json layer list --project project.json
cli-anything-freecad --json draw line --x1 0 --y1 0 --x2 100 --y2 0 --layer structure --project project.json
```

## Source Code Location

```
freecad/agent-harness/
├── setup.py
└── cli_anything/freecad/
    ├── cli.py        # Entry point, all commands
    ├── core.py       # Project state management
    ├── backend.py    # FreeCAD subprocess + ezdxf post-processing
    └── utils/
        └── repl_skin.py  # Interactive REPL
```

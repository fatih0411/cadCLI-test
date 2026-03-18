# BUILD FREECAD CLI — Instructions for Claude Code

## Your Goal
Build a complete CLI (command-line interface) for FreeCAD using the CLI-Anything methodology.
The CLI will let AI agents generate real DXF/CAD files from terminal commands — no GUI needed.

## Reference Project
CLI-Anything by HKUDS: https://github.com/HKUDS/CLI-Anything
Study this project before starting. It shows exactly how to build agent-native CLIs for software like GIMP, Blender, LibreOffice.
The methodology is documented in: cli-anything-plugin/HARNESS.md

---

## PHASE 0 — Setup Check

### Step 1: Check if CLI-Anything plugin is installed in Claude Code
Run this command:
```
ls ~/.claude/plugins/
```
If you see `cli-anything` folder → plugin is installed, skip to Step 3.
If NOT installed → go to Step 2.

### Step 2: Install CLI-Anything plugin manually
```bash
git clone https://github.com/HKUDS/CLI-Anything.git /tmp/cli-anything-repo
cp -r /tmp/cli-anything-repo/cli-anything-plugin ~/.claude/plugins/cli-anything
```
Then reload plugins in Claude Code:
```
/reload-plugins
```

### Step 3: Check if FreeCAD is installed on Mac
```bash
which FreeCADCmd || ls /Applications/FreeCAD.app/Contents/MacOS/FreeCADCmd
```
If NOT installed:
```bash
brew install --cask freecad
```
After install, find FreeCADCmd path:
```bash
find /Applications/FreeCAD.app -name "FreeCADCmd" 2>/dev/null
```
Note this path — you will need it later.

### Step 4: Check Python and ezdxf
```bash
python3 --version   # needs 3.10+
pip3 install ezdxf click pytest
```

---

## PHASE 1 — Read HARNESS.md Methodology

Before writing any code, read the CLI-Anything methodology file:
```bash
cat ~/.claude/plugins/cli-anything/HARNESS.md
```

Key principles to follow from HARNESS.md:
- Build a CLI that wraps REAL software — never fake/simulate it
- Use Click library for CLI framework
- Support `--json` flag on every command for agent consumption
- Support REPL mode (interactive session) when run with no arguments
- Organize under namespace: `cli_anything.freecad`
- Use repl_skin.py for consistent REPL interface
- All tests must use REAL FreeCAD backend — no mocks for rendering

---

## PHASE 2 — Create Project Structure

Create the following folder structure:
```
freecad/
└── agent-harness/
    ├── setup.py
    ├── cli_anything/
    │   └── freecad/
    │       ├── __init__.py
    │       ├── cli.py          ← main CLI entry point
    │       ├── core.py         ← core drawing functions
    │       ├── backend.py      ← FreeCAD Python API wrapper
    │       ├── utils/
    │       │   ├── __init__.py
    │       │   └── repl_skin.py
    │       └── tests/
    │           ├── __init__.py
    │           ├── TEST.md
    │           ├── test_core.py
    │           └── test_e2e.py
```

Create the project folder:
```bash
mkdir -p ~/freecad/agent-harness/cli_anything/freecad/utils
mkdir -p ~/freecad/agent-harness/cli_anything/freecad/tests
```

---

## PHASE 3 — Write Core Modules

### 3.1 Write backend.py
This module wraps FreeCAD's Python API. It must use REAL FreeCAD — not ezdxf simulation.

`backend.py` responsibilities:
- Find FreeCADCmd executable path automatically
- Initialize FreeCAD document programmatically
- Create 2D Draft objects (lines, polylines, circles, text, dimensions)
- Export to DXF format using FreeCAD's built-in exporter
- Run FreeCAD headless using subprocess when needed

Key FreeCAD Python imports to use:
```python
import sys
# Add FreeCAD to path — find this path with: find /Applications/FreeCAD.app -name "*.so" | head -1
FREECAD_LIB = "/Applications/FreeCAD.app/Contents/Resources/lib"
sys.path.insert(0, FREECAD_LIB)
import FreeCAD
import Draft
import Part
```

For headless export to DXF, use subprocess approach:
```python
import subprocess
script = f"""
import FreeCAD
import Draft
import importDXF
# ... drawing code ...
importDXF.export([obj], "{output_path}")
"""
subprocess.run(["FreeCADCmd", "--run-python", script_file])
```

### 3.2 Write core.py
This module defines the drawing state and operations.

`core.py` responsibilities:
- Manage a project state as a Python dict (saved as JSON)
- Functions: new_project, add_line, add_polyline, add_circle, add_text, add_dimension
- Bridge inspection specific functions: add_crack, add_damage_marker, add_photo_ref
- Function: render_to_dxf(project_state, output_path) → calls backend.py

Project state structure (JSON):
```json
{
  "name": "烏山大橋_第1径間",
  "scale": "1:100",
  "layers": ["structure", "damage", "annotations", "photo_refs"],
  "entities": [
    {
      "type": "line",
      "layer": "structure",
      "start": [0, 0],
      "end": [5000, 0],
      "color": "white"
    },
    {
      "type": "crack",
      "layer": "damage",
      "position": [1200, 800],
      "width_mm": 0.2,
      "length_mm": 850,
      "damage_code": "GA30",
      "color": "red"
    },
    {
      "type": "photo_ref",
      "layer": "photo_refs",
      "position": [1100, 750],
      "number": 15
    }
  ]
}
```

### 3.3 Write cli.py
This is the main Click CLI entry point.

Required commands:
```
cli-anything-freecad drawing new --name "bridge" -o project.json
cli-anything-freecad drawing info --project project.json
cli-anything-freecad layer list --project project.json

cli-anything-freecad draw line --x1 0 --y1 0 --x2 5000 --y2 0 --layer structure --project project.json
cli-anything-freecad draw circle --cx 500 --cy 500 --r 100 --layer structure --project project.json
cli-anything-freecad draw text --x 100 --y 100 --text "主桁" --layer annotations --project project.json

cli-anything-freecad inspect add-crack --x 1200 --y 800 --width 0.2 --length 850 --code GA30 --project project.json
cli-anything-freecad inspect add-photo-ref --x 1100 --y 750 --number 15 --project project.json
cli-anything-freecad inspect add-damage --x 500 --y 300 --type rust --severity 3 --code W21 --project project.json

cli-anything-freecad export dxf --project project.json -o output.dxf
cli-anything-freecad export pdf --project project.json -o output.pdf
```

Every command must support `--json` flag:
```bash
cli-anything-freecad --json drawing info --project project.json
# Returns: {"name": "...", "entity_count": 5, "layers": [...]}
```

REPL mode when run with no arguments:
```bash
cli-anything-freecad
# Enters interactive session:
# freecad> drawing new --name "test" -o test.json
# freecad[test]> draw line --x1 0 --y1 0 --x2 100 --y2 0
# freecad[test]*> export dxf -o test.dxf
```

### 3.4 Write repl_skin.py
Copy repl_skin.py from CLI-Anything repo and customize for FreeCAD:
```bash
cp /tmp/cli-anything-repo/cli-anything-plugin/repl_skin.py \
   ~/freecad/agent-harness/cli_anything/freecad/utils/repl_skin.py
```
Customize: change banner text to FreeCAD, change prompt to `freecad>`.

---

## PHASE 4 — Write setup.py

```python
from setuptools import setup, find_packages

setup(
    name="cli-anything-freecad",
    version="1.0.0",
    packages=find_packages(),
    install_requires=["click>=8.0", "ezdxf"],
    entry_points={
        "console_scripts": [
            "cli-anything-freecad=cli_anything.freecad.cli:main",
        ],
    },
)
```

Install:
```bash
cd ~/freecad/agent-harness
pip install -e .
which cli-anything-freecad  # verify it's on PATH
```

---

## PHASE 5 — Write Tests

### test_core.py (unit tests — no FreeCAD needed)
Test these functions with synthetic data (no real FreeCAD call):
- `new_project()` → creates valid project dict
- `add_line()` → adds line entity to project state
- `add_crack()` → adds crack entity with correct fields
- `add_photo_ref()` → adds photo reference entity
- `project_to_json()` → serializes correctly
- `load_project()` → deserializes correctly

Minimum: 30 unit tests.

### test_e2e.py (end-to-end tests — uses real FreeCAD)
Test the full pipeline:
- Create project → add entities → export DXF → verify file exists
- Verify DXF file is valid (check header bytes, open with ezdxf)
- Verify correct number of entities in DXF
- Verify layers exist in DXF output
- Test bridge inspection workflow: add 3 cracks + 2 photo refs → export → verify

Minimum: 20 E2E tests.

Run tests:
```bash
cd ~/freecad/agent-harness
python3 -m pytest cli_anything/freecad/tests/ -v
```

---

## PHASE 6 — Create FREECAD.md Architecture Document

Create `~/freecad/FREECAD.md` documenting:
- How FreeCAD headless mode works on Mac
- FreeCAD Python API path and import instructions
- Known limitations (what FreeCAD CLI can and cannot do)
- Layer system design decisions
- Bridge inspection damage type system (crack types, severity codes)
- DXF export method chosen and why

---

## PHASE 7 — Verify Everything Works

Run this full verification sequence:
```bash
# 1. Check install
which cli-anything-freecad

# 2. Test help
cli-anything-freecad --help

# 3. Create a test project
cli-anything-freecad drawing new --name "test_bridge" -o /tmp/test.json

# 4. Add some entities
cli-anything-freecad draw line --x1 0 --y1 0 --x2 1000 --y2 0 --layer structure --project /tmp/test.json
cli-anything-freecad inspect add-crack --x 500 --y 0 --width 0.2 --length 300 --code GA01 --project /tmp/test.json
cli-anything-freecad inspect add-photo-ref --x 490 --y 0 --number 1 --project /tmp/test.json

# 5. Export
cli-anything-freecad export dxf --project /tmp/test.json -o /tmp/test_output.dxf

# 6. Verify DXF is valid
python3 -c "import ezdxf; doc = ezdxf.readfile('/tmp/test_output.dxf'); print('VALID DXF - entities:', len(list(doc.modelspace())))"

# 7. Test JSON mode
cli-anything-freecad --json drawing info --project /tmp/test.json

# 8. Run all tests
cd ~/freecad/agent-harness
python3 -m pytest cli_anything/freecad/tests/ -v --tb=short
```

All tests must pass before the CLI is considered complete.

---

## CRITICAL RULES (from CLI-Anything HARNESS.md)

1. **Use REAL FreeCAD** — the CLI must call actual FreeCAD for rendering. Do not substitute ezdxf for rendering. Use ezdxf only for reading/verifying output.

2. **Tests must FAIL if FreeCAD is missing** — do not skip or mock E2E tests when FreeCAD is not installed. Failure = signal that real software is required.

3. **Every command outputs JSON when `--json` flag is used** — this is mandatory for agent consumption.

4. **REPL mode is required** — run `cli-anything-freecad` with no args → enter interactive session.

5. **State is saved as JSON** — project state persists between commands via a .json file. Never use in-memory-only state.

6. **Verify DXF output** — do not trust that export succeeded because exit code is 0. Check file exists + has correct size + is parseable by ezdxf.

---

## Expected Output

When this build is complete, you should have:
- `cli-anything-freecad` command on PATH
- Full REPL mode working
- 50+ tests passing (unit + E2E)
- Clean DXF output from a bridge inspection workflow
- `~/freecad/FREECAD.md` architecture document

## Bridge Inspection Workflow Demo (Final Test)

This exact sequence must work end-to-end:
```bash
cli-anything-freecad drawing new --name "烏山大橋_第1径間" -o bridge.json

# Add structure
cli-anything-freecad draw line --x1 0 --y1 0 --x2 8000 --y2 0 --layer structure --project bridge.json

# Add damage from PDF
cli-anything-freecad inspect add-crack --x 1200 --y 50 --width 0.2 --length 850 --code GA30 --project bridge.json
cli-anything-freecad inspect add-crack --x 3000 --y 80 --width 0.3 --length 1200 --code W21 --project bridge.json
cli-anything-freecad inspect add-photo-ref --x 1100 --y 20 --number 19 --project bridge.json
cli-anything-freecad inspect add-photo-ref --x 2900 --y 20 --number 20 --project bridge.json

# Export
cli-anything-freecad export dxf --project bridge.json -o 烏山大橋_損傷図.dxf

echo "Done. Open 烏山大橋_損傷図.dxf in FreeCAD or any CAD viewer."
```

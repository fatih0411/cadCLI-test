# FreeCAD CLI — Architecture Document

## Overview

`cli-anything-freecad` is a headless FreeCAD CLI built using the CLI-Anything methodology.
It wraps real FreeCAD for DXF generation from terminal commands — suitable for AI agents
performing bridge inspection documentation workflows.

---

## FreeCAD Headless Mode on Mac

### Executable

FreeCAD on macOS does not ship a standalone `FreeCADCmd` binary in the expected path.
The correct headless executable is:

```
/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
```

This is a native arm64 Mach-O binary that runs Python scripts in FreeCAD's bundled
Python 3.11 environment without requiring a display or GUI.

### Invocation pattern

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd /path/to/script.py
```

Scripts run in FreeCAD's Python environment where `FreeCAD`, `Draft`, `Part`,
`Import`, and all workbench modules are available.

### Why subprocess (not direct import)

System Python (3.12) cannot import `FreeCAD.so` directly because:
- The `.so` is compiled against FreeCAD's bundled Python 3.11
- FreeCAD requires its own `sys.path` setup pointing at its bundled libraries

All FreeCAD work is therefore done by generating a Python script and executing it
via `subprocess.run([freecadcmd, script_path])`.

### Python paths inside scripts

```python
import sys
sys.path.insert(0, "/Applications/FreeCAD.app/Contents/Resources/lib")
sys.path.insert(0, "/Applications/FreeCAD.app/Contents/Resources/Mod/Draft")
import FreeCAD
import Draft
import Part
import Import
```

---

## DXF Export Method

### Chosen approach: `Import.writeDXFObject()`

```python
import Import
Import.writeDXFObject(doc.Objects, output_path, 14, False)
```

Arguments: `(objects_list, output_path, dxf_version=14, use_legacy=False)`

**Why**: This is the C++ non-legacy exporter built into FreeCAD. It is:
- Always available (compiled into FreeCAD, no external dependency)
- Faster than the Python legacy exporter
- Respects layer grouping from `Draft.make_layer()`

**Not used**: `importDXF.export()` (Python legacy path) requires `dxfLibrary.py`
and is slower. `ezdxf` is used only for verification/reading DXF output.

### DXF entity mapping

| Project entity | FreeCAD objects created |
|---|---|
| `line` | `Draft.make_line()` |
| `circle` | `Draft.make_circle()` |
| `text` | `Draft.make_text()` |
| `crack` | `Draft.make_line()` + `Draft.make_text()` (damage code label) |
| `damage` | `Draft.make_circle()` (25mm marker) + `Draft.make_text()` |
| `photo_ref` | `Draft.make_circle()` (20mm marker) + `Draft.make_text()` |

---

## Layer System Design

### Default layers

| Layer | Color | Line Width | Purpose |
|---|---|---|---|
| `structure` | white | 2.0 | Primary structural elements |
| `damage` | red | 1.5 | Damage annotations (cracks, rust) |
| `annotations` | cyan | 1.0 | Text labels, dimensions |
| `photo_refs` | green | 1.0 | Photo reference markers |

### Layer creation in headless mode

```python
layer = Draft.make_layer(name="structure")
layer.Label = "structure"
# Add objects to layer:
layer.addObject(line_obj)
```

In headless mode (`App.GuiUp == False`), layer ViewProvider color/width properties
are not applied. The layer `Group` property still works for DXF layer assignment.

---

## Bridge Inspection Damage System

### Crack types and codes

Damage codes follow Japanese bridge inspection standards (道路橋定期点検要領):

| Code prefix | Category |
|---|---|
| GA | Girder (主桁) cracks |
| W | Web plate defects |
| F | Flange damage |
| B | Bearing damage |

### Severity scale (損傷度)

| Level | Description |
|---|---|
| 1 | No action required |
| 2 | Monitor |
| 3 | Plan repair |
| 4 | Repair promptly |
| 5 | Emergency repair |

### Supported damage types

`crack`, `rust`, `corrosion`, `spalling`, `deformation`, `efflorescence`,
`leakage`, `exposed_rebar`, `section_loss`, `other`

---

## Known Limitations

1. **Text rendering in DXF**: `Draft.make_text()` creates `App::FeaturePython` objects.
   These are exported as MTEXT or TEXT entities by `Import.writeDXFObject`, but exact
   font/size rendering depends on the CAD viewer.

2. **PDF export**: FreeCAD has no simple headless 2D PDF export for Draft objects.
   The `export pdf` command uses: DXF → ezdxf → matplotlib → PDF. This is a best-effort
   rasterized export, not vector CAD output.

3. **FreeCAD startup time**: Each `export dxf` command spawns a new `freecadcmd` process
   which takes 2-5 seconds to initialize. This is by design (safe isolation) but means
   DXF export is not instantaneous.

4. **No per-entity subprocess**: All entities are batched and rendered in a single
   subprocess call. There is no per-entity FreeCAD call (too slow).

5. **GUI modules in headless mode**: Some FreeCAD modules (e.g. `FreeCADGui`) import
   fine in headless mode but their visual properties are no-ops. This is expected.

---

## Project State Format

State is persisted as JSON between CLI commands:

```json
{
  "version": "1.0.0",
  "name": "烏山大橋_第1径間",
  "scale": "1:100",
  "created_at": "2026-03-18T00:00:00+00:00",
  "modified_at": "2026-03-18T00:01:00+00:00",
  "layers": {
    "structure": {"color": "white", "line_width": 2.0},
    "damage": {"color": "red", "line_width": 1.5}
  },
  "entities": [
    {
      "id": "a1b2c3d4",
      "type": "line",
      "layer": "structure",
      "x1": 0, "y1": 0, "x2": 8000, "y2": 0,
      "created_at": "2026-03-18T00:00:30+00:00"
    },
    {
      "id": "e5f6a7b8",
      "type": "crack",
      "layer": "damage",
      "x": 1200, "y": 50,
      "width_mm": 0.2,
      "length_mm": 850,
      "damage_code": "GA30",
      "created_at": "2026-03-18T00:00:45+00:00"
    }
  ],
  "metadata": {}
}
```

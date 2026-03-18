"""
backend.py — FreeCAD subprocess wrapper.

All FreeCAD operations are executed inside freecadcmd's bundled Python 3.11
environment. This module generates Python scripts and executes them via
subprocess, then parses the JSON result from stdout.
"""

import json
import os
import subprocess
import tempfile

FREECADCMD = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
FREECAD_MOD = "/Applications/FreeCAD.app/Contents/Resources/Mod"
FREECAD_LIB = "/Applications/FreeCAD.app/Contents/Resources/lib"


class FreeCADBackend:
    def __init__(self, freecadcmd_path=None):
        self.freecadcmd = freecadcmd_path or FREECADCMD
        if not os.path.exists(self.freecadcmd):
            raise FileNotFoundError(
                f"freecadcmd not found at {self.freecadcmd}. "
                "Install FreeCAD or set freecadcmd_path."
            )

    def check_available(self):
        """Return True if freecadcmd is executable and responds."""
        try:
            result = subprocess.run(
                [self.freecadcmd, "--version"],
                capture_output=True, timeout=30
            )
            return result.returncode == 0
        except Exception:
            return False

    def render_to_dxf(self, project_state: dict, output_path: str) -> dict:
        """
        Render the full project state to a DXF file using real FreeCAD.
        FreeCAD handles geometry (lines, circles); ezdxf post-processes text
        entities with full Unicode/Japanese support.
        Returns {"success": bool, "output_path": str, "entity_count": int, "errors": list}.
        """
        script = self._generate_dxf_script(project_state, output_path)
        result = self._run_script(script)
        if result.get("success"):
            self._add_texts_with_ezdxf(project_state, output_path)
        return result

    def _add_texts_with_ezdxf(self, project_state: dict, output_path: str) -> None:
        """Post-process the DXF to add text entities using ezdxf (full Unicode support).

        Draft.make_text() returns FeaturePython objects that fail addObject(),
        so we bypass FreeCAD for all text and write it directly with ezdxf.
        """
        import ezdxf

        doc = ezdxf.readfile(output_path)
        msp = doc.modelspace()

        # Ensure semantic layer names exist in the DXF
        layers = project_state.get("layers", {})
        for layer_name in layers:
            if layer_name not in doc.layers:
                doc.layers.add(layer_name)

        for entity in project_state.get("entities", []):
            etype = entity.get("type")
            layer = entity.get("layer", "0")

            if etype == "text":
                msp.add_text(
                    entity["text"],
                    dxfattribs={
                        "insert": (entity["x"], entity["y"]),
                        "layer": layer,
                        "height": 100,
                    },
                )

            elif etype == "crack":
                code = entity.get("damage_code", entity.get("code", ""))
                if code:
                    msp.add_text(
                        code,
                        dxfattribs={
                            "insert": (entity["x"], entity["y"] + 50),
                            "layer": layer,
                            "height": 80,
                        },
                    )

            elif etype == "damage":
                code = entity.get("damage_code", entity.get("code", ""))
                severity = entity.get("severity", "")
                label = f"{code} S{severity}" if code else ""
                if label:
                    msp.add_text(
                        label,
                        dxfattribs={
                            "insert": (entity["x"] + 30, entity["y"]),
                            "layer": layer,
                            "height": 80,
                        },
                    )

            elif etype == "photo_ref":
                number = entity.get("number", "")
                msp.add_text(
                    f"P{number}",
                    dxfattribs={
                        "insert": (entity["x"] + 25, entity["y"]),
                        "layer": layer,
                        "height": 80,
                    },
                )

        doc.saveas(output_path)

    def _run_script(self, script: str) -> dict:
        """Write script to a temp file, execute with freecadcmd, return parsed result."""
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".py", delete=False, encoding="utf-8"
            ) as f:
                f.write(script)
                tmp = f.name

            result = subprocess.run(
                [self.freecadcmd, tmp],
                capture_output=True, text=True, timeout=120,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}
            )

            # Extract JSON from stdout (last JSON object in output)
            json_result = self._extract_json(result.stdout)
            if json_result is not None:
                return json_result

            # No JSON found — return error with stderr
            return {
                "success": False,
                "errors": [result.stderr.strip() or "No JSON output from FreeCAD script"],
                "stdout": result.stdout.strip(),
                "returncode": result.returncode,
            }
        finally:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)

    def _extract_json(self, stdout: str):
        """Find and parse the last JSON object printed to stdout."""
        lines = stdout.strip().splitlines()
        for line in reversed(lines):
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
        return None

    def _generate_dxf_script(self, project_state: dict, output_path: str) -> str:
        """Generate a self-contained Python script to run inside freecadcmd."""
        # Embed the project state and output path as JSON literals
        state_json = json.dumps(project_state, ensure_ascii=False)
        output_path_escaped = output_path.replace("\\", "\\\\")

        return f'''
import sys
import json
import os
import traceback

sys.path.insert(0, "{FREECAD_LIB}")
sys.path.insert(0, "{FREECAD_MOD}/Draft")

project_state = json.loads({repr(state_json)})
output_path = {repr(output_path)}

try:
    import FreeCAD
    import FreeCADGui
    FreeCADGui.showMainWindow = lambda: None
except Exception:
    pass

try:
    import FreeCAD
    import Draft
    import Part

    doc = FreeCAD.newDocument("Export")

    # Create layers
    layer_objects = {{}}
    layers = project_state.get("layers", {{}})
    for layer_name in layers:
        try:
            layer = Draft.make_layer(name=layer_name)
            layer.Label = layer_name
            layer_objects[layer_name] = layer
        except Exception as e:
            pass

    doc.recompute()

    # Track created objects for DXF export
    created_objects = []
    entity_count = 0

    for entity in project_state.get("entities", []):
        etype = entity.get("type")
        layer_name = entity.get("layer", "0")
        layer_obj = layer_objects.get(layer_name)

        try:
            obj = None

            if etype == "line":
                p1 = FreeCAD.Vector(entity["x1"], entity["y1"], 0)
                p2 = FreeCAD.Vector(entity["x2"], entity["y2"], 0)
                obj = Draft.make_line(p1, p2)

            elif etype == "circle":
                placement = FreeCAD.Placement(
                    FreeCAD.Vector(entity["cx"], entity["cy"], 0),
                    FreeCAD.Rotation()
                )
                obj = Draft.make_circle(entity["r"], placement=placement)

            elif etype == "text":
                pass  # Handled by ezdxf post-processing (_add_texts_with_ezdxf)

            elif etype == "crack":
                # Render as a line representing crack path + text label
                x, y = entity["x"], entity["y"]
                length = entity.get("length_mm", entity.get("length", 100))
                p1 = FreeCAD.Vector(x, y, 0)
                p2 = FreeCAD.Vector(x + length, y, 0)
                obj = Draft.make_line(p1, p2)
                # Text label handled by ezdxf post-processing

            elif etype == "damage":
                x, y = entity["x"], entity["y"]
                # Render as small circle marker + text
                placement = FreeCAD.Placement(
                    FreeCAD.Vector(x, y, 0),
                    FreeCAD.Rotation()
                )
                obj = Draft.make_circle(25, placement=placement)
                # Text label handled by ezdxf post-processing

            elif etype == "photo_ref":
                x, y = entity["x"], entity["y"]
                placement = FreeCAD.Placement(
                    FreeCAD.Vector(x, y, 0),
                    FreeCAD.Rotation()
                )
                obj = Draft.make_circle(20, placement=placement)
                # Text label handled by ezdxf post-processing

            if obj is not None:
                if layer_obj:
                    layer_obj.addObject(obj)
                created_objects.append(obj)
                entity_count += 1

        except Exception as e:
            pass  # Skip bad entities, continue

    doc.recompute()

    # Export to DXF using the C++ Import module (non-legacy path)
    import Import
    all_objects = [o for o in doc.Objects if hasattr(o, "Shape") or o.TypeId.startswith("App::")]
    # Export all objects including layers
    export_objects = list(doc.Objects)
    Import.writeDXFObject(export_objects, output_path, 14, False)

    # Verify output
    file_exists = os.path.exists(output_path)
    file_size = os.path.getsize(output_path) if file_exists else 0

    print(json.dumps({{
        "success": file_exists and file_size > 0,
        "output_path": output_path,
        "entity_count": entity_count,
        "file_size": file_size,
        "errors": []
    }}))

except Exception as e:
    print(json.dumps({{
        "success": False,
        "output_path": output_path,
        "entity_count": 0,
        "file_size": 0,
        "errors": [str(e), traceback.format_exc()]
    }}))
'''

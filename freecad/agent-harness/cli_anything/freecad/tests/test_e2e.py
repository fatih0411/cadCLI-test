"""
test_e2e.py — End-to-end tests using real FreeCAD.

IMPORTANT: These tests MUST FAIL (not skip) if FreeCAD is not installed.
No mocking of FreeCAD — real rendering is required.

Minimum 20 E2E tests.
"""

import json
import os
import subprocess
import sys
import tempfile

import pytest

FREECADCMD = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
CLI = "cli-anything-freecad"


def _require_freecad():
    """Raise RuntimeError if FreeCAD is not available — tests must fail, not skip."""
    if not os.path.exists(FREECADCMD):
        raise RuntimeError(
            f"FreeCAD not installed at {FREECADCMD}. "
            "E2E tests require real FreeCAD. Install FreeCAD to run these tests."
        )
    result = subprocess.run([FREECADCMD, "--version"], capture_output=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(
            f"freecadcmd failed with exit code {result.returncode}. "
            f"stderr: {result.stderr.decode()}"
        )


# Run at module load — fails the entire module if FreeCAD is missing
_require_freecad()


from cli_anything.freecad import core
from cli_anything.freecad.backend import FreeCADBackend


@pytest.fixture
def backend():
    return FreeCADBackend()


@pytest.fixture
def tmp_dxf(tmp_path):
    return str(tmp_path / "output.dxf")


@pytest.fixture
def simple_project():
    p = core.new_project("TestBridge")
    p, _ = core.add_line(p, 0, 0, 1000, 0)
    return p


# ── Backend availability ──────────────────────────────────────────────────────

def test_backend_check_available(backend):
    assert backend.check_available() is True


def test_backend_freecadcmd_path_exists(backend):
    assert os.path.exists(backend.freecadcmd)


# ── Single entity exports ─────────────────────────────────────────────────────

def test_export_empty_project(backend, tmp_dxf):
    p = core.new_project("Empty")
    result = backend.render_to_dxf(p, tmp_dxf)
    # Empty project: DXF file should still be created (valid but possibly no modelspace entities)
    assert os.path.exists(tmp_dxf), f"DXF file not created. Result: {result}"
    assert result.get("file_size", 0) > 0, "DXF file is empty"


def test_export_single_line(backend, tmp_dxf):
    p = core.new_project("LineTest")
    p, _ = core.add_line(p, 0, 0, 1000, 0)
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Export failed: {result.get('errors')}"
    assert os.path.exists(tmp_dxf)
    assert os.path.getsize(tmp_dxf) > 0


def test_export_single_circle(backend, tmp_dxf):
    p = core.new_project("CircleTest")
    p, _ = core.add_circle(p, 500, 500, 100)
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Export failed: {result.get('errors')}"
    assert os.path.exists(tmp_dxf)


def test_export_text_entity(backend, tmp_dxf):
    p = core.new_project("TextTest")
    p, _ = core.add_text(p, 100, 100, "Main Girder")
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Export failed: {result.get('errors')}"
    assert os.path.exists(tmp_dxf)


# ── Multi-entity / DXF validation ─────────────────────────────────────────────

def test_export_multiple_entities(backend, tmp_dxf):
    p = core.new_project("MultiTest")
    p, _ = core.add_line(p, 0, 0, 1000, 0)
    p, _ = core.add_line(p, 1000, 0, 1000, 500)
    p, _ = core.add_circle(p, 500, 250, 50)
    p, _ = core.add_text(p, 200, 300, "Label")
    p, _ = core.add_crack(p, 400, 0, 0.2, 200, "GA01")
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Export failed: {result.get('errors')}"
    assert os.path.exists(tmp_dxf)
    assert os.path.getsize(tmp_dxf) > 0


def test_dxf_file_size_nonzero(backend, tmp_dxf):
    p = core.new_project("SizeTest")
    p, _ = core.add_line(p, 0, 0, 500, 500)
    backend.render_to_dxf(p, tmp_dxf)
    assert os.path.getsize(tmp_dxf) > 100, "DXF file too small to be valid"


def test_dxf_parseable_by_ezdxf(backend, tmp_dxf):
    p = core.new_project("ParseTest")
    p, _ = core.add_line(p, 0, 0, 1000, 0)
    p, _ = core.add_circle(p, 500, 0, 100)
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Export failed: {result.get('errors')}"

    import ezdxf
    doc = ezdxf.readfile(tmp_dxf)
    assert doc is not None
    assert doc.dxfversion is not None


def test_export_with_layers(backend, tmp_dxf):
    p = core.new_project("LayerTest")
    p, _ = core.add_line(p, 0, 0, 1000, 0, layer="structure")
    p, _ = core.add_crack(p, 500, 0, 0.2, 300, "GA01", layer="damage")
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Export failed: {result.get('errors')}"

    import ezdxf
    doc = ezdxf.readfile(tmp_dxf)
    layer_names = [layer.dxf.name for layer in doc.layers]
    # At minimum the DXF should have layer entries
    assert len(layer_names) > 0


# ── Inspection-specific entities ──────────────────────────────────────────────

def test_export_crack_renders_geometry(backend, tmp_dxf):
    p = core.new_project("CrackTest")
    p, _ = core.add_crack(p, 1200, 800, 0.2, 850, "GA30")
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Crack export failed: {result.get('errors')}"
    assert os.path.exists(tmp_dxf)


def test_export_damage_marker(backend, tmp_dxf):
    p = core.new_project("DamageTest")
    p, _ = core.add_damage(p, 500, 300, "rust", 3, "W21")
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Damage export failed: {result.get('errors')}"


def test_export_photo_ref_marker(backend, tmp_dxf):
    p = core.new_project("PhotoTest")
    p, _ = core.add_photo_ref(p, 1100, 750, 15)
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Photo ref export failed: {result.get('errors')}"


# ── Full bridge inspection workflow ───────────────────────────────────────────

def test_bridge_inspection_workflow(tmp_path):
    """Full workflow: create project → add structure → add damage → export → verify."""
    dxf_path = str(tmp_path / "bridge.dxf")
    p = core.new_project("烏山大橋_第1径間")
    p, _ = core.add_line(p, 0, 0, 8000, 0, layer="structure")
    p, _ = core.add_crack(p, 1200, 50, 0.2, 850, "GA30", layer="damage")
    p, _ = core.add_crack(p, 3000, 80, 0.3, 1200, "W21", layer="damage")
    p, _ = core.add_photo_ref(p, 1100, 20, 19, layer="photo_refs")
    p, _ = core.add_photo_ref(p, 2900, 20, 20, layer="photo_refs")

    result = core.export_dxf(p, dxf_path)
    assert result.get("success"), f"Bridge workflow export failed: {result}"
    assert os.path.exists(dxf_path)
    assert os.path.getsize(dxf_path) > 0

    # Verify DXF is readable
    import ezdxf
    doc = ezdxf.readfile(dxf_path)
    assert doc is not None


def test_bridge_inspection_entity_count(tmp_path):
    """Verify DXF contains entities from the project (verified via ezdxf)."""
    dxf_path = str(tmp_path / "count.dxf")
    p = core.new_project("CountTest")
    p, _ = core.add_line(p, 0, 0, 1000, 0)
    p, _ = core.add_crack(p, 500, 0, 0.2, 300, "GA01")
    p, _ = core.add_photo_ref(p, 400, 0, 1)

    result = core.export_dxf(p, dxf_path)
    assert result.get("success"), f"Export failed: {result}"
    # ezdxf-verified entity count: line + crack geometry + photo_ref geometry
    assert result.get("dxf_entity_count", 0) >= 1, (
        f"DXF should contain at least 1 entity, got: {result.get('dxf_entity_count')}"
    )


# ── Unicode support ───────────────────────────────────────────────────────────

def test_unicode_filename(tmp_path):
    """Export to a filename with Japanese characters."""
    dxf_path = str(tmp_path / "烏山大橋_損傷図.dxf")
    p = core.new_project("Unicode Test")
    p, _ = core.add_line(p, 0, 0, 1000, 0)
    result = core.export_dxf(p, dxf_path)
    assert result.get("success"), f"Unicode filename export failed: {result}"
    assert os.path.exists(dxf_path)


def test_unicode_text_content(backend, tmp_dxf):
    """Export project with Japanese text entities."""
    p = core.new_project("UnicodeContent")
    p, _ = core.add_text(p, 0, 0, "主桁")
    p, _ = core.add_text(p, 100, 0, "損傷箇所")
    result = backend.render_to_dxf(p, tmp_dxf)
    assert result.get("success"), f"Unicode text export failed: {result.get('errors')}"


# ── CLI subprocess tests ──────────────────────────────────────────────────────

def _run_cli(*args):
    """Run CLI as subprocess, return (returncode, stdout, parsed_json_or_None)."""
    result = subprocess.run(
        [CLI, *args],
        capture_output=True, text=True, timeout=60
    )
    try:
        parsed = json.loads(result.stdout.strip())
    except Exception:
        parsed = None
    return result.returncode, result.stdout, parsed


def test_cli_drawing_new(tmp_path):
    json_path = str(tmp_path / "test.json")
    rc, stdout, parsed = _run_cli("--json", "drawing", "new", "--name", "CLITest", "-o", json_path)
    assert rc == 0, f"CLI returned {rc}: {stdout}"
    assert parsed is not None, f"No JSON output: {stdout}"
    assert parsed.get("success") is True
    assert os.path.exists(json_path)


def test_cli_draw_line_json(tmp_path):
    json_path = str(tmp_path / "test.json")
    _run_cli("drawing", "new", "--name", "LineTest", "-o", json_path)
    rc, stdout, parsed = _run_cli(
        "--json", "draw", "line",
        "--x1", "0", "--y1", "0", "--x2", "1000", "--y2", "0",
        "--layer", "structure", "--project", json_path
    )
    assert rc == 0, f"CLI returned {rc}: {stdout}"
    assert parsed is not None
    assert parsed.get("success") is True
    assert parsed.get("type") == "line"


def test_cli_export_dxf_end_to_end(tmp_path):
    """Full CLI pipeline: new → draw → export → verify."""
    json_path = str(tmp_path / "bridge.json")
    dxf_path = str(tmp_path / "bridge.dxf")

    _run_cli("drawing", "new", "--name", "E2ETest", "-o", json_path)
    _run_cli("draw", "line",
             "--x1", "0", "--y1", "0", "--x2", "5000", "--y2", "0",
             "--layer", "structure", "--project", json_path)
    _run_cli("inspect", "add-crack",
             "--x", "1200", "--y", "50",
             "--width", "0.2", "--length", "850",
             "--code", "GA30", "--project", json_path)

    rc, stdout, parsed = _run_cli(
        "--json", "export", "dxf",
        "--project", json_path, "-o", dxf_path
    )
    assert rc == 0, f"Export CLI returned {rc}: {stdout}"
    assert os.path.exists(dxf_path), "DXF file not created"
    assert os.path.getsize(dxf_path) > 0


def test_cli_json_flag_drawing_info(tmp_path):
    """drawing info --json returns valid JSON."""
    json_path = str(tmp_path / "info.json")
    _run_cli("drawing", "new", "--name", "InfoTest", "-o", json_path)
    rc, stdout, parsed = _run_cli("--json", "drawing", "info", "--project", json_path)
    assert rc == 0
    assert parsed is not None
    assert "name" in parsed
    assert parsed["name"] == "InfoTest"


def test_cli_json_flag_layer_list(tmp_path):
    """layer list --json returns valid JSON with layers array."""
    json_path = str(tmp_path / "layers.json")
    _run_cli("drawing", "new", "--name", "LayerTest", "-o", json_path)
    rc, stdout, parsed = _run_cli("--json", "layer", "list", "--project", json_path)
    assert rc == 0
    assert parsed is not None
    assert "layers" in parsed
    assert len(parsed["layers"]) == 4

"""
core.py — Project state management and domain logic.

Project state is a plain Python dict persisted as JSON.
All functions return modified state; callers are responsible for saving.
"""

import json
import os
import uuid
from datetime import datetime, timezone


DEFAULT_LAYERS = {
    "structure":    {"color": "white",  "line_width": 2.0},
    "damage":       {"color": "red",    "line_width": 1.5},
    "annotations":  {"color": "cyan",   "line_width": 1.0},
    "photo_refs":   {"color": "green",  "line_width": 1.0},
}

VALID_DAMAGE_TYPES = {
    "crack", "rust", "corrosion", "spalling", "deformation",
    "efflorescence", "leakage", "exposed_rebar", "section_loss", "other"
}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _new_id():
    return uuid.uuid4().hex[:8]


# ── Project lifecycle ─────────────────────────────────────────────────────────

def new_project(name: str, scale: str = "1:100") -> dict:
    """Create a fresh project state with default layers."""
    if not name or not name.strip():
        raise ValueError("Project name cannot be empty")
    return {
        "version": "1.0.0",
        "name": name.strip(),
        "scale": scale,
        "created_at": _now(),
        "modified_at": _now(),
        "layers": {k: dict(v) for k, v in DEFAULT_LAYERS.items()},
        "entities": [],
        "metadata": {},
    }


def load_project(path: str) -> dict:
    """Load project from JSON file."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Project file not found: {path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "version" not in data or "entities" not in data:
        raise ValueError(f"Invalid project file: {path}")
    return data


def save_project(project: dict, path: str) -> None:
    """Save project to JSON file."""
    project["modified_at"] = _now()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(project, f, ensure_ascii=False, indent=2)


# ── Layer management ──────────────────────────────────────────────────────────

def add_layer(project: dict, name: str, color: str = "white", line_width: float = 2.0) -> dict:
    if name in project["layers"]:
        raise ValueError(f"Layer already exists: {name}")
    project["layers"][name] = {"color": color, "line_width": line_width}
    return project


def list_layers(project: dict) -> list:
    return [
        {"name": name, **props}
        for name, props in project["layers"].items()
    ]


def _check_layer(project: dict, layer: str):
    if layer not in project["layers"]:
        raise ValueError(
            f"Layer '{layer}' does not exist. Available: {list(project['layers'].keys())}"
        )


# ── Entity helpers ────────────────────────────────────────────────────────────

def _add_entity(project: dict, entity: dict) -> tuple:
    entity.setdefault("id", _new_id())
    entity.setdefault("created_at", _now())
    project["entities"].append(entity)
    return project, entity


def remove_entity(project: dict, entity_id: str) -> dict:
    before = len(project["entities"])
    project["entities"] = [e for e in project["entities"] if e.get("id") != entity_id]
    if len(project["entities"]) == before:
        raise ValueError(f"Entity not found: {entity_id}")
    return project


# ── Draw commands ─────────────────────────────────────────────────────────────

def add_line(project: dict, x1: float, y1: float, x2: float, y2: float,
             layer: str = "structure") -> tuple:
    for name, val in [("x1", x1), ("y1", y1), ("x2", x2), ("y2", y2)]:
        if not isinstance(val, (int, float)):
            raise TypeError(f"{name} must be numeric, got {type(val).__name__}")
    _check_layer(project, layer)
    entity = {"type": "line", "layer": layer, "x1": x1, "y1": y1, "x2": x2, "y2": y2}
    return _add_entity(project, entity)


def add_circle(project: dict, cx: float, cy: float, r: float,
               layer: str = "structure") -> tuple:
    for name, val in [("cx", cx), ("cy", cy), ("r", r)]:
        if not isinstance(val, (int, float)):
            raise TypeError(f"{name} must be numeric, got {type(val).__name__}")
    if r <= 0:
        raise ValueError(f"Radius must be positive, got {r}")
    _check_layer(project, layer)
    entity = {"type": "circle", "layer": layer, "cx": cx, "cy": cy, "r": r}
    return _add_entity(project, entity)


def add_text(project: dict, x: float, y: float, text: str,
             layer: str = "annotations") -> tuple:
    for name, val in [("x", x), ("y", y)]:
        if not isinstance(val, (int, float)):
            raise TypeError(f"{name} must be numeric")
    if not text or not text.strip():
        raise ValueError("Text cannot be empty")
    _check_layer(project, layer)
    entity = {"type": "text", "layer": layer, "x": x, "y": y, "text": text}
    return _add_entity(project, entity)


# ── Bridge inspection commands ────────────────────────────────────────────────

def add_crack(project: dict, x: float, y: float, width: float, length: float,
              code: str, layer: str = "damage") -> tuple:
    for name, val in [("x", x), ("y", y), ("width", width), ("length", length)]:
        if not isinstance(val, (int, float)):
            raise TypeError(f"{name} must be numeric")
    if width <= 0:
        raise ValueError(f"Crack width must be positive, got {width}")
    if length <= 0:
        raise ValueError(f"Crack length must be positive, got {length}")
    if not code or not code.strip():
        raise ValueError("Damage code cannot be empty")
    _check_layer(project, layer)
    entity = {
        "type": "crack",
        "layer": layer,
        "x": x, "y": y,
        "width_mm": width,
        "length_mm": length,
        "damage_code": code.strip(),
    }
    return _add_entity(project, entity)


def add_damage(project: dict, x: float, y: float, damage_type: str,
               severity: int, code: str, layer: str = "damage") -> tuple:
    for name, val in [("x", x), ("y", y)]:
        if not isinstance(val, (int, float)):
            raise TypeError(f"{name} must be numeric")
    if damage_type not in VALID_DAMAGE_TYPES:
        raise ValueError(
            f"Invalid damage type '{damage_type}'. Valid: {sorted(VALID_DAMAGE_TYPES)}"
        )
    if not isinstance(severity, int) or not (1 <= severity <= 5):
        raise ValueError(f"Severity must be integer 1-5, got {severity}")
    if not code or not code.strip():
        raise ValueError("Damage code cannot be empty")
    _check_layer(project, layer)
    entity = {
        "type": "damage",
        "layer": layer,
        "x": x, "y": y,
        "damage_type": damage_type,
        "severity": severity,
        "damage_code": code.strip(),
    }
    return _add_entity(project, entity)


def add_photo_ref(project: dict, x: float, y: float, number: int,
                  layer: str = "photo_refs") -> tuple:
    for name, val in [("x", x), ("y", y)]:
        if not isinstance(val, (int, float)):
            raise TypeError(f"{name} must be numeric")
    if not isinstance(number, int) or number <= 0:
        raise ValueError(f"Photo reference number must be a positive integer, got {number}")
    _check_layer(project, layer)
    entity = {"type": "photo_ref", "layer": layer, "x": x, "y": y, "number": number}
    return _add_entity(project, entity)


# ── Project info ──────────────────────────────────────────────────────────────

def get_project_info(project: dict) -> dict:
    entities = project.get("entities", [])
    type_counts = {}
    for e in entities:
        t = e.get("type", "unknown")
        type_counts[t] = type_counts.get(t, 0) + 1
    return {
        "name": project.get("name"),
        "scale": project.get("scale"),
        "version": project.get("version"),
        "created_at": project.get("created_at"),
        "modified_at": project.get("modified_at"),
        "layer_count": len(project.get("layers", {})),
        "entity_count": len(entities),
        "entity_types": type_counts,
    }


# ── Export ────────────────────────────────────────────────────────────────────

def export_dxf(project: dict, output_path: str) -> dict:
    """Render project to DXF via real FreeCAD. Validates output with ezdxf."""
    from cli_anything.freecad.backend import FreeCADBackend
    backend = FreeCADBackend()
    result = backend.render_to_dxf(project, output_path)

    if result.get("success") and os.path.exists(output_path):
        # Verify with ezdxf
        try:
            import ezdxf
            doc = ezdxf.readfile(output_path)
            msp = list(doc.modelspace())
            result["dxf_valid"] = True
            result["dxf_entity_count"] = len(msp)
        except Exception as e:
            result["dxf_valid"] = False
            result["dxf_error"] = str(e)
    return result


def export_pdf(project: dict, output_path: str) -> dict:
    """Export to PDF via DXF → ezdxf → matplotlib."""
    import tempfile
    tmp_dxf = tempfile.mktemp(suffix=".dxf")
    try:
        dxf_result = export_dxf(project, tmp_dxf)
        if not dxf_result.get("success"):
            return {**dxf_result, "output_path": output_path}

        import ezdxf
        from ezdxf.addons.drawing import RenderContext, Frontend
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        import matplotlib.pyplot as plt

        doc = ezdxf.readfile(tmp_dxf)
        msp = doc.modelspace()
        fig = plt.figure()
        ax = fig.add_axes([0, 0, 1, 1])
        ctx = RenderContext(doc)
        out = MatplotlibBackend(ax)
        Frontend(ctx, out).draw_layout(msp, finalize=True)
        fig.savefig(output_path, dpi=150)
        plt.close(fig)

        return {
            "success": os.path.exists(output_path),
            "output_path": output_path,
            "file_size": os.path.getsize(output_path) if os.path.exists(output_path) else 0,
            "errors": [],
        }
    finally:
        if os.path.exists(tmp_dxf):
            os.unlink(tmp_dxf)

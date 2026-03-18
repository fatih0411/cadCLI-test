"""
test_core.py — Unit tests for core.py (no FreeCAD dependency required).
Minimum 30 tests covering all state management, entity creation, and validation.
"""

import json
import os
import tempfile
import time

import pytest

from cli_anything.freecad import core


# ── new_project ───────────────────────────────────────────────────────────────

def test_new_project_creates_valid_state():
    p = core.new_project("TestBridge")
    assert p["name"] == "TestBridge"
    assert p["version"] == "1.0.0"
    assert isinstance(p["entities"], list)
    assert len(p["entities"]) == 0


def test_new_project_has_default_layers():
    p = core.new_project("Bridge")
    assert "structure" in p["layers"]
    assert "damage" in p["layers"]
    assert "annotations" in p["layers"]
    assert "photo_refs" in p["layers"]


def test_new_project_has_timestamps():
    p = core.new_project("Bridge")
    assert "created_at" in p
    assert "modified_at" in p
    assert p["created_at"]
    assert p["modified_at"]


def test_new_project_default_scale():
    p = core.new_project("Bridge")
    assert p["scale"] == "1:100"


def test_new_project_custom_scale():
    p = core.new_project("Bridge", scale="1:50")
    assert p["scale"] == "1:50"


def test_new_project_empty_name_raises():
    with pytest.raises(ValueError):
        core.new_project("")


def test_new_project_whitespace_name_raises():
    with pytest.raises(ValueError):
        core.new_project("   ")


def test_new_project_strips_name():
    p = core.new_project("  Bridge  ")
    assert p["name"] == "Bridge"


# ── add_line ──────────────────────────────────────────────────────────────────

def test_add_line_basic():
    p = core.new_project("Bridge")
    p, entity = core.add_line(p, 0, 0, 100, 0)
    assert entity["type"] == "line"
    assert entity["x1"] == 0
    assert entity["y1"] == 0
    assert entity["x2"] == 100
    assert entity["y2"] == 0


def test_add_line_appears_in_entities():
    p = core.new_project("Bridge")
    p, entity = core.add_line(p, 0, 0, 100, 0)
    assert len(p["entities"]) == 1
    assert p["entities"][0]["type"] == "line"


def test_add_line_assigns_uuid():
    p = core.new_project("Bridge")
    p, entity = core.add_line(p, 0, 0, 100, 0)
    assert "id" in entity
    assert len(entity["id"]) == 8


def test_add_line_to_specific_layer():
    p = core.new_project("Bridge")
    p, entity = core.add_line(p, 0, 0, 100, 0, layer="structure")
    assert entity["layer"] == "structure"


def test_add_line_invalid_layer_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError, match="does not exist"):
        core.add_line(p, 0, 0, 100, 0, layer="nonexistent")


def test_add_line_non_numeric_raises():
    p = core.new_project("Bridge")
    with pytest.raises(TypeError):
        core.add_line(p, "a", 0, 100, 0)


def test_add_multiple_lines():
    p = core.new_project("Bridge")
    p, _ = core.add_line(p, 0, 0, 100, 0)
    p, _ = core.add_line(p, 100, 0, 100, 100)
    assert len(p["entities"]) == 2


# ── add_circle ────────────────────────────────────────────────────────────────

def test_add_circle_basic():
    p = core.new_project("Bridge")
    p, entity = core.add_circle(p, 50, 50, 25)
    assert entity["type"] == "circle"
    assert entity["cx"] == 50
    assert entity["cy"] == 50
    assert entity["r"] == 25


def test_add_circle_negative_radius_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_circle(p, 0, 0, -10)


def test_add_circle_zero_radius_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_circle(p, 0, 0, 0)


# ── add_text ──────────────────────────────────────────────────────────────────

def test_add_text_basic():
    p = core.new_project("Bridge")
    p, entity = core.add_text(p, 10, 20, "Hello")
    assert entity["type"] == "text"
    assert entity["text"] == "Hello"
    assert entity["x"] == 10
    assert entity["y"] == 20


def test_add_text_unicode():
    p = core.new_project("Bridge")
    p, entity = core.add_text(p, 0, 0, "主桁")
    assert entity["text"] == "主桁"


def test_add_text_empty_string_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_text(p, 0, 0, "")


def test_add_text_whitespace_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_text(p, 0, 0, "   ")


# ── add_crack ─────────────────────────────────────────────────────────────────

def test_add_crack_basic():
    p = core.new_project("Bridge")
    p, entity = core.add_crack(p, 100, 200, 0.2, 850, "GA30")
    assert entity["type"] == "crack"
    assert entity["damage_code"] == "GA30"
    assert entity["width_mm"] == 0.2
    assert entity["length_mm"] == 850


def test_add_crack_has_damage_code():
    p = core.new_project("Bridge")
    p, entity = core.add_crack(p, 0, 0, 0.3, 500, "W21")
    assert entity["damage_code"] == "W21"


def test_add_crack_width_must_be_positive():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_crack(p, 0, 0, 0, 500, "GA30")


def test_add_crack_length_must_be_positive():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_crack(p, 0, 0, 0.2, 0, "GA30")


def test_add_crack_empty_code_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_crack(p, 0, 0, 0.2, 500, "")


# ── add_damage ────────────────────────────────────────────────────────────────

def test_add_damage_basic():
    p = core.new_project("Bridge")
    p, entity = core.add_damage(p, 100, 200, "rust", 3, "W21")
    assert entity["type"] == "damage"
    assert entity["damage_type"] == "rust"
    assert entity["severity"] == 3


def test_add_damage_severity_valid_range():
    p = core.new_project("Bridge")
    for sev in range(1, 6):
        p, entity = core.add_damage(p, 0, 0, "crack", sev, f"X{sev}")
        assert entity["severity"] == sev


def test_add_damage_invalid_severity_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_damage(p, 0, 0, "rust", 0, "W21")
    with pytest.raises(ValueError):
        core.add_damage(p, 0, 0, "rust", 6, "W21")


def test_add_damage_invalid_type_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError, match="Invalid damage type"):
        core.add_damage(p, 0, 0, "explosion", 3, "X01")


def test_add_damage_all_valid_types():
    p = core.new_project("Bridge")
    for dtype in ["crack", "rust", "corrosion", "spalling", "deformation",
                  "efflorescence", "leakage", "exposed_rebar", "section_loss", "other"]:
        p, _ = core.add_damage(p, 0, 0, dtype, 1, "CODE")
    assert len(p["entities"]) == 10


# ── add_photo_ref ─────────────────────────────────────────────────────────────

def test_add_photo_ref_basic():
    p = core.new_project("Bridge")
    p, entity = core.add_photo_ref(p, 100, 200, 15)
    assert entity["type"] == "photo_ref"
    assert entity["number"] == 15


def test_add_photo_ref_number_must_be_positive():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_photo_ref(p, 0, 0, 0)
    with pytest.raises(ValueError):
        core.add_photo_ref(p, 0, 0, -1)


# ── layer management ──────────────────────────────────────────────────────────

def test_add_layer():
    p = core.new_project("Bridge")
    p = core.add_layer(p, "custom", "blue", 1.5)
    assert "custom" in p["layers"]
    assert p["layers"]["custom"]["color"] == "blue"


def test_add_duplicate_layer_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.add_layer(p, "structure")


def test_list_layers():
    p = core.new_project("Bridge")
    layers = core.list_layers(p)
    names = [l["name"] for l in layers]
    assert "structure" in names
    assert "damage" in names
    assert len(layers) == 4


# ── remove_entity ─────────────────────────────────────────────────────────────

def test_remove_entity():
    p = core.new_project("Bridge")
    p, entity = core.add_line(p, 0, 0, 100, 0)
    eid = entity["id"]
    p = core.remove_entity(p, eid)
    assert len(p["entities"]) == 0


def test_remove_nonexistent_entity_raises():
    p = core.new_project("Bridge")
    with pytest.raises(ValueError):
        core.remove_entity(p, "nonexistent")


# ── serialization ─────────────────────────────────────────────────────────────

def test_save_load_roundtrip():
    p = core.new_project("烏山大橋")
    p, _ = core.add_line(p, 0, 0, 8000, 0)
    p, _ = core.add_crack(p, 1200, 50, 0.2, 850, "GA30")

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        core.save_project(p, path)
        loaded = core.load_project(path)
        assert loaded["name"] == "烏山大橋"
        assert len(loaded["entities"]) == 2
        assert loaded["entities"][0]["type"] == "line"
        assert loaded["entities"][1]["type"] == "crack"
    finally:
        os.unlink(path)


def test_load_nonexistent_file_raises():
    with pytest.raises(FileNotFoundError):
        core.load_project("/tmp/definitely_does_not_exist.json")


def test_save_updates_modified_at():
    p = core.new_project("Bridge")
    original_modified = p["modified_at"]
    time.sleep(0.01)
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        core.save_project(p, path)
        loaded = core.load_project(path)
        assert loaded["modified_at"] >= original_modified
    finally:
        os.unlink(path)


# ── get_project_info ──────────────────────────────────────────────────────────

def test_project_info_counts():
    p = core.new_project("Bridge")
    p, _ = core.add_line(p, 0, 0, 100, 0)
    p, _ = core.add_crack(p, 50, 0, 0.2, 300, "GA01")
    info = core.get_project_info(p)
    assert info["entity_count"] == 2
    assert info["entity_types"]["line"] == 1
    assert info["entity_types"]["crack"] == 1


def test_project_info_layer_count():
    p = core.new_project("Bridge")
    info = core.get_project_info(p)
    assert info["layer_count"] == 4


def test_project_info_name():
    p = core.new_project("MyBridge")
    info = core.get_project_info(p)
    assert info["name"] == "MyBridge"


# ── performance ───────────────────────────────────────────────────────────────

def test_large_project_performance():
    p = core.new_project("BigBridge")
    start = time.time()
    for i in range(1000):
        p, _ = core.add_line(p, i, 0, i + 1, 0)
    elapsed = time.time() - start
    assert elapsed < 2.0, f"Adding 1000 entities took {elapsed:.2f}s — too slow"
    assert len(p["entities"]) == 1000

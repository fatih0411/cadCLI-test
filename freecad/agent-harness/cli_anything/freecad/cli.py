"""
cli.py — Main Click CLI entry point for cli-anything-freecad.

Run with no arguments to enter REPL mode.
Use --json flag for machine-readable output.
"""

import json
import sys

import click

import cli_anything.freecad.core as core


def output_result(result: dict, json_mode: bool):
    """Print result as JSON or human-readable text."""
    if json_mode:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result.get("success") is False or "error" in result:
            msg = result.get("error") or result.get("errors") or "Unknown error"
            click.echo(click.style(f"Error: {msg}", fg="red"))
        else:
            for key, val in result.items():
                if key not in ("success",):
                    click.echo(f"  {key}: {val}")


def load_project_or_exit(project_path: str, json_mode: bool) -> dict:
    """Load project file; exit with error on failure."""
    try:
        return core.load_project(project_path)
    except Exception as e:
        output_result({"success": False, "error": str(e)}, json_mode)
        sys.exit(1)


def save_or_exit(project: dict, project_path: str, json_mode: bool):
    try:
        core.save_project(project, project_path)
    except Exception as e:
        output_result({"success": False, "error": f"Failed to save project: {e}"}, json_mode)
        sys.exit(1)


# ── Main group ────────────────────────────────────────────────────────────────

@click.group(invoke_without_command=True)
@click.option("--json", "json_output", is_flag=True, help="Output JSON for agent consumption")
@click.pass_context
def main(ctx, json_output):
    """cli-anything-freecad — FreeCAD CLI for AI agents and bridge inspection."""
    ctx.ensure_object(dict)
    ctx.obj["json_output"] = json_output

    if ctx.invoked_subcommand is None:
        # REPL mode
        from cli_anything.freecad.utils.repl_skin import FreeCADRepl
        FreeCADRepl().cmdloop()


# ── drawing group ─────────────────────────────────────────────────────────────

@main.group()
@click.pass_context
def drawing(ctx):
    """Manage drawing projects."""
    pass


@drawing.command("new")
@click.option("--name", required=True, help="Project name")
@click.option("--scale", default="1:100", help="Drawing scale (default 1:100)")
@click.option("-o", "--output", required=True, help="Output project JSON file")
@click.pass_context
def drawing_new(ctx, name, scale, output):
    """Create a new drawing project."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        project = core.new_project(name, scale)
        core.save_project(project, output)
        result = {"success": True, "name": name, "output": output, "scale": scale}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


@drawing.command("info")
@click.option("--project", required=True, help="Project JSON file")
@click.pass_context
def drawing_info(ctx, project):
    """Show project information."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        result = {"success": True, **core.get_project_info(p)}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


# ── layer group ───────────────────────────────────────────────────────────────

@main.group()
@click.pass_context
def layer(ctx):
    """Manage drawing layers."""
    pass


@layer.command("list")
@click.option("--project", required=True, help="Project JSON file")
@click.pass_context
def layer_list(ctx, project):
    """List all layers in the project."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        layers = core.list_layers(p)
        result = {"success": True, "layers": layers, "count": len(layers)}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


@layer.command("add")
@click.option("--project", required=True, help="Project JSON file")
@click.option("--name", required=True, help="Layer name")
@click.option("--color", default="white", help="Layer color")
@click.option("--line-width", default=2.0, type=float, help="Line width")
@click.pass_context
def layer_add(ctx, project, name, color, line_width):
    """Add a new layer."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        p = core.add_layer(p, name, color, line_width)
        save_or_exit(p, project, json_mode)
        result = {"success": True, "layer": name, "color": color, "line_width": line_width}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


# ── draw group ────────────────────────────────────────────────────────────────

@main.group()
@click.pass_context
def draw(ctx):
    """Add drawing entities."""
    pass


@draw.command("line")
@click.option("--x1", required=True, type=float)
@click.option("--y1", required=True, type=float)
@click.option("--x2", required=True, type=float)
@click.option("--y2", required=True, type=float)
@click.option("--layer", default="structure", help="Target layer")
@click.option("--project", required=True, help="Project JSON file")
@click.pass_context
def draw_line(ctx, x1, y1, x2, y2, layer, project):
    """Add a line entity."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        p, entity = core.add_line(p, x1, y1, x2, y2, layer)
        save_or_exit(p, project, json_mode)
        result = {"success": True, "entity_id": entity["id"], "type": "line",
                  "x1": x1, "y1": y1, "x2": x2, "y2": y2, "layer": layer}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


@draw.command("circle")
@click.option("--cx", required=True, type=float)
@click.option("--cy", required=True, type=float)
@click.option("-r", "--r", required=True, type=float)
@click.option("--layer", default="structure")
@click.option("--project", required=True)
@click.pass_context
def draw_circle(ctx, cx, cy, r, layer, project):
    """Add a circle entity."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        p, entity = core.add_circle(p, cx, cy, r, layer)
        save_or_exit(p, project, json_mode)
        result = {"success": True, "entity_id": entity["id"], "type": "circle",
                  "cx": cx, "cy": cy, "r": r, "layer": layer}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


@draw.command("text")
@click.option("--x", required=True, type=float)
@click.option("--y", required=True, type=float)
@click.option("--text", required=True)
@click.option("--layer", default="annotations")
@click.option("--project", required=True)
@click.pass_context
def draw_text(ctx, x, y, text, layer, project):
    """Add a text entity."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        p, entity = core.add_text(p, x, y, text, layer)
        save_or_exit(p, project, json_mode)
        result = {"success": True, "entity_id": entity["id"], "type": "text",
                  "x": x, "y": y, "text": text, "layer": layer}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


# ── inspect group ─────────────────────────────────────────────────────────────

@main.group()
@click.pass_context
def inspect(ctx):
    """Bridge inspection commands."""
    pass


@inspect.command("add-crack")
@click.option("--x", required=True, type=float)
@click.option("--y", required=True, type=float)
@click.option("--width", required=True, type=float, help="Crack width in mm")
@click.option("--length", required=True, type=float, help="Crack length in mm")
@click.option("--code", required=True, help="Damage code (e.g. GA30)")
@click.option("--layer", default="damage")
@click.option("--project", required=True)
@click.pass_context
def inspect_add_crack(ctx, x, y, width, length, code, layer, project):
    """Add a crack annotation."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        p, entity = core.add_crack(p, x, y, width, length, code, layer)
        save_or_exit(p, project, json_mode)
        result = {"success": True, "entity_id": entity["id"], "type": "crack",
                  "x": x, "y": y, "width_mm": width, "length_mm": length,
                  "damage_code": code, "layer": layer}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


@inspect.command("add-photo-ref")
@click.option("--x", required=True, type=float)
@click.option("--y", required=True, type=float)
@click.option("--number", required=True, type=int)
@click.option("--layer", default="photo_refs")
@click.option("--project", required=True)
@click.pass_context
def inspect_add_photo_ref(ctx, x, y, number, layer, project):
    """Add a photo reference marker."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        p, entity = core.add_photo_ref(p, x, y, number, layer)
        save_or_exit(p, project, json_mode)
        result = {"success": True, "entity_id": entity["id"], "type": "photo_ref",
                  "x": x, "y": y, "number": number, "layer": layer}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


@inspect.command("add-damage")
@click.option("--x", required=True, type=float)
@click.option("--y", required=True, type=float)
@click.option("--type", "damage_type", required=True,
              help="Damage type (crack, rust, corrosion, spalling, ...)")
@click.option("--severity", required=True, type=int, help="Severity 1-5")
@click.option("--code", required=True, help="Damage code (e.g. W21)")
@click.option("--layer", default="damage")
@click.option("--project", required=True)
@click.pass_context
def inspect_add_damage(ctx, x, y, damage_type, severity, code, layer, project):
    """Add a generic damage marker."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        p, entity = core.add_damage(p, x, y, damage_type, severity, code, layer)
        save_or_exit(p, project, json_mode)
        result = {"success": True, "entity_id": entity["id"], "type": "damage",
                  "x": x, "y": y, "damage_type": damage_type,
                  "severity": severity, "code": code, "layer": layer}
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


# ── export group ──────────────────────────────────────────────────────────────

@main.group()
@click.pass_context
def export(ctx):
    """Export project to CAD formats."""
    pass


@export.command("dxf")
@click.option("--project", required=True)
@click.option("-o", "--output", required=True, help="Output .dxf file")
@click.pass_context
def export_dxf(ctx, project, output):
    """Export project to DXF format (uses real FreeCAD)."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        if not json_mode:
            click.echo(f"Exporting to DXF: {output} (this may take a few seconds)...")
        result = core.export_dxf(p, output)
        result["success"] = result.get("success", False)
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


@export.command("pdf")
@click.option("--project", required=True)
@click.option("-o", "--output", required=True, help="Output .pdf file")
@click.pass_context
def export_pdf(ctx, project, output):
    """Export project to PDF format."""
    json_mode = ctx.obj.get("json_output", False)
    try:
        p = load_project_or_exit(project, json_mode)
        if not json_mode:
            click.echo(f"Exporting to PDF: {output}...")
        result = core.export_pdf(p, output)
    except Exception as e:
        result = {"success": False, "error": str(e)}
    output_result(result, json_mode)


if __name__ == "__main__":
    main()

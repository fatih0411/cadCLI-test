"""
repl_skin.py — Interactive REPL for cli-anything-freecad.

Run when the CLI is invoked with no arguments.
Prompts: freecad> / freecad[name]> / freecad[name]*>
"""

import cmd
import os
import readline
import shlex
import sys


BANNER = """
╔══════════════════════════════════════════════════════════╗
║          cli-anything-freecad  —  FreeCAD CLI           ║
║     Bridge Inspection & DXF Generation for AI Agents    ║
╚══════════════════════════════════════════════════════════╝
Type 'help' for commands, 'quit' to exit.
"""

HISTORY_FILE = os.path.expanduser("~/.freecad_cli_history")


class FreeCADRepl(cmd.Cmd):
    intro = BANNER
    prompt = "freecad> "

    def __init__(self):
        super().__init__()
        self._active_project_path = None
        self._active_project_name = None
        self._dirty = False
        self._load_history()

    # ── Prompt management ─────────────────────────────────────────────────────

    def _update_prompt(self):
        if self._active_project_name:
            dirty = "*" if self._dirty else ""
            self.prompt = f"freecad[{self._active_project_name}]{dirty}> "
        else:
            self.prompt = "freecad> "

    # ── History ───────────────────────────────────────────────────────────────

    def _load_history(self):
        try:
            if os.path.exists(HISTORY_FILE):
                readline.read_history_file(HISTORY_FILE)
            readline.set_history_length(500)
        except Exception:
            pass

    def _save_history(self):
        try:
            readline.write_history_file(HISTORY_FILE)
        except Exception:
            pass

    # ── Command dispatch ──────────────────────────────────────────────────────

    def _dispatch(self, args: list):
        """Dispatch parsed args to the Click CLI."""
        from cli_anything.freecad.cli import main as cli_main

        # Auto-inject --project if we have an active project and args don't include one
        if (
            self._active_project_path
            and "--project" not in args
            and len(args) >= 2
            and args[0] in ("draw", "inspect", "layer", "export", "drawing")
        ):
            # Find a safe position to insert (after the subcommand)
            args = args[:2] + ["--project", self._active_project_path] + args[2:]

        try:
            result = cli_main.main(args=args, standalone_mode=False, obj={})
            if result is not None:
                pass
        except SystemExit:
            pass
        except Exception as e:
            print(f"Error: {e}")

        # Track active project after 'drawing new' or context changes
        self._refresh_project_context(args)

    def _refresh_project_context(self, args: list):
        """After a command, update active project tracking."""
        if not args:
            return

        group = args[0] if args else ""
        sub = args[1] if len(args) > 1 else ""

        # Pick up -o / --output after 'drawing new'
        if group == "drawing" and sub == "new":
            for i, arg in enumerate(args):
                if arg in ("-o", "--output") and i + 1 < len(args):
                    path = args[i + 1]
                    self._active_project_path = path
                    self._active_project_name = os.path.splitext(os.path.basename(path))[0]
                    self._dirty = False
                    self._update_prompt()
                    break

        # Mark dirty on mutation commands
        if group in ("draw", "inspect", "layer") and sub:
            self._dirty = True
            self._update_prompt()

        # Clear dirty after export
        if group == "export":
            self._dirty = False
            self._update_prompt()

    # ── cmd.Cmd overrides ─────────────────────────────────────────────────────

    def default(self, line: str):
        """Handle any input line by dispatching to Click."""
        line = line.strip()
        if not line:
            return
        try:
            args = shlex.split(line)
        except ValueError as e:
            print(f"Parse error: {e}")
            return
        self._dispatch(args)

    def emptyline(self):
        pass

    def do_quit(self, _):
        """Exit the REPL."""
        print("Goodbye.")
        self._save_history()
        return True

    def do_exit(self, arg):
        """Exit the REPL."""
        return self.do_quit(arg)

    def do_EOF(self, arg):
        print()
        return self.do_quit(arg)

    def do_help(self, arg):
        """Show available commands."""
        if arg:
            super().do_help(arg)
            return
        print("""
Available commands:
  drawing new --name NAME -o FILE     Create a new project
  drawing info --project FILE         Show project info

  layer list --project FILE           List layers
  layer add --name NAME --project F   Add a layer

  draw line --x1 X --y1 Y --x2 X --y2 Y [--layer L] --project F
  draw circle --cx X --cy Y -r R [--layer L] --project F
  draw text --x X --y Y --text T [--layer L] --project F

  inspect add-crack --x X --y Y --width W --length L --code C --project F
  inspect add-photo-ref --x X --y Y --number N --project F
  inspect add-damage --x X --y Y --type T --severity S --code C --project F

  export dxf -o FILE.dxf --project F
  export pdf -o FILE.pdf --project F

  help      Show this help
  quit      Exit

When a project is active (freecad[name]>) --project is added automatically.
""")

    def do_use(self, arg):
        """Set the active project: use PATH/TO/project.json"""
        path = arg.strip()
        if not path:
            print("Usage: use <project.json>")
            return
        if not os.path.exists(path):
            print(f"File not found: {path}")
            return
        self._active_project_path = path
        self._active_project_name = os.path.splitext(os.path.basename(path))[0]
        self._dirty = False
        self._update_prompt()
        print(f"Active project: {path}")

    def postcmd(self, stop, line):
        return stop

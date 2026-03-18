# Tests

## Running tests

```bash
cd ~/Documents/cadCLI-test/freecad/agent-harness

# Unit tests only (no FreeCAD required)
python3 -m pytest cli_anything/freecad/tests/test_core.py -v

# End-to-end tests (requires FreeCAD)
python3 -m pytest cli_anything/freecad/tests/test_e2e.py -v

# All tests
python3 -m pytest cli_anything/freecad/tests/ -v --tb=short
```

## Test structure

- `test_core.py` — 30+ unit tests for state management (pure Python, no FreeCAD)
- `test_e2e.py` — 20+ end-to-end tests using real FreeCAD and CLI subprocess

## Requirements

- E2E tests MUST FAIL (not skip) if FreeCAD is not installed at `/Applications/FreeCAD.app`
- Unit tests have no external dependencies beyond Python stdlib

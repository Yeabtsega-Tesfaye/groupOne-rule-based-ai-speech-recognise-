"""Verify extracted mr_white package has no print(), input(), or colorama calls."""

import ast
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent.parent / "mr_white"


def test_package_has_no_terminal_io_or_colorama():
    for py_file in sorted(PACKAGE_DIR.glob("*.py")):
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name != "colorama", f"colorama imported in {py_file.name}"
            elif isinstance(node, ast.ImportFrom):
                assert node.module != "colorama", f"colorama imported in {py_file.name}"
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in {"print", "input"}, (
                    f"{node.func.id}() found in {py_file.name}:{node.lineno}"
                )

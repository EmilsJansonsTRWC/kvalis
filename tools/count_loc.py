"""Skaita programmkoda apjomu: loģiskās rindas (instrukcijas) bez komentāriem,
tukšām rindām un dokumentācijas virknēm. Atsevišķi: ražošanas kods un testi."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".venv", "__pycache__", ".git", "migrations", ".pytest_cache", "tools"}


def is_docstring(node) -> bool:
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def logical_lines(source: str) -> int:
    tree = ast.parse(source)
    return sum(
        1 for n in ast.walk(tree) if isinstance(n, ast.stmt) and not is_docstring(n)
    )


def physical_lines(source: str) -> int:
    return sum(
        1 for line in source.splitlines() if line.strip() and not line.strip().startswith("#")
    )


def main() -> None:
    rows = []
    for path in sorted(ROOT.rglob("*.py")):
        if SKIP_DIRS & set(path.relative_to(ROOT).parts):
            continue
        source = path.read_text(encoding="utf-8")
        kind = "tests" if path.name.startswith("test_") or path.name == "conftest.py" else "kods"
        rows.append((kind, path.relative_to(ROOT), logical_lines(source), physical_lines(source)))

    totals = {"kods": [0, 0], "tests": [0, 0]}
    for kind, path, logical, physical in rows:
        print(f"{kind:6} {logical:5} {physical:5}  {path}")
        totals[kind][0] += logical
        totals[kind][1] += physical

    html = sum(
        len([l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()])
        for p in (ROOT / "templates").rglob("*.html")
    )
    print()
    for kind, (logical, physical) in totals.items():
        print(f"KOPĀ {kind}: {logical} loģiskās rindas, {physical} fiziskās rindas")
    print(f"HTML veidnes: {html} neturšās rindas")


if __name__ == "__main__":
    main()
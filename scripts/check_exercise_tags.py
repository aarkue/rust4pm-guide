"""Checks that exactly the exercise cells with a `...` placeholder carry the `raises-exception` tag.

The tag lets an unfinished exercise fail while the notebook keeps running. Any other cell that
raises still fails `nbconvert --execute`, e.g., the solution cells.
"""
import json
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(r"(?<![\w.])\.\.\.(?![\w.])")
problems = []
for path in sorted(Path(__file__).resolve().parent.parent.glob("notebooks/*.ipynb")):
    for index, cell in enumerate(json.loads(path.read_text())["cells"]):
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"])
        exercise = source.startswith("# Your turn") and bool(PLACEHOLDER.search(source))
        tagged = "raises-exception" in cell.get("metadata", {}).get("tags", [])
        if exercise != tagged:
            problems.append(f"{path.name}, cell {index}: " + ("exercise without the tag" if exercise else "tag on a cell that is no exercise"))
for problem in problems:
    print(problem)
sys.exit(1 if problems else 0)

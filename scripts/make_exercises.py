"""Generates the exercise notebooks in `exercises/` from the notebooks in `notebooks/`.

The exercise notebooks have no solution cells, no answers to exercises, no stored outputs, and no Colab
badge or form cells, so they work in a local Jupyter or VS Code. During a live training, they
connect to an nbpulse server (github.com/aarkue/nbpulse): a setup cell after the setup of the
chapter, and an answer check after each exercise. Outside a training, these cells do nothing.
`--check` fails if any of the notebooks differ from what this script generates.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE_URL = "https://r4pm-live.vercel.app"
LIVE_SESSION = "nhr26"
SOURCE_URL = "https://raw.githubusercontent.com/aarkue/rust4pm-guide/main/exercises"

BADGE = re.compile(r"^\[!\[Open in Colab\].*\n\n", re.MULTILINE)
SOLUTION_HINT = re.compile(r" *(If you get stuck, )?[Tt]he hidden cell below it has a solution\.\n?")
FORM_TITLE = re.compile(r"^#@title .*\n")
EXERCISE = re.compile(r"^### Exercise (\d+)")

LIVE_INTRO = """## Live session

During a live training, the next cell connects the notebook to the session: after each cell, it
sends which cell ran and whether it failed, but no code and no output. The trainer sees the progress
of the group, and you can check your answers, answer polls and ask questions. Outside a training,
or with `LIVE = False`, it does nothing."""

LIVE_SETUP = '''LIVE = True
NAME = ""  # optional, e.g., "Ada"; without a name, you get a random nickname

active = False
try:
    assert LIVE
    import importlib, json, sys, tempfile, urllib.request
    LIVE_URL, LIVE_SESSION = "{url}", "{session}"
    with urllib.request.urlopen(f"{{LIVE_URL}}/api/active?sid={{LIVE_SESSION}}", timeout=5) as r:
        active = json.load(r)["active"]
    assert active
    with urllib.request.urlopen(f"{{LIVE_URL}}/nbpulse.py", timeout=5) as r:
        open(f"{{tempfile.gettempdir()}}/nbpulse.py", "wb").write(r.read())
    sys.path.insert(0, tempfile.gettempdir())
    import nbpulse
    importlib.reload(nbpulse)
    live = nbpulse.Live(LIVE_URL, LIVE_SESSION, "{notebook}", name=NAME, source="{source}")
except Exception as error:
    if active:
        print("The live session is not reachable, the notebook works as usual:", error)
    live = type("Off", (), {{"__getattr__": lambda self, name: lambda *args, **kwargs: None}})()'''


def code_cell(cell_id, source):
    return {"cell_type": "code", "execution_count": None, "id": cell_id, "metadata": {}, "outputs": [],
            "source": source.splitlines(keepends=True)}


def markdown_cell(cell_id, source):
    return {"cell_type": "markdown", "id": cell_id, "metadata": {}, "source": source.splitlines(keepends=True)}


def strip(notebook):
    """Removes solutions and the answers of exercises. Answers of questions outside an exercise stay,
    as there is nothing to check for them."""
    cells = []
    in_exercise = False
    for cell in notebook["cells"]:
        source = "".join(cell["source"])
        if cell["cell_type"] == "markdown" and source.startswith("#"):
            in_exercise = bool(EXERCISE.match(source))
        if cell["cell_type"] == "code" and source.startswith("#@title Solution"):
            continue
        if cell["cell_type"] == "markdown" and source.startswith("<details>") and in_exercise:
            continue
        if cell["cell_type"] == "markdown":
            source = SOLUTION_HINT.sub("\n", BADGE.sub("", source)).replace("\n\n\n", "\n\n").rstrip("\n")
        else:
            source = FORM_TITLE.sub("", source)
            cell["outputs"] = []
            cell["execution_count"] = None
            cell["metadata"].pop("cellView", None)
            cell["metadata"].pop("jupyter", None)
        cell["source"] = source.splitlines(keepends=True)
        cells.append(cell)
    return cells


def add_live_cells(cells, name):
    """Adds the live setup after the setup cell, and an answer check at the end of each exercise.

    An exercise ends before the first cell that is neither its code cell nor its question.
    """
    out = []
    pending = None

    def close():
        nonlocal pending
        if pending is not None:
            out.append(code_cell(f"live-exercise-{pending}", f"live.exercise({pending})"))
            pending = None

    for cell in cells:
        source = "".join(cell["source"])
        heading = EXERCISE.match(source) if cell["cell_type"] == "markdown" else None
        part_of_exercise = (cell["cell_type"] == "code" and source.startswith("# Your")) or source.startswith("**Question.**")
        if pending is not None and (heading or not part_of_exercise):
            close()
        out.append(cell)
        if heading:
            pending = int(heading.group(1))
        if cell["cell_type"] == "code" and "DATA_DIR =" in source and not any(c["id"] == "live-setup" for c in out):
            out.append(markdown_cell("live-intro", LIVE_INTRO))
            out.append(code_cell("live-setup", LIVE_SETUP.format(url=LIVE_URL, session=LIVE_SESSION, notebook=name, source=f"{SOURCE_URL}/{name}.ipynb")))
    close()
    return out


def convert(path):
    notebook = json.loads(path.read_text())
    notebook["cells"] = add_live_cells(strip(notebook), path.stem)
    notebook["metadata"] = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
    }
    return notebook


def dump(data):
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def main():
    check = "--check" in sys.argv
    outputs = {}
    for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        outputs[ROOT / "exercises" / path.name] = dump(convert(path))
    stale = []
    for target, text in outputs.items():
        if check:
            if not target.exists() or target.read_text() != text:
                stale.append(str(target.relative_to(ROOT)))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
    if stale:
        print("Out of date, run python scripts/make_exercises.py:", ", ".join(stale))
        sys.exit(1)


main()

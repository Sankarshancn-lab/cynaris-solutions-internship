"""Execute the task notebook using the current Python environment."""

from pathlib import Path

import nbformat
from nbclient import NotebookClient

WEEK = Path(__file__).resolve().parents[1]
NOTEBOOK = WEEK / "notebooks/02_advanced_visualizations.ipynb"

if __name__ == "__main__":
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    NotebookClient(
        notebook, timeout=300, resources={"metadata": {"path": str(WEEK)}}
    ).execute()
    nbformat.write(notebook, NOTEBOOK)
    print(f"Executed: {NOTEBOOK.name}")

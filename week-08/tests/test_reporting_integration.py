from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_integrated_reporting_ui():
    app = Path(__file__).resolve().parents[1] / "app" / "app.py"
    at = AppTest.from_file(str(app), default_timeout=30).run()
    assert not at.exception
    workspace = next(widget for widget in at.sidebar.radio if widget.label == "Workspace")
    workspace.set_value("Executive Reports").run()
    assert not at.exception
    next(widget for widget in at.button if widget.label == "Generate local summary").click().run()
    assert not at.exception
    assert any("Executive summary" in widget.value and "Deterministic local" in widget.value
               for widget in at.markdown)

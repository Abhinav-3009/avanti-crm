"""The Tasks page has its own + Task button (FR call, 21 Dec 2026): it was only in the rail."""
import pathlib
import re

HTML = (pathlib.Path(__file__).parent.parent / "apps_script" / "Preview.html").read_text()


def _tasks_cfg():
    i = HTML.index("title:'Tasks',")
    return HTML[HTML.rindex("_renderListView({", 0, i):i + 400]


def test_tasks_list_view_has_an_add_button_that_keeps_your_place():
    cfg = _tasks_cfg()
    m = re.search(r"addButton:\{label:'([^']+)',table:'([^']+)',onclick:\"([^\"]+)\"\}", cfg)
    assert m, "the Tasks list view has no addButton"
    assert m.group(1) == "+ Task" and m.group(2) == "Tasks"
    assert "openForm('Tasks'" in m.group(3) and "_routeKeep()" in m.group(3), "saves must not jump to the top"


def test_the_list_engine_uses_the_buttons_own_onclick():
    assert "cfg.addButton.onclick?aesc(cfg.addButton.onclick)" in HTML

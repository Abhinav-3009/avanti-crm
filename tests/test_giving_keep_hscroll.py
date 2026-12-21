"""An edit on the Giving sheet keeps each lane's sideways scroll (FR call, 21 Dec 2026).

The sheets are wider than the screen. _shRedraw redrew the view and put back only window.scrollY,
so every save snapped the sheet back to its first column.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

SHEET = Path(__file__).resolve().parent.parent / "apps_script" / "modules" / "giving_sheet.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

# Two lanes, each a table inside its own scroller. _dashView builds fresh scrollers (scrollLeft 0),
# as the real redraw does.
_FAKE = """
var window={scrollY:300,_dashData:{},scrollTo:function(x,y){window.scrolledTo=[x,y];}};
var TABLES=[];
function build(){TABLES=['committed','pipeline'].map(function(l){
  var w={scrollLeft:0};return {parentNode:w,getAttribute:function(a){return a==='data-lane'?l:null;}};});}
var document={querySelectorAll:function(s){return s==='table.gsheet'?TABLES:[];},head:null};
function _dashView(){build();}
"""


def _node(js: str) -> dict:
    src = _FAKE + "\n" + SHEET.read_text() + "\n" + js
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(src)
    r = subprocess.run(["node", f.name], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_redraw_puts_back_each_lanes_sideways_scroll_and_the_page_scroll():
    got = _node("""
      build(); TABLES[0].parentNode.scrollLeft=640; TABLES[1].parentNode.scrollLeft=0;
      var before=TABLES[0].parentNode;
      _shRedraw();
      console.log(JSON.stringify({fresh:TABLES[0].parentNode!==before,
        x:TABLES.map(function(t){return t.parentNode.scrollLeft;}), y:window.scrolledTo}));
    """)
    assert got["fresh"], "the fake must rebuild the scrollers, like the real redraw"
    assert got["x"] == [640, 0]
    assert got["y"] == [0, 300]


def test_redraw_with_no_sheet_on_screen_is_harmless():
    got = _node("""
      TABLES=[]; _dashView=function(){TABLES=[];}; _shRedraw();
      console.log(JSON.stringify({y:window.scrolledTo}));
    """)
    assert got["y"] == [0, 300]

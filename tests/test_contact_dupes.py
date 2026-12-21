"""The contact page names a contact's possible twins (FR call, 21 Dec 2026).

contact_dupes.for_contact asks getDuplicateContacts (same email, or same normalised name; dismissed
pairs left out), so the contact page and the Duplicates page never disagree. The Duplicates page
is now a rail row for editors.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import tempfile

import pytest

import contact_dupes

ROOT = pathlib.Path(__file__).parent.parent


def _contact(webdb, cid, name, email="", account="", archived=""):
    webdb.insert("contacts", {"contact_id": cid, "full_name": name, "primary_email": email, "account": account,
                              "archived": archived, "created_by": "t", "created_at": webdb.now_iso()})


def test_twins_by_email_and_by_name_but_not_strangers_or_archived(crm_full):
    import webdb
    _contact(webdb, "C-A1", "Asha Example", "asha@example.org", "Acme Trust")
    _contact(webdb, "C-A2", "Asha  example", "", "Example Foundation")          # same name
    _contact(webdb, "C-A3", "A. Example", "ASHA@example.org")                 # same email
    _contact(webdb, "C-A4", "Asha Example", "", "", archived="1")              # archived: never
    _contact(webdb, "C-R1", "Ravi Test", "ravi@example.com")
    got = {d["contact_id"]: d for d in contact_dupes.for_contact("C-A1")}
    assert set(got) == {"C-A2", "C-A3"}
    assert got["C-A3"]["signal"] == "email" and got["C-A2"]["signal"] == "name"
    assert got["C-A2"]["account"] == "Example Foundation"
    assert contact_dupes.for_contact("C-R1") == []


def test_a_dismissed_pair_is_not_shown(crm_full, monkeypatch):
    import webdb
    _contact(webdb, "C-A1", "Asha Example", "asha@example.org")
    _contact(webdb, "C-A2", "Asha Example", "asha@example.org")
    monkeypatch.setattr(webdb, "merge_ignore_keys", lambda ns: {webdb.dup_key("contact", ("C-A1", "C-A2"))})
    assert contact_dupes.for_contact("C-A1") == []


def test_contact_payload_carries_them(crm_full):
    import server
    import webdb
    from tests.conftest import USER
    _contact(webdb, "C-A1", "Asha Example", "asha@example.org")
    _contact(webdb, "C-A2", "Asha Example", "")
    assert [d["contact_id"] for d in server.getContactFull(USER, "C-A1")["dups"]] == ["C-A2"]


def test_duplicates_is_a_rail_row_for_editors():
    html = (ROOT / "apps_script" / "Preview.html").read_text()
    row = next(ln for ln in html.splitlines() if "key:'dups'" in ln and "label:'Duplicates'" in ln)
    assert "hideInRail" not in row and "editor:true" in row
    assert "(n.editor && !_canEdit())" in html


node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _js(body: str, edit=True) -> str:
    src = ("function esc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;');}"
           f"function _canEdit(){{return {str(edit).lower()};}}\n"
           + (ROOT / "apps_script" / "modules" / "contact_dupes.js").read_text() + "\n" + body)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(src)
    r = subprocess.run(["node", f.name], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@node
def test_the_line_names_each_twin_and_why_and_offers_review_to_editors():
    p = {"dups": [{"contact_id": "C-A2", "full_name": "Asha Example", "account": "Acme Trust", "signal": "name"},
                  {"contact_id": "C-A3", "full_name": "A. Example", "account": "", "signal": "email"}]}
    h = _js(f"console.log(JSON.stringify(_cdupLine({json.dumps(p)})))")
    assert h.startswith('<div') and "Possible duplicate:" in h
    assert "go('contact','C-A2')" in h and "(same name · Acme Trust)" in h and "(same email)" in h
    assert "Review and merge" in h and "_dupTab='contact'" in h
    viewer = _js(f"console.log(JSON.stringify(_cdupLine({json.dumps(p)})))", edit=False)
    assert "Review and merge" not in viewer
    assert _js("console.log(JSON.stringify(_cdupLine({dups:[]})))") == ""

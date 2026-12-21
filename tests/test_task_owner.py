"""No task without an owner (FR call, 21 Dec 2026).

task_owner is the one rule: the caller's pick, else the account's FR POC, else the org default
(`default_fr_poc`, a team_id in org config — never a name in code; this repo is public).
"""
from __future__ import annotations

import org_config
import task_owner

from tests.conftest import USER  # noqa: E402


def _team(webdb):
    """The fixture's team rows predate the team_id migration; run it so they carry ids."""
    webdb._migrate_team_ids()
    return {t["initials"]: t["team_id"] for t in webdb.rows("team") if t.get("team_id")}


def _accounts(webdb, ids):
    now = webdb.now_iso()
    webdb.insert("accounts", {"account_id": "ACC-ACME", "account_name": "Acme Trust", "fr_poc": ids["RV"],
                              "type": "Foundation", "created_by": "t", "created_at": now})
    webdb.insert("accounts", {"account_id": "ACC-EXF", "account_name": "Example Foundation", "fr_poc": "",
                              "type": "Foundation", "created_by": "t", "created_at": now})


def test_resolve_takes_the_first_named_owner_then_the_default(crm_full):
    import webdb
    ids = _team(webdb)
    with org_config.override(default_fr_poc=ids["AS"]):
        assert task_owner.resolve("", None, ids["RV"]) == ids["RV"]
        assert task_owner.resolve("", "  ") == ids["AS"]
        assert task_owner.resolve("", initials=True) == "AS", "reconcile keys owners by initials"
    assert task_owner.resolve("", "") == "", "no default configured: blank, as before"


def test_a_stale_default_is_ignored_and_logged(crm_full, caplog):
    with org_config.override(default_fr_poc="TM-GONE"):
        assert task_owner.resolve("") == ""
    assert "not an active team member" in caplog.text


def test_a_new_task_takes_its_accounts_poc_then_the_default(crm_full):
    import server
    import webdb
    ids = _team(webdb)
    _accounts(webdb, ids)
    with org_config.override(default_fr_poc=ids["AS"]):
        a = server.saveRecord(USER, {"table": "Tasks", "values": {"title": "Send report", "account": "Acme Trust"}})
        b = server.saveRecord(USER, {"table": "Tasks", "values": {"title": "Call back", "account": "Example Foundation"}})
        c = server.saveRecord(USER, {"table": "Tasks", "values": {"title": "Mine", "account": "Example Foundation",
                                                                  "assignee": ids["RV"]}})
    got = {r["task_id"]: r for r in webdb.rows("tasks")}
    assert got[a["id"]]["assignee"] == ids["RV"], "the account's FR POC"
    assert got[b["id"]]["assignee"] == ids["AS"], "no FR POC on the account: the org default"
    assert got[c["id"]]["assignee"] == ids["RV"], "a picked owner always wins"
    assert got[a["id"]]["status"] == "Open"
    assert webdb.one("accounts", "account_id", "ACC-EXF")["fr_poc"] == "", "the default never writes the account"


def test_grant_tasks_use_ops_poc_then_account_poc_then_default(crm_full):
    import server
    import webdb
    ids = _team(webdb)
    _accounts(webdb, ids)
    now = webdb.now_iso()
    for gid, acct, ops in (("G-1", "Acme Trust", ""), ("G-2", "Example Foundation", ""), ("G-3", "Example Foundation", ids["RV"])):
        webdb.insert("grants", {"grant_id": gid, "grant_name": gid, "account": acct, "ops_poc": ops,
                                "created_by": "t", "created_at": now})
    with org_config.override(default_fr_poc=ids["AS"]):
        assert server._grant_owner("G-1") == ids["RV"]
        assert server._grant_owner("G-2") == ids["AS"]
        assert server._grant_owner("G-3") == ids["RV"]


def test_ai_raised_tasks_keep_their_order_and_only_then_take_the_default(crm_full):
    """_effective_owner: transfer > account FR POC > the inbox the email reached > owner stored at
    reconcile > the org default. The inbox still beats the default, as the Learn page says."""
    import server
    import webdb
    ids = _team(webdb)
    sm = {"rv-inbox": ids["RV"]}
    with org_config.override(default_fr_poc=ids["AS"]):
        assert server._effective_owner({"owner_override": ids["RV"]}, sm, "TM-POC") == ids["RV"]
        assert server._effective_owner({}, sm, "TM-POC") == "TM-POC"
        assert server._effective_owner({"mailbox": "rv-inbox"}, sm, "") == ids["RV"]
        assert server._effective_owner({"owner": "TM-OLD"}, sm, "") == "TM-OLD"
        assert server._effective_owner({}, sm, "") == ids["AS"]
    assert server._effective_owner({}, sm, "") == ""


def test_the_task_list_shows_the_default_on_an_ownerless_hand_made_task(crm_full):
    import server
    import webdb
    ids = _team(webdb)
    _accounts(webdb, ids)
    webdb.insert("tasks", {"task_id": "T-OLD", "title": "Old ownerless", "account": "Example Foundation",
                           "assignee": "", "status": "Open", "created_by": "t", "created_at": webdb.now_iso()})
    with org_config.override(default_fr_poc=ids["AS"]):
        items = [i for i in server.getTodos(USER)["items"] if i.get("task_id") == "T-OLD"]
    assert items and items[0]["owner"] == ids["AS"]

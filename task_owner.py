"""Who owns a task: the one rule, so no task is left without an owner.

A task's owner is the first of: whoever the caller names (the assignee picked on the form, a
grant's ops POC), then the ACCOUNT's FR POC (grants carry no FR POC of their own since Aug 2026;
server._grant_fr_poc reads the account's), then the org's default FR owner. 372 live accounts had
no FR POC in Dec 2026, and every task the CRM made for one of them was ownerless, so nobody saw it
in their list (FR call, 21 Dec 2026: "no task without an FR owner; a blank FR POC defaults to one
person").

The default person is org config, not code (this repo is public): `default_fr_poc` in
gs://$AVANTI_GCS_BUCKET/config/org_config.json, a team_id. It must name an active team member; a
stale or unset value means no default, which is logged, and the task stays blank as before.

Every path that makes or lists a task resolves through here: saveRecord on Tasks (the form,
createTask, the connector), server._grant_owner (meeting follow-ups), the KB-cleanup tasks, and
the task lists' own owner pick, server._effective_owner (the nightly AI-raised tasks: transfer,
account FR POC, the inbox the email reached, the owner stored at reconcile, and only then the
default) and getTodos for hand-made tasks. Its rule answers "who owns this task", not "who is this account's FR POC":
the default fills tasks only and never writes accounts.fr_poc, so Giving's FR POC column still
shows the gap.
"""
from __future__ import annotations

import logging

import org_config
import webdb

log = logging.getLogger(__name__)
KEY = "default_fr_poc"


def _active() -> dict:
    """{team_id: initials} for active, unarchived team members."""
    out = {}
    for t in webdb.rows("team"):
        act = t.get("active")
        if (act is not None and act != "1") or str(t.get("archived") or "").strip():
            continue
        if t.get("team_id"):
            out[t["team_id"]] = t.get("initials") or ""
    return out


def default_owner() -> str:
    """The org's default FR owner (a team_id), or "" when unset or not an active member."""
    tid = str(org_config.get(KEY, "") or "").strip()
    if tid and tid not in _active():
        log.warning("task_owner: org config %s=%r is not an active team member; no default owner", KEY, tid)
        return ""
    return tid


def account_poc(account_name: str) -> str:
    """The FR POC of the account with this name (first name of a comma list), or ""."""
    name = (str(account_name or "").split(",")[0]).strip()
    if not name:
        return ""
    a = next((a for a in webdb.rows("accounts") if (a.get("account_name") or "") == name), None)
    return str((a or {}).get("fr_poc") or "").strip()


def resolve(*candidates, initials: bool = False) -> str:
    """The first non-blank candidate, else the default owner. With initials=True the default comes
    back as its initials, for a store that still keys owners by initials."""
    for c in candidates:
        c = str(c or "").strip()
        if c:
            return c
    d = default_owner()
    return (_active().get(d) or d) if (d and initials) else d


def for_task(assignee, account_name="") -> str:
    """A task's owner: its assignee, else its account's FR POC, else the default."""
    return resolve(assignee, account_poc(account_name))

"""The other contacts that may be the same person, for the contact page.

The Duplicates page (getDuplicateContacts) already finds candidate groups: the same primary email
(strong) or the same normalised name (review), with dismissed pairs left out. But it sat off the
rail, so nobody opening a contact learnt it had a twin until a second copy turned up in a list
(FR call, 21 Dec 2026). This answers the same question for one contact, by the same rule: it asks
getDuplicateContacts rather than keeping a second definition of "duplicate".
"""
from __future__ import annotations


def for_contact(contact_id: str) -> list:
    """[{contact_id, full_name, account, signal}] for every other contact in a duplicate group with
    this one; signal is "email" or "name". Empty when there is none."""
    import server
    cid = str(contact_id or "")
    out, seen = [], {cid}
    for g in server.getDuplicateContacts("system").get("groups") or []:
        if cid not in (g.get("ids") or []):
            continue
        for m in g.get("contacts") or []:
            mid = m.get("contact_id")
            if mid in seen:
                continue
            seen.add(mid)
            out.append({"contact_id": mid, "full_name": m.get("full_name") or "",
                        "account": m.get("account") or "", "signal": g.get("signal") or ""})
    return out

"""The Giving page's "this year" follows the date, not a literal.

AF USA books on the calendar year, AF India on the fiscal year (Apr-Mar). The current year
used to be typed in: `_gyear` returned 26/27 and `_giving_maps` compared gift dates to
2026-01-01..2026-12-31 / 2026-04-01..2027-03-31. On 1 Jan 2027 that would have shown every
AF USA account's current-year giving as zero, while the Individuals windows (which already
read the date) moved to 2027 -- one page, two years both labelled "this year".

These tests move giving_export.today() across both roll-overs and check that the grant
column, the donation windows and the labels move together.
"""
import datetime as dt

import pytest

import giving_export

USER = "asha@example.org"

DEC_2026 = dt.date(2026, 12, 15)
JAN_2027 = dt.date(2027, 1, 2)
APR_2027 = dt.date(2027, 4, 2)


def _on(monkeypatch, day):
    monkeypatch.setattr(giving_export, "today", lambda: day)


# --- the calendar rule itself -------------------------------------------------

@pytest.mark.parametrize("day,usa,india", [
    (dt.date(2026, 12, 31), 26, 27),
    (dt.date(2027, 1, 1), 27, 27),     # USA rolls on 1 Jan ...
    (dt.date(2027, 3, 31), 27, 27),
    (dt.date(2027, 4, 1), 27, 28),     # ... India on 1 Apr
])
def test_current_year_rolls_on_each_entitys_own_date(day, usa, india):
    assert giving_export.current_year("AF USA", day) == usa
    assert giving_export.current_year("AF India", day) == india


def test_year_of_and_period_follow_the_clock(monkeypatch):
    _on(monkeypatch, JAN_2027)
    assert giving_export.year_of("AF USA") == 27
    assert giving_export.period("AF USA", 0) == ("fy27_amount", "2027")
    assert giving_export.period("AF USA", 1) == ("fy26_amount", "2026")
    assert giving_export.period("AF India", 0) == ("fy27_amount", "FY27")
    assert giving_export.period("AF India", -1) == ("fy28_amount", "FY28")


def test_year_bounds():
    assert giving_export.year_bounds("AF USA", 27) == ("2027-01-01", "2027-12-31")
    assert giving_export.year_bounds("AF India", 27) == ("2026-04-01", "2027-03-31")
    assert giving_export.year_bounds("AF India", 28) == ("2027-04-01", "2028-03-31")


# --- the Giving numbers across the roll-over -----------------------------------

@pytest.fixture
def two_years(tmp_path, monkeypatch):
    """A USA org and an India org, each with money in two consecutive years."""
    import datastore
    import server
    import webdb

    db = str(tmp_path / "crm.sqlite")
    monkeypatch.setenv("AVANTI_DATASTORE", "sqlite")
    monkeypatch.setenv("AVANTI_SQLITE_PATH", db)
    monkeypatch.setattr(webdb, "DB_PATH", db, raising=False)
    monkeypatch.setattr(datastore, "TABLES_DIR", tmp_path, raising=False)
    webdb.ensure_schema()
    now = webdb.now_iso()

    def acct(aid, name, typ):
        webdb.insert("accounts", {"account_id": aid, "account_name": name, "type": typ,
                                  "created_by": "t", "created_at": now})

    def gift(did, aid, name, date, amt, cur, ent):
        webdb.insert("donations", {"donation_id": did, "date": date, "year": date[:4],
                                   "currency": cur, "amount": amt, "account_id": aid,
                                   "account_name": name, "donor_name": name,
                                   "tag_type": "Institution", "entity": ent, "ingested_at": now})

    acct("ACC-USAORG", "Example Foundation", "Foundation")
    webdb.insert("grants", {"grant_id": "G-USA", "account": "Example Foundation",
                            "grant_name": "Two years", "status": "Approved",
                            "fy26_amount": "100000", "fy27_amount": "70000", "currency": "USD",
                            "entity": "AF USA", "created_by": "t", "created_at": now})
    gift("D-USA-26", "ACC-USAORG", "Example Foundation", "2026-06-01", 40000.0, "USD", "AF USA")
    gift("D-USA-27", "ACC-USAORG", "Example Foundation", "2027-01-02", 5000.0, "USD", "AF USA")

    acct("ACC-INDORG", "Acme Trust", "Corporate")
    webdb.insert("grants", {"grant_id": "G-IND", "account": "Acme Trust",
                            "grant_name": "Two years", "status": "Approved",
                            "fy27_amount": "5000000", "fy28_amount": "6000000", "currency": "INR",
                            "entity": "AF India", "created_by": "t", "created_at": now})
    gift("D-IND-A", "ACC-INDORG", "Acme Trust", "2026-06-01", 2000000.0, "INR", "AF India")
    gift("D-IND-B", "ACC-INDORG", "Acme Trust", "2027-01-10", 500000.0, "INR", "AF India")
    gift("D-IND-C", "ACC-INDORG", "Acme Trust", "2027-04-05", 300000.0, "INR", "AF India")
    return server


def test_december_reads_2026_and_fy27(two_years):
    m = two_years._giving_maps()
    assert m["ACC-USAORG"]["received_usd"] == 40000.0
    assert m["ACC-USAORG"]["committed_usd"] == 100000.0
    assert m["ACC-INDORG"]["received_usd"] == pytest.approx(2500000.0 / 83)
    assert m["ACC-INDORG"]["committed_usd"] == pytest.approx(5000000.0 / 83)


def test_january_moves_usa_to_2027_and_leaves_india(two_years, monkeypatch):
    """The regression: on 2 Jan USA's current giving must be 2027's, not zero or 2026's."""
    _on(monkeypatch, JAN_2027)
    m = two_years._giving_maps()
    assert m["ACC-USAORG"]["received_usd"] == 5000.0, "only the 2027 gift is this year's"
    assert m["ACC-USAORG"]["committed_usd"] == 70000.0, "the grant's fy27 column is this year's"
    assert m["ACC-INDORG"]["received_usd"] == pytest.approx(2500000.0 / 83)   # still FY27
    assert m["ACC-INDORG"]["committed_usd"] == pytest.approx(5000000.0 / 83)


def test_april_moves_india_to_fy28(two_years, monkeypatch):
    _on(monkeypatch, APR_2027)
    m = two_years._giving_maps()
    assert m["ACC-INDORG"]["received_usd"] == pytest.approx(300000.0 / 83)
    assert m["ACC-INDORG"]["committed_usd"] == pytest.approx(6000000.0 / 83)
    assert m["ACC-USAORG"]["committed_usd"] == 70000.0                       # still 2027


def test_giving_page_grant_column_and_label_agree_in_january(two_years, monkeypatch):
    """Before the fix the label read the date ("2027") while the grant column stayed fy26."""
    _on(monkeypatch, JAN_2027)
    p = two_years.getPipeline(USER, 0)
    assert p["AF USA"]["fy_cur_label"] == "2027"
    assert p["AF USA"]["Approved"] == 70000.0
    assert p["AF India"]["fy_cur_label"] == "FY27"
    assert p["AF India"]["Approved"] == 5000000.0
    # The year picker still steps back from the moved year.
    back = two_years.getPipeline(USER, 1)
    assert back["AF USA"]["fy_cur_label"] == "2026"
    assert back["AF USA"]["Approved"] == 100000.0


def test_export_follows_the_clock(two_years, monkeypatch):
    _on(monkeypatch, JAN_2027)
    usa = two_years.exportGivingView(USER, "AF USA", 0)
    assert usa["period"] == "2027"
    assert usa["grants"][0]["_funds_fy27"] == 70000.0


# --- the other readers of "this year" ---------------------------------------------

def test_next_gift_looks_at_this_year_and_next(two_years, monkeypatch):
    """Forward-looking: this year and next, per entity. It read the fixed pair fy27/fy26,
    which looked back a year for AF India and, from January, showed AF USA's finished
    2026 money as the next gift."""
    m = two_years._next_gift_map()
    assert m["ACC-USAORG"]["usd"] == 100000.0 and m["ACC-USAORG"]["label"].endswith("2026")
    assert m["ACC-INDORG"]["label"].endswith("FY28"), "India's next gift is FY28, not FY26"
    _on(monkeypatch, JAN_2027)
    m = two_years._next_gift_map()
    assert m["ACC-USAORG"]["usd"] == 70000.0 and m["ACC-USAORG"]["label"].endswith("2027")


def _eng(server, aid):
    import webdb
    server.recomputeEngagement(USER)
    return float(next(a for a in webdb.rows("accounts") if a["account_id"] == aid)["engagement"] or 0)


def test_engagement_counts_last_year_and_this_year(two_years, monkeypatch):
    """A grant with money ONLY next year is a pledge, not recent giving: it counts once that
    year arrives. (The fixed fy26 + fy27 sum counted AF USA's 2027 pledge in Dec 2026.)"""
    import webdb
    webdb.insert("accounts", {"account_id": "ACC-PLEDGE", "account_name": "Sample Corp",
                              "type": "Corporate", "created_by": "t", "created_at": webdb.now_iso()})
    webdb.insert("grants", {"grant_id": "G-PLEDGE", "account": "Sample Corp", "grant_name": "Next year",
                            "status": "Approved", "fy27_amount": "50000", "currency": "USD",
                            "entity": "AF USA", "created_by": "t", "created_at": webdb.now_iso()})
    dec = _eng(two_years, "ACC-PLEDGE")
    _on(monkeypatch, JAN_2027)
    jan = _eng(two_years, "ACC-PLEDGE")
    assert jan > dec, f"the 2027 grant should count as recent giving in 2027 (dec={dec}, jan={jan})"


def test_cost_centres_follow_the_budget_year_not_the_clock(two_years, monkeypatch):
    """Cost Centres sets grants against the Budget app's export (_CC_FY_YEAR), so it must NOT
    move on 1 Jan or 1 Apr, only when _CC_FY_YEAR is bumped."""
    import json
    import webdb
    for gid in ("G-USA", "G-IND"):
        webdb.update_fields("grants", "grant_id", gid, {"cost_centre": "Example Centre"})
    monkeypatch.setattr(two_years, "_cost_centre_budgets", lambda: [
        {"cost_centre": "Example Centre", "business_unit": "", "department": "", "owner": "",
         "budget": 90000000}])
    dec = two_years.getCostCentreFunding(USER)
    blob = json.dumps(dec, default=str)
    # FY 2026-27 budget year: AF India's fy27 (5,000,000) and AF USA's calendar 2026 (100,000
    # USD, shown in rupees) -- not USA's fy27 (70,000) or India's fy28 (6,000,000).
    assert "5000000" in blob and "6000000" not in blob, blob[:400]
    usd_in_inr = 100000 * two_years._CC_USD_TO_INR
    assert str(int(usd_in_inr)) in blob or str(float(usd_in_inr)) in blob, blob[:400]
    for day in (JAN_2027, APR_2027):
        _on(monkeypatch, day)
        assert two_years.getCostCentreFunding(USER) == dec

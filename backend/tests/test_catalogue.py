import sqlite3

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from conftest import LOT

from app.bookings import today
from app.config import BACKEND, Settings

LEAD = {"hs": "7802", "name_en": "Lead", "name_de": "Blei", "name_hi": "सीसा", "synonyms": "plumbum"}


def error(response):
    return response.status_code, response.json()["error"]


def metal(admin, code):
    return next(m for m in admin.get("/admin/catalogue").json()["metals"] if m["code"] == code)


def edit(admin, code, **values):
    data = metal(admin, code) | values
    del data["code"]
    return admin.call("PUT", f"/admin/metals/{code}", data)


def fees(admin, **values):
    return admin.call("PUT", "/admin/fees", admin.get("/admin/catalogue").json()["fees"] | values)


def test_visitors_see_metals_and_fees(portal):
    data = portal.browser().get("/catalogue").json()
    assert [(m["code"], m["hs"]) for m in data["metals"]] == [
        ("Copper", "7404"), ("Aluminium", "7602"), ("Zinc", "7902"),
    ]  # fmt: skip
    assert (data["fees"]["inspection_fee_cents"], data["fees"]["plan_cents"]) == (50_000, 5_000)
    assert "synonyms" not in data["metals"][0]


def test_a_new_metal_works_everywhere(admin, seller, buyer, inspector):
    lead = admin.post("/admin/metals", LEAD).json()["code"]
    lot = seller.add_lot(metal=lead, grade="Battery plates")
    assert lot["hs"] == "7802"
    for word in ("lead", "blei", "सीसा", "plumbum", "7802"):
        assert buyer.get(f"/lots?q={word}").json()["total"] == 1, word
    assert buyer.get(f"/lots?metal={lead}").json()["total"] == 1
    assert inspector.get("/inspector/settings").json()["metals"][-1] == lead
    assert "Lead" in seller.get("/export/lots.csv").text
    price = {"metal": lead, "price_cents": 190_000, "observed_on": str(today()), "source": "Test"}
    assert admin.post("/admin/market-prices", price).status_code == 201
    buyer.post("/subscription/payment", {"outcome": "success", "price_cents": 5_000})
    assert buyer.get("/intel").json()[-1]["asking"]["lots"] == 1


def test_renaming_updates_search_and_keeps_bookings(admin, buyer, book):
    booking = book()
    assert edit(admin, "Copper", name_en="Red metal", hs="740400").status_code == 200
    assert buyer.get("/lots?q=red metal").json()["total"] == 1
    assert buyer.get("/lots?q=copper").json()["total"] == 0
    agreed = buyer.get(booking).json()["lot"]
    assert (agreed["metal_name"], agreed["hs"]) == ("Copper", "7404")


def test_switching_a_metal_off(admin, seller, buyer):
    published, draft = seller.add_lot(), seller.add_lot(status="draft")
    assert edit(admin, "Copper", active=False).status_code == 200

    def save(lot, **values):
        return seller.call("PUT", f"/my/lots/{lot['id']}", LOT | {"version": lot["version"]} | values)

    refused = seller.post("/my/lots", LOT)
    assert refused.json()["fields"] == {"metal": "metalUnavailable"}
    assert save(draft).json()["fields"] == {"metal": "metalUnavailable"}
    assert save(draft, status="draft", grade="Still editable").status_code == 200
    assert save(published, price_cents=1_000).status_code == 200
    assert buyer.get("/lots").json()["total"] == 1
    for code in ("Aluminium", "Zinc"):
        last = edit(admin, code, active=False)
    assert error(last) == (409, "lastMetal")


@pytest.mark.parametrize(
    "field,value,problem",
    [("name_de", "kupfer", "nameTaken"), ("hs", "74x4", "invalidValue"), ("name_hi", " ", "tooShort")],
)
def test_metals_are_checked(admin, field, value, problem):
    assert admin.post("/admin/metals", LEAD | {field: value}).json()["fields"] == {field: problem}


def test_a_new_fee_applies_only_to_new_bookings(admin, buyer, book):
    first = book(pay=False)
    buyer.post(f"{first}/payment", {"outcome": "failure"})
    assert fees(admin, inspection_fee_cents=60_000, plan_cents=7_500).status_code == 200
    assert buyer.post(f"{first}/payment", {"outcome": "success"}).json()["fee_cents"] == 50_000
    second = book()
    assert buyer.get(second).json()["fee_cents"] == 60_000
    paid = [p["amount_cents"] for p in buyer.get("/payments").json()["items"] if p["status"] == "paid"]
    assert paid == [60_000, 50_000]
    # The buyer's screen still shows the old price.
    old = buyer.post("/subscription/payment", {"outcome": "success", "price_cents": 5_000})
    assert error(old) == (409, "priceChanged")
    assert (
        buyer.post("/subscription/payment", {"outcome": "success", "price_cents": 7_500}).status_code == 200
    )


def test_fees_are_checked(admin):
    for bad in ({"plan_cents": 0}, {"usd_rate": 0}, {"inr_rate": -1}, {"rates_date": "2999-01-01"}):
        assert fees(admin, **bad).status_code == 422, bad
    assert fees(admin, usd_rate=1.1, version=7).status_code == 409
    assert "fees.changed" not in str(admin.get("/admin/audit").json())
    fees(admin, usd_rate=1.1)
    entry = admin.get("/admin/audit").json()["items"][0]
    assert (entry["action"], entry["data"]) == ("fees.changed", {"usd_rate": "1.04 → 1.1"})


def test_two_administrators_do_not_overwrite_each_other(admin):
    old = metal(admin, "Zinc")
    del old["code"]
    assert admin.call("PUT", "/admin/metals/Zinc", old).status_code == 200
    assert error(admin.call("PUT", "/admin/metals/Zinc", old)) == (409, "versionConflict")


def test_the_migration_keeps_records_and_links(tmp_path):
    settings = Settings(_env_file=None, database_path=tmp_path / "old.db")
    config = AlembicConfig()
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.attributes["url"] = settings.database_url
    command.upgrade(config, "0004")
    with sqlite3.connect(settings.database_path) as db:
        db.executescript("""
            INSERT INTO organisations VALUES ('o', 'Co', 'City', 'Germany', 'R', '2026-01-01');
            INSERT INTO users (id, organisation_id, email, password_hash, role, status, name, phone,
                created_at)
            VALUES ('u', 'o', 'a@b.de', 'x', 'seller', 'active', 'N', '1', '2026-01-01');
            INSERT INTO lots (id, seller_id, metal, grade, quantity_kg, price_cents, city, spec, status,
                version, search_text, draft_first, draft_step, draft_last, created_at, updated_at)
            VALUES ('l', 'u', 'Zinc', 'G', 1, 1, 'C', 'S', 'draft', 1, 'zinc', 0, 0, 0,
                '2026-01-01', '2026-01-01');
            INSERT INTO lot_revisions VALUES ('l', 1, 'draft', '{}', '2026-01-01');
            INSERT INTO saved_lots VALUES ('u', 'l', '2026-01-01');
        """)
    db.close()
    for step in (command.upgrade, command.downgrade, command.upgrade):
        step(config, "0005" if step is command.upgrade else "0004")
        db = sqlite3.connect(settings.database_path)
        assert db.execute("SELECT id, metal FROM lots").fetchall() == [("l", "Zinc")]
        assert db.execute("SELECT count(*) FROM lot_revisions JOIN saved_lots USING (lot_id)").fetchone() == (
            1,
        )
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert (
            "REFERENCES lots"
            in db.execute(
                "SELECT replace(sql, '\"', '') FROM sqlite_master WHERE name = 'saved_lots'"
            ).fetchone()[0]
        )
        db.close()

import csv
import json
import zipfile
from datetime import timedelta
from io import BytesIO, StringIO

import pytest
from conftest import LOT, PASSWORD
from PIL import Image
from sqlalchemy import select, text

from app.bookings import today
from app.db import now
from app.models import AuditEntry, Subscription
from app.subscriptions import PERIOD

SECOND = {"email": "second@example.com", "role": "inspector", "company": "Ruhr Prüf", "name": "Second One"}


def error(response):
    return response.status_code, response.json()["error"]


def kinds(browser):
    return [notice["kind"] for notice in browser.get("/notices").json()["items"]]


def user_id(admin, email):
    return admin.get(f"/admin/users?q={email}").json()["items"][0]["user"]["id"]


def suspend(admin, email, reason="Repeated false grades"):
    return admin.post(
        f"/admin/users/{user_id(admin, email)}/status", {"status": "suspended", "reason": reason}
    )


def subscribe(buyer, outcome="success"):
    return buyer.post("/subscription/payment", {"outcome": outcome, "price_cents": 5_000})


def add_price(admin, **changes):
    data = {"metal": "Copper", "price_cents": 870_000, "observed_on": str(today()), "source": "Test source"}
    return admin.post("/admin/market-prices", data | changes)


# --- Notifications ----------------------------------------------------------------------------------


def test_each_step_notifies_the_right_people(admin, buyer, seller, inspector, accepted):
    assert kinds(admin).count("applicationSubmitted") == 3
    assert kinds(buyer) == ["bookingAccepted", "contactAccepted", "applicationApproved"]
    assert kinds(seller) == ["bookingAccepted", "bookingForLot", "contactRequested", "applicationApproved"]
    assert kinds(inspector) == ["bookingAssigned", "applicationApproved"]
    newest = buyer.get("/notices").json()["items"][0]
    assert newest["link"] == f"/app{accepted}" and "Millberry" in newest["detail"]


def test_reading_notifications(buyer, seller, lot):
    first, second = buyer.get("/notices").json()["items"]
    assert buyer.get("/notices/unread").json() == {"unread": 2}
    assert error(seller.post(f"/notices/{first['id']}/read")) == (404, "notFound")
    # Anything that arrived after the page was loaded must stay unread.
    assert buyer.post("/notices/read", {"until": second["created_at"]}).status_code == 200
    page = buyer.get("/notices?unread=true").json()
    assert [n["id"] for n in page["items"]] == [first["id"]] and page["unread"] == 1
    assert buyer.post(f"/notices/{first['id']}/read").status_code == 200
    assert buyer.get("/notices/unread").json() == {"unread": 0}
    assert seller.get("/notices/unread").json()["unread"] > 0


# --- Subscription and market data -------------------------------------------------------------------


def test_market_data_needs_a_paid_subscription(admin, buyer, seller):
    seller.add_lot(price_cents=600_000)
    seller.add_lot(price_cents=640_000)
    seller.add_lot(price_cents=100, status="draft")
    add_price(admin, observed_on=str(today() - timedelta(days=7)), price_cents=860_000)
    add_price(admin)
    assert error(buyer.get("/intel")) == (402, "subscriptionRequired")
    assert subscribe(buyer, "failure").json()["status"] == "none"
    assert error(buyer.get("/intel")) == (402, "subscriptionRequired")
    assert subscribe(buyer).json()["status"] == "active"
    copper, *others = buyer.get("/intel").json()
    assert [p["price_cents"] for p in copper["history"]] == [870_000, 860_000]
    assert copper["asking"] == {"lots": 2, "low": 600_000, "median": 620_000, "high": 640_000}
    assert all(o["asking"] is None and o["history"] == [] for o in others)
    for other in (seller, admin):
        assert error(other.get("/intel")) == (403, "forbidden")


def test_a_repeated_payment_charges_once(buyer):
    until = subscribe(buyer).json()["until"]
    assert subscribe(buyer).json()["until"] == until
    payments = buyer.get("/payments").json()["items"]
    assert [(p["kind"], p["amount_cents"], p["status"]) for p in payments] == [
        ("subscription", 5_000, "paid")
    ]


def test_cancelling_keeps_the_paid_period(portal, buyer):
    def renew(value):
        return buyer.call("PUT", "/subscription/renewal", {"renews": value})

    def end_period():
        with portal.database.writer() as db:
            db.scalar(select(Subscription)).until = now() - timedelta(seconds=1)
            db.commit()

    assert error(renew(False)) == (409, "stateConflict")
    subscribe(buyer)
    assert renew(False).json()["status"] == "ending"
    assert buyer.get("/intel").status_code == 200
    assert renew(True).json()["status"] == "active"
    end_period()
    assert buyer.get("/subscription").json()["status"] == "expired"
    assert error(buyer.get("/intel")) == (402, "subscriptionRequired")
    assert error(renew(True)) == (409, "stateConflict")  # Resuming must not replace paying.
    assert renew(False).json()["status"] == "none"
    assert subscribe(buyer).json()["status"] == "active"
    with portal.database.reader() as db:
        assert db.scalar(select(Subscription)).until > now() + PERIOD - timedelta(minutes=1)


def test_market_prices_are_checked(admin, buyer):
    price = add_price(admin).json()
    assert error(add_price(admin)) == (409, "priceExists")
    future = add_price(admin, observed_on=str(today() + timedelta(days=1)))
    assert future.json()["fields"] == {"observed_on": "dateInFuture"}
    assert add_price(admin, metal="Zinc", price_cents=0).status_code == 422
    assert error(add_price(buyer)) == (403, "forbidden")
    assert error(buyer.call("DELETE", f"/admin/market-prices/{price['id']}")) == (403, "forbidden")
    assert admin.call("DELETE", f"/admin/market-prices/{price['id']}").status_code == 200
    assert admin.get("/admin/market-prices").json()["total"] == 0


# --- Administration ---------------------------------------------------------------------------------


def test_suspending_and_reactivating(portal, admin, buyer, seller):
    seller.add_lot()
    assert suspend(admin, "seller@example.com", "").json()["fields"] == {"reason": "required"}
    assert suspend(admin, "seller@example.com").json()["state"] == "suspended"
    assert error(seller.get("/my/lots")) == (401, "signInRequired")
    assert error(seller.login("seller@example.com")) == (403, "accountSuspended")
    assert buyer.get("/lots").json()["total"] == 0
    assert "Repeated false grades" in portal.emails("seller@example.com")[-1].body
    assert error(suspend(admin, "seller@example.com")) == (409, "stateConflict")
    path = f"/admin/users/{user_id(admin, 'seller@example.com')}/status"
    assert admin.post(path, {"status": "active"}).json()["state"] == "active"
    assert seller.login("seller@example.com").status_code == 200
    assert buyer.get("/lots").json()["total"] == 1


def test_administrators_cannot_suspend_themselves(admin):
    assert error(suspend(admin, "admin@example.com")) == (409, "ownAccount")


def test_a_suspended_inspector_can_be_replaced(portal, admin, inspector, accepted):
    second = portal.browser().trader(admin=admin, **SECOND)
    draft = {"version": 0, "observed": "Half finished"}
    assert inspector.call("PUT", f"{accepted}/report", draft).status_code == 200
    person = user_id(admin, "second@example.com")
    assert error(admin.post(f"{accepted}/assign", {"inspector_id": person})) == (409, "stateConflict")
    suspend(admin, "inspector@example.com")
    assert "assign" in admin.get(accepted).json()["actions"]
    assert admin.post(f"{accepted}/assign", {"inspector_id": person}).json()["report"] is None
    assert second.post(f"{accepted}/answer", {"status": "accepted"}).status_code == 200
    assert second.call("PUT", f"{accepted}/report", draft).json()["report"]["version"] == 1


def test_removing_a_lot(admin, buyer, seller):
    picture = BytesIO()
    Image.new("RGB", (20, 20)).save(picture, "PNG")
    photo = seller.upload(picture.getvalue()).json()["id"]
    assert error(admin.get(f"/photos/{photo}")) == (404, "notFound")
    lot = seller.add_lot(photo_id=photo)
    assert admin.get(f"/photos/{photo}").status_code == 200
    draft = seller.add_lot(status="draft")
    assert [x["id"] for x in admin.get("/admin/lots").json()["items"]] == [lot["id"]]
    path = f"/admin/lots/{lot['id']}/remove"
    assert error(buyer.post(path, {"reason": "Wrong"})) == (403, "forbidden")
    assert admin.post(path, {"reason": ""}).status_code == 422
    assert error(admin.post(f"/admin/lots/{draft['id']}/remove", {"reason": "Wrong"})) == (
        409,
        "stateConflict",
    )
    assert admin.post(path, {"reason": "Not a metal"}).json()["status"] == "withdrawn"
    assert buyer.get("/lots").json()["total"] == 0
    assert kinds(seller)[0] == "lotRemoved"
    assert error(admin.post(path, {"reason": "Not a metal"})) == (409, "stateConflict")


def test_activity_log(admin, seller):
    seller.add_lot()
    found = admin.get("/admin/audit?q=lot.created").json()["items"]
    assert [(e["email"], e["action"]) for e in found] == [("seller@example.com", "lot.created")]
    assert admin.get("/admin/audit?q=seller@example").json()["total"] >= 3


@pytest.mark.parametrize("path", ["users", "lots", "audit", "privacy", "market-prices"])
def test_only_administrators_see_administration(seller, path):
    assert error(seller.get(f"/admin/{path}")) == (403, "forbidden")


# --- Personal data ----------------------------------------------------------------------------------


def test_copy_of_personal_data(portal, buyer, seller, accepted):
    response = seller.get("/account/data.zip")
    archive = zipfile.ZipFile(BytesIO(response.content))
    content = archive.read("data.json").decode()
    data = json.loads(content)
    assert data["account"]["email"] == "seller@example.com" and len(data["lots"]) == 1
    assert len(data["inspections"]) == 1 and data["payments"] == []
    assert "password" not in content.replace("password_changed", "")
    assert "buyer@example.com" not in content
    with portal.database.reader() as db:
        assert db.scalar(select(AuditEntry).where(AuditEntry.action == "privacy.data_downloaded"))


def ask(browser, password=PASSWORD):
    return browser.post("/account/deletion", {"password": password})


def test_deletion_is_refused_while_inspections_are_open(admin, buyer, inspector, accepted):
    for person in (buyer, inspector):
        assert error(ask(person)) == (409, "openBookingsRemain")
    assert ask(buyer, "Wrong-Password-1").json()["fields"] == {"password": "wrongPassword"}
    assert error(ask(admin)) == (403, "forbidden")


def test_withdrawing_and_rejecting_a_deletion(admin, buyer):
    assert ask(buyer).json()["status"] == "pending"
    assert ask(buyer).json()["status"] == "pending"
    assert admin.get("/admin/privacy").json()["total"] == 1
    assert buyer.post("/account/deletion/withdraw").status_code == 200
    ask(buyer)
    path = f"/admin/privacy/{admin.get('/admin/privacy').json()['items'][0]['id']}/decision"
    assert admin.post(path, {"status": "rejected"}).json()["fields"] == {"reason": "required"}
    assert admin.post(path, {"status": "rejected", "reason": "Invoice open"}).status_code == 200
    assert buyer.get("/account/deletion").json()["reason"] == "Invoice open"
    assert buyer.get("/lots").status_code == 200


def test_deleting_an_account_erases_the_person(portal, admin, buyer, seller, book):
    booking = book()
    assert buyer.post(f"{booking}/cancel").status_code == 200
    seller.add_lot(status="draft")
    changes = {"name": "Greta Seller", "phone": "+49 203 777 0199"}
    assert seller.call("PATCH", "/account/profile", changes).status_code == 200
    ask(seller)
    request = admin.get("/admin/privacy").json()["items"][0]
    path = f"/admin/privacy/{request['id']}/decision"
    assert admin.post(path, {"status": "completed"}).status_code == 200

    assert error(seller.get("/my/lots")) == (401, "signInRequired")
    assert error(seller.login("seller@example.com")) == (401, "wrongCredentials")
    assert buyer.get("/lots").json()["total"] == 0
    assert buyer.get(booking).json()["seller"] == "Rhein Metall"  # The buyer's records stay complete.
    assert buyer.get("/contacts").json()["items"][0]["person"] is None
    assert [mail.subject for mail in portal.emails("seller@example.com")] == [
        "Your ScrapIntel account was deleted"
    ]
    with portal.database.reader() as db:
        tables = db.scalars(text("SELECT name FROM sqlite_master WHERE type = 'table'")).all()
        for table in set(tables) - {"email_outbox"}:
            stored = str(db.execute(text(f'SELECT * FROM "{table}"')).all())
            for trace in ("seller@example.com", "Greta Seller", "777 0199"):
                assert trace not in stored, (table, trace)
    listed = admin.get("/admin/users?status=deleted").json()["items"]
    assert [item["state"] for item in listed] == ["deleted"]
    revive = admin.post(f"/admin/users/{listed[0]['user']['id']}/status", {"status": "active"})
    assert error(revive) == (409, "stateConflict")
    portal.browser().join("seller@example.com", role="seller")  # The address is free again.


# --- Exports ----------------------------------------------------------------------------------------


def rows(browser, name):
    response = browser.get(f"/export/{name}.csv")
    assert response.status_code == 200, response.text
    return list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))


def test_exports_hold_only_what_the_person_may_see(admin, buyer, seller):
    seller.add_lot(grade="Öffentlich")
    seller.add_lot(grade="Geheim", status="draft")
    assert [row[4] for row in rows(buyer, "lots")[1:]] == ["Öffentlich"]
    assert {row[4] for row in rows(seller, "lots")[1:]} == {"Öffentlich", "Geheim"}
    lot = buyer.get("/lots").json()["items"][0]
    buyer.post(f"/lots/{lot['id']}/contact")
    assert "seller@example.com" not in str(rows(buyer, "contacts"))
    contact = seller.get("/contacts").json()["items"][0]
    seller.post(f"/contacts/{contact['id']}/answer", {"status": "accepted"})
    assert rows(buyer, "contacts")[1][7] == "seller@example.com"
    assert error(buyer.get("/export/users.csv")) == (403, "forbidden")
    assert error(seller.get("/export/payments.csv")) == (403, "forbidden")
    assert error(admin.get("/export/secrets.csv")) == (404, "notFound")


def test_every_export_works_in_both_formats(admin, buyer, accepted):
    subscribe(buyer)
    for name in ("lots", "inspections", "payments", "users", "audit"):
        assert len(rows(admin, name)) > 1
        response = admin.get(f"/export/{name}.xlsx")
        assert "xl/worksheets/sheet1.xml" in zipfile.ZipFile(BytesIO(response.content)).namelist()
    assert admin.get("/admin/audit?q=export.").json()["total"] == 10


def test_exports_never_contain_formulas(buyer, seller):
    seller.add_lot(**LOT | {"grade": '=HYPERLINK("http://bad.example","x")'})
    assert rows(buyer, "lots")[1][4].startswith("'=")
    book = zipfile.ZipFile(BytesIO(buyer.get("/export/lots.xlsx").content))
    sheet = book.read("xl/worksheets/sheet1.xml").decode()
    assert "<f>" not in sheet and "HYPERLINK" in book.read("xl/sharedStrings.xml").decode()

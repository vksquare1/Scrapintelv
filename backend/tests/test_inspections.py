from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO

import pytest
from conftest import LOT
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import select

from app import bookings
from app.bookings import today
from app.models import Payment

REPORT = {
    "observed": "Bright wire", "quantity_kg": 24_000, "contamination": "None visible", "method": "XRF",
    "findings": "Matches the declared grade", "verdict": "conforms",
}  # fmt: skip


def error(response):
    return response.status_code, response.json()["error"]


def status(browser, booking):
    return browser.get(booking).json()["status"]


def person(admin, booking, name="Asha Rao"):
    return next(i["id"] for i in admin.get(f"{booking}/inspectors").json() if i["name"] == name)


def subjects(portal, email):
    return [mail.subject for mail in portal.emails(email)]


def picture(color="red") -> bytes:
    data = BytesIO()
    Image.new("RGB", (40, 30), color).save(data, "PNG")
    return data.getvalue()


# --- Booking ---


def test_booking_needs_accepted_contact_and_a_sensible_date(portal, admin, seller, buyer, lot):
    path = f"/lots/{lot['id']}/bookings"
    data = {"site": "Hafenstr. 1", "visit_date": str(today()), "scope": "Check the grade"}
    stranger = portal.browser().trader("other@example.com", "buyer", admin)
    assert error(stranger.post(path, data)) == (409, "contactRequired")
    assert error(seller.post(path, data)) == (403, "forbidden")
    for day in (today() - timedelta(days=1), today() + timedelta(days=366)):
        response = buyer.post(path, data | {"visit_date": str(day)})
        assert response.json()["fields"] == {"visit_date": "invalidVisitDate"}
    assert buyer.post(path, data | {"visit_date": "soon"}).json()["fields"] == {"visit_date": "invalidValue"}
    assert buyer.post(path, data | {"fee_cents": 1}).status_code == 422
    assert buyer.post(path, data).status_code == 201
    assert error(buyer.post(path, data)) == (409, "bookingUnpaid")


def test_booking_keeps_the_lot_as_it_was(seller, buyer, lot, book):
    booking = book()
    changed = LOT | {"version": lot["version"], "grade": "Something else"}
    assert seller.call("PUT", f"/my/lots/{lot['id']}", changed).status_code == 200
    assert buyer.get(booking).json()["lot"]["grade"] == "Millberry"


def test_payment_failure_retry_and_no_double_charge(portal, buyer, book, admin):
    booking = book(pay=False)
    assert buyer.post(f"{booking}/payment", {"outcome": "failure"}).json()["status"] == "paymentFailed"
    assert error(buyer.post(f"{booking}/payment", {"outcome": "success", "amount_cents": 1}))[0] == 422
    with ThreadPoolExecutor(4) as pool:
        replies = list(pool.map(lambda _: buyer.post(f"{booking}/payment", {"outcome": "success"}), range(4)))
    assert {(r.status_code, r.json()["status"]) for r in replies} == {(200, "paid")}
    payments = buyer.get("/payments").json()["items"]
    assert [(p["status"], p["amount_cents"]) for p in payments] == [("paid", 50_000), ("failed", 50_000)]
    assert admin.get("/payments").json()["total"] == 2
    assert subjects(portal, "admin@example.com") == ["Inspection paid: assign an inspector"]
    assert "Inspection booked for your lot" in subjects(portal, "seller@example.com")


def test_bookings_are_private(portal, admin, buyer, inspector, seller, book):
    booking = book()
    outsiders = [
        inspector,  # not assigned yet
        portal.browser().trader("buyer2@example.com", "buyer", admin),
        portal.browser().trader("seller2@example.com", "seller", admin),
    ]
    for browser in outsiders:
        assert error(browser.get(booking)) == (404, "notFound")
        assert error(browser.get(f"{booking}/report.pdf")) == (404, "notFound")
        assert browser.get("/bookings").json()["total"] == 0
    assert error(outsiders[1].post(f"{booking}/payment", {"outcome": "success"})) == (404, "notFound")
    assert error(outsiders[1].post(f"{booking}/cancel")) == (404, "notFound")
    assert outsiders[1].get("/payments").json()["total"] == 0
    for browser, fee in ((buyer, 50_000), (admin, 50_000), (seller, None)):
        assert browser.get(booking).json()["fee_cents"] == fee


# --- Assignment ---


def test_only_suitable_free_inspectors_can_be_assigned(portal, admin, buyer, inspector, lot, book):
    first, second = book(), book()
    other = portal.browser().trader("b@example.com", "inspector", admin, name="Bernd Blau", city="Berlin")
    names = [i["name"] for i in admin.get(f"{first}/inspectors").json()]
    assert names == ["Asha Rao", "Bernd Blau"]  # the one in the lot's city comes first
    asha, bernd = person(admin, first), person(admin, first, "Bernd Blau")
    assert error(buyer.post(f"{first}/assign", {"inspector_id": asha})) == (403, "forbidden")
    assert admin.post(f"{first}/assign", {"inspector_id": asha}).json()["status"] == "assigned"
    assert error(admin.post(f"{second}/assign", {"inspector_id": asha})) == (409, "inspectorUnavailable")
    other.call("PUT", "/inspector/settings", {"available": True, "metals": ["Zinc"]})
    assert error(admin.post(f"{second}/assign", {"inspector_id": bernd})) == (409, "inspectorUnavailable")
    other.call("PUT", "/inspector/settings", {"available": False, "metals": ["Copper"]})
    assert admin.get(f"{second}/inspectors").json() == []
    other.call("PUT", "/inspector/settings", {"available": True, "metals": ["Copper"]})
    assert admin.post(f"{second}/assign", {"inspector_id": bernd}).status_code == 200
    jobs = {i["name"]: i["open_jobs"] for i in admin.get("/admin/inspectors").json()}
    assert jobs == {"Asha Rao": 1, "Bernd Blau": 1}


def test_unpaid_booking_cannot_be_assigned(admin, inspector, book):
    booking = book(pay=False)
    assert error(admin.post(f"{booking}/assign", {"inspector_id": "x"})) == (409, "stateConflict")


def test_decline_and_reassign(portal, admin, buyer, inspector, book):
    booking = book()
    admin.post(f"{booking}/assign", {"inspector_id": person(admin, booking)})
    assert inspector.post(f"{booking}/answer", {"status": "declined"}).json()["fields"] == {
        "reason": "required"
    }
    declined = inspector.post(f"{booking}/answer", {"status": "declined", "reason": "On holiday"})
    assert declined.json()["status"] == "declined"
    assert admin.get(booking).json()["decline_reason"] == "On holiday"
    assert buyer.get(booking).json()["decline_reason"] is None
    assert "Inspector declined: assign someone else" in subjects(portal, "admin@example.com")
    other = portal.browser().trader("b@example.com", "inspector", admin, name="Bernd Blau")
    admin.post(f"{booking}/assign", {"inspector_id": person(admin, booking, "Bernd Blau")})
    assert other.post(f"{booking}/answer", {"status": "accepted"}).json()["actions"] == ["report"]
    assert error(inspector.get(booking)) == (404, "notFound")


def test_unanswered_job_can_go_to_someone_else(portal, admin, inspector, book):
    booking = book()
    admin.post(f"{booking}/assign", {"inspector_id": person(admin, booking)})
    portal.browser().trader("b@example.com", "inspector", admin, name="Bernd Blau")
    admin.post(f"{booking}/assign", {"inspector_id": person(admin, booking, "Bernd Blau")})
    assert "Inspection given to someone else" in subjects(portal, "inspector@example.com")
    assert error(inspector.post(f"{booking}/answer", {"status": "accepted"})) == (404, "notFound")


def test_past_visits_cannot_go_ahead(admin, buyer, inspector, book, monkeypatch):
    unpaid, paid = book(today() + timedelta(days=1), pay=False), None
    buyer.post(f"{unpaid}/payment", {"outcome": "failure"})
    later = today() + timedelta(days=2)
    monkeypatch.setattr(bookings, "today", lambda: later)
    assert error(buyer.post(f"{unpaid}/payment", {"outcome": "success"})) == (409, "visitDatePassed")
    monkeypatch.undo()
    buyer.post(f"{unpaid}/cancel")
    paid = book(today() + timedelta(days=1))
    asha = person(admin, paid)
    monkeypatch.setattr(bookings, "today", lambda: later)
    assert error(admin.post(f"{paid}/assign", {"inspector_id": asha})) == (409, "visitDatePassed")
    assert buyer.post(f"{paid}/cancel").json()["status"] == "cancelled"


# --- Cancelling ---


def test_buyer_cancels_and_gets_a_refund(portal, admin, buyer, inspector, book):
    booking = book()
    admin.post(f"{booking}/assign", {"inspector_id": person(admin, booking)})
    assert buyer.post(f"{booking}/cancel").json()["status"] == "cancelled"
    payment = buyer.get("/payments").json()["items"][0]
    assert payment["status"] == "refunded" and payment["refunded_at"]
    for email in ("buyer@example.com", "seller@example.com", "inspector@example.com"):
        assert subjects(portal, email)[-1] == "Inspection cancelled"
    assert error(buyer.post(f"{booking}/cancel")) == (409, "stateConflict")
    # Paying again for a cancelled booking neither charges nor revives it.
    assert buyer.post(f"{booking}/payment", {"outcome": "success"}).json()["status"] == "cancelled"
    with portal.database.reader() as db:
        assert len(db.scalars(select(Payment)).all()) == 1


def test_cancelling_an_unpaid_booking_tells_only_the_buyer(portal, buyer, book):
    booking = book(pay=False)
    buyer.post(f"{booking}/cancel")
    assert "Inspection cancelled" not in subjects(portal, "seller@example.com")
    assert buyer.get("/payments").json()["total"] == 0


def test_after_acceptance_only_an_administrator_can_cancel(admin, buyer, seller, accepted):
    assert buyer.get(accepted).json()["actions"] == []
    assert error(buyer.post(f"{accepted}/cancel")) == (409, "stateConflict")
    assert error(seller.post(f"{accepted}/cancel")) == (403, "forbidden")
    assert admin.post(f"{accepted}/cancel").json()["status"] == "cancelled"
    assert buyer.get("/payments").json()["items"][0]["status"] == "refunded"


# --- Reports ---


def test_draft_is_private_then_submitted_report_is_final(portal, admin, buyer, seller, inspector, accepted):
    photo = inspector.upload(picture()).json()["id"]
    draft = {"version": 0, "observed": "Bright wire", "photo_ids": [photo]}
    saved = inspector.call("PUT", f"{accepted}/report", draft).json()["report"]
    assert (saved["status"], saved["version"], saved["quantity_kg"]) == ("draft", 1, None)
    assert error(inspector.call("PUT", f"{accepted}/report", draft)) == (409, "versionConflict")
    for browser in (buyer, seller):
        assert browser.get(accepted).json()["report"] is None
        assert browser.get(f"/photos/{photo}").status_code == 404
        assert error(browser.get(f"{accepted}/report.pdf")) == (404, "notFound")
    assert admin.get(accepted).json()["report"]["status"] == "draft"

    empty = inspector.post(f"{accepted}/report/submit", {"version": 1, "observed": "x"})
    assert empty.json()["fields"] == {
        "contamination": "required", "method": "required", "findings": "required", "quantity_kg": "required",
        "verdict": "required", "photo_ids": "photoRequired",
    }  # fmt: skip
    final = REPORT | {"version": 1, "photo_ids": [photo]}
    assert error(buyer.post(f"{accepted}/report/submit", final)) == (403, "forbidden")
    assert inspector.post(f"{accepted}/report/submit", final).json()["status"] == "submitted"
    again = final | {"version": 2}
    assert error(inspector.post(f"{accepted}/report/submit", again)) == (409, "stateConflict")
    assert error(inspector.call("PUT", f"{accepted}/report", again)) == (409, "stateConflict")
    assert error(admin.post(f"{accepted}/cancel")) == (409, "stateConflict")
    for browser in (buyer, seller):
        assert browser.get(accepted).json()["report"]["verdict"] == "conforms"
        assert browser.get(f"/photos/{photo}").status_code == 200
    stranger = portal.browser().trader("other@example.com", "buyer", admin)
    assert stranger.get(f"/photos/{photo}").status_code == 404
    assert subjects(portal, "buyer@example.com")[-1] == "Inspection report is ready"


def test_report_photos_can_be_reordered_but_not_borrowed(seller, inspector, accepted):
    one, two = (inspector.upload(picture(c)).json()["id"] for c in ("red", "blue"))
    path = f"{accepted}/report"
    inspector.call("PUT", path, {"version": 0, "photo_ids": [one, two]})
    changed = inspector.call("PUT", path, {"version": 1, "photo_ids": [two, one, two]}).json()
    assert changed["report"]["photo_ids"] == [two, one]
    foreign = seller.upload(picture()).json()["id"]
    refused = inspector.call("PUT", path, {"version": 2, "photo_ids": [foreign]})
    assert refused.json()["fields"] == {"photo_ids": "invalidPhoto"}
    assert inspector.get(accepted).json()["report"]["photo_ids"] == [two, one]
    assert inspector.call("PUT", path, {"version": 2, "photo_ids": [one] * 7}).status_code == 422


def test_report_waits_for_the_visit(admin, inspector, book):
    booking = book(today() + timedelta(days=3))
    admin.post(f"{booking}/assign", {"inspector_id": person(admin, booking)})
    inspector.post(f"{booking}/answer", {"status": "accepted"})
    final = REPORT | {"version": 0, "photo_ids": ["x"]}
    assert error(inspector.post(f"{booking}/report/submit", final)) == (409, "visitNotYet")


def test_pdf_contains_the_report_in_every_script(buyer, inspector, accepted):
    photos = [inspector.upload(picture(c)).json()["id"] for c in ("red", "green", "blue")]
    words = {"observed": "Kupferdraht, größtenteils sauber", "findings": "तांबा स्क्रैप ठीक है " + "text " * 350}
    final = REPORT | words | {"version": 0, "photo_ids": photos}
    assert inspector.post(f"{accepted}/report/submit", final).status_code == 200
    response = buyer.get(f"{accepted}/report.pdf")
    assert response.headers["content-type"] == "application/pdf"
    assert "attachment" in response.headers["content-disposition"]
    pages = PdfReader(BytesIO(response.content)).pages
    text = "\n".join(page.extract_text() for page in pages)
    assert "größtenteils" in text and "Conforms to the agreed" in text and "24 t" in text
    assert any("ऀ" <= letter <= "ॿ" for letter in text)
    assert sum(len(page.images) for page in pages) == 3


def test_overview_and_filters(admin, buyer, seller, inspector, accepted, book):
    unpaid = book(pay=False)
    assert unpaid
    numbers = {b: b.get("/overview").json() for b in (admin, buyer, seller, inspector)}
    assert [n["openBookings"] for n in numbers.values()] == [2, 2, 2, 1]
    assert [n["yourTurn"] for n in numbers.values()] == [0, 1, 0, 1]
    assert buyer.get("/bookings?status=waiting").json()["items"][0]["status"] == "paymentPending"
    assert buyer.get("/bookings?status=open").json()["total"] == 2
    assert buyer.get("/bookings?status=submitted").json()["total"] == 0


@pytest.mark.parametrize("data", [
    {"available": True, "metals": []}, {"available": True, "metals": ["Gold"]}, {"metals": ["Zinc"]},
])  # fmt: skip
def test_invalid_inspector_settings(inspector, data):
    assert inspector.call("PUT", "/inspector/settings", data).status_code == 422


def test_pdf_keeps_long_mixed_text_readable(buyer, inspector, accepted):
    text = "एल्यूमीनियम ठीक है. Größtenteils sauber, keine Beimengung. " * 30
    photo = inspector.upload(picture()).json()["id"]
    report = REPORT | {"findings": text, "photo_ids": [photo], "version": 0}
    assert inspector.post(f"{accepted}/report/submit", report).status_code == 200
    pages = PdfReader(BytesIO(buyer.get(f"{accepted}/report.pdf").content)).pages
    words = " ".join(page.extract_text() for page in pages).split()
    assert words.count("Größtenteils") == words.count("Beimengung.") == 30

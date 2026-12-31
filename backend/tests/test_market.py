from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO

import pytest
from conftest import LOT
from PIL import Image
from sqlalchemy import select

from app import cli
from app.db import now
from app.models import ContactRequest, Photo, User


def error(response):
    return response.status_code, response.json()["error"]


def picture(kind="PNG", size=(40, 30), **options) -> bytes:
    data = BytesIO()
    Image.new("RGB", size, "red").save(data, kind, **options)
    return data.getvalue()


def change(browser, lot, **values):
    return browser.call("PUT", f"/my/lots/{lot['id']}", LOT | {"version": lot["version"]} | values)


def step(browser, lot, name):
    return browser.post(f"/my/lots/{lot['id']}/{name}", {"version": lot["version"]})


def grades(browser, query=""):
    return [lot["grade"] for lot in browser.get(f"/lots{query}").json()["items"]]


# --- Seller lots ---


@pytest.mark.parametrize("values", [
    {"metal": "Steel"}, {"grade": " "}, {"quantity_kg": 0}, {"quantity_kg": 1.5}, {"price_cents": -1},
    {"price_cents": 100_000_001}, {"spec": ""}, {"status": "withdrawn"}, {"seller_id": "x"},
    {"photo_id": "missing"},
])  # fmt: skip
def test_invalid_lots_are_refused(seller, values):
    response = seller.post("/my/lots", LOT | values)
    assert error(response) == (422, "checkFields")
    assert list(response.json()["fields"]) == list(values)


def test_every_metal_gets_its_hs_code(seller):
    codes = {metal: seller.add_lot(metal=metal)["hs"] for metal in ("Copper", "Aluminium", "Zinc")}
    assert codes == {"Copper": "7404", "Aluminium": "7602", "Zinc": "7902"}


def test_only_approved_sellers_can_list_and_only_their_own(portal, admin, seller, buyer):
    pending = portal.browser().join("new@example.com", role="seller")
    assert error(pending.post("/my/lots", LOT)) == (403, "approvalRequired")
    assert error(buyer.post("/my/lots", LOT)) == (403, "forbidden")
    lot = seller.add_lot()
    other = portal.browser().trader("other@example.com", "seller", admin)
    assert error(other.get(f"/my/lots/{lot['id']}")) == (404, "notFound")
    assert error(other.get(f"/my/lots/{lot['id']}/history")) == (404, "notFound")
    assert error(change(other, lot)) == (404, "notFound")
    for name in ("undo", "redo", "withdraw"):
        assert error(step(other, lot, name)) == (404, "notFound")
    assert other.get("/my/lots").json()["total"] == 0


def test_draft_publish_unpublish_withdraw(seller, buyer):
    lot = seller.add_lot(status="draft")
    assert grades(buyer) == []
    lot = change(seller, lot).json()
    assert grades(buyer) == ["Millberry"]
    first_published = lot["published_at"]
    lot = change(seller, lot, grade="Berry").json()
    assert lot["published_at"] == first_published
    lot = change(seller, lot, status="draft").json()
    assert grades(buyer) == []
    lot = step(seller, change(seller, lot).json(), "withdraw").json()
    assert (lot["status"], grades(buyer)) == ("withdrawn", [])
    assert error(change(seller, lot)) == (409, "stateConflict")
    history = seller.get(f"/my/lots/{lot['id']}/history").json()
    assert [h["version"] for h in history] == [6, 5, 4, 3, 2, 1]
    assert [h["status"] for h in history][-3:] == ["published", "published", "draft"]
    assert (history[3]["grade"], history[4]["grade"]) == ("Berry", "Millberry")


def test_stale_version_cannot_overwrite(seller):
    lot = seller.add_lot()
    assert change(seller, lot, grade="First").status_code == 200
    assert error(change(seller, lot, grade="Second")) == (409, "versionConflict")
    assert error(step(seller, lot, "withdraw")) == (409, "versionConflict")


def test_simultaneous_edits_only_one_wins(seller):
    lot = seller.add_lot()
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda n: change(seller, lot, grade=f"Edit {n}").status_code, range(4)))
    assert sorted(codes) == [200, 409, 409, 409]


def test_undo_and_redo_drafts(seller):
    lot = seller.add_lot(status="draft", grade="One")
    assert (lot["can_undo"], lot["can_redo"]) == (False, False)
    assert error(step(seller, lot, "undo")) == (409, "stateConflict")
    lot = change(seller, lot, status="draft", grade="Two").json()
    lot = change(seller, lot, status="draft", grade="Three").json()
    lot = step(seller, step(seller, lot, "undo").json(), "undo").json()
    assert (lot["grade"], lot["can_undo"], lot["can_redo"]) == ("One", False, True)
    lot = step(seller, lot, "redo").json()
    assert lot["grade"] == "Two"
    lot = change(seller, lot, status="draft", grade="Other").json()
    assert (lot["can_undo"], lot["can_redo"]) == (True, False)
    lot = change(seller, lot).json()
    assert (lot["can_undo"], lot["can_redo"]) == (False, False)
    assert error(step(seller, lot, "undo")) == (409, "stateConflict")


def test_undo_goes_back_twenty_steps(seller):
    lot = seller.add_lot(status="draft", grade="Edit 0")
    for n in range(1, 26):
        lot = change(seller, lot, status="draft", grade=f"Edit {n}").json()
    undone = 0
    while lot["can_undo"]:
        lot = step(seller, lot, "undo").json()
        undone += 1
    assert (undone, lot["grade"]) == (20, "Edit 5")


# --- Photos ---


def test_photo_is_cleaned_and_follows_lot_visibility(portal, admin, seller, buyer):
    exif = Image.Exif()
    exif[0x010E] = "SECRET-LOCATION"
    raw = picture("JPEG", (3000, 1000), exif=exif)
    assert b"SECRET-LOCATION" in raw
    photo = seller.upload(raw, "image/jpeg").json()["id"]
    path = f"/photos/{photo}"
    assert error(buyer.get(path)) == (404, "notFound")
    lot = seller.add_lot(photo_id=photo)
    response = buyer.get(path)
    assert response.headers["content-type"] == "image/jpeg" and b"SECRET" not in response.content
    assert Image.open(BytesIO(response.content)).size == (1600, 533)
    assert portal.browser().get(path).status_code == 401
    assert portal.browser().join("new@example.com").get(path).status_code == 404
    other = portal.browser().trader("other@example.com", "seller", admin)
    assert other.get(path).status_code == 404
    assert other.post("/my/lots", LOT | {"photo_id": photo}).json()["fields"] == {"photo_id": "invalidPhoto"}
    step(seller, lot, "withdraw")
    assert buyer.get(path).status_code == 404
    assert seller.get(path).status_code == 200


def test_bad_uploads_are_refused(seller, buyer, monkeypatch):
    svg = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"
    for content in (b"", b"not an image", svg, picture()[:60], picture("GIF")):
        assert error(seller.upload(content)) == (422, "invalidPhoto")
    assert error(seller.upload(b"x" * 5_000_001)) == (413, "photoTooLarge")
    assert error(seller.upload(picture(), "text/html")) == (415, "badRequest")
    assert error(buyer.upload(picture())) == (403, "forbidden")
    monkeypatch.setattr("app.photos.MAX_PIXELS", 1000)
    assert error(seller.upload(picture())) == (422, "photoTooLarge")


def test_unused_uploads_are_cleaned_up(portal, seller):
    unused, used = (seller.upload(picture()).json()["id"] for _ in range(2))
    seller.add_lot(photo_id=used)
    with portal.database.writer() as db:
        for photo in db.scalars(select(Photo)):
            photo.created_at = now() - timedelta(days=2)
        db.commit()
    newest = seller.upload(picture()).json()["id"]
    files = {p.stem for p in portal.app.state.settings.upload_path.iterdir()}
    assert files == {used, newest}


# --- Search and shortlist ---


def test_search_filter_sort_and_pages(portal, admin, seller, buyer):
    seller.add_lot(grade="Millberry", price_cents=600_000)
    seller.add_lot(metal="Zinc", grade="Die-cast", city="Überlingen", price_cents=100_000)
    seller.add_lot(metal="Aluminium", grade="6063 100%", price_cents=300_000)
    assert grades(buyer) == ["6063 100%", "Die-cast", "Millberry"]
    assert grades(buyer, "?sort=low") == ["Die-cast", "6063 100%", "Millberry"]
    assert grades(buyer, "?sort=high") == ["Millberry", "6063 100%", "Die-cast"]
    assert grades(buyer, "?metal=Zinc") == ["Die-cast"]
    for text, found in {
        "7404": ["Millberry"], "KUPFER": ["Millberry"], "ÜBERLINGEN": ["Die-cast"], "cast zinc": ["Die-cast"],
        "cast copper": [], "%25": ["6063 100%"], "_": [], "rhein": ["6063 100%", "Die-cast", "Millberry"],
    }.items():  # fmt: skip
        assert grades(buyer, f"?q={text}") == found, text
    for n in range(12):
        seller.add_lot(grade=f"Bulk {n}")
    pages = [buyer.get(f"/lots?sort=low&page={n}").json() for n in (1, 2)]
    assert (pages[0]["total"], pages[0]["pages"], len(pages[1]["items"])) == (15, 2, 3)
    assert len({lot["id"] for page in pages for lot in page["items"]}) == 15
    assert buyer.get("/lots?sort=drop").status_code == 422
    assert error(seller.get("/lots")) == (403, "forbidden")


def test_suspended_sellers_disappear(portal, seller, buyer):
    seller.add_lot()
    with portal.database.writer() as db:
        db.scalar(select(User).where(User.email == "seller@example.com")).status = "suspended"
        db.commit()
    assert grades(buyer) == []


def test_shortlist_is_private_and_repeatable(portal, admin, seller, buyer):
    lot, hidden = seller.add_lot(), seller.add_lot(status="draft")
    for _ in range(2):
        assert buyer.call("PUT", f"/lots/{lot['id']}/saved").status_code == 200
    assert buyer.call("PUT", f"/lots/{hidden['id']}/saved").status_code == 404
    assert grades(buyer, "?saved=true") == ["Millberry"]
    other = portal.browser().trader("other@example.com", "buyer", admin)
    assert grades(other, "?saved=true") == []
    assert other.get("/lots").json()["items"][0]["saved"] is False
    assert buyer.get("/overview").json()["saved"] == 1
    for _ in range(2):
        assert buyer.call("DELETE", f"/lots/{lot['id']}/saved").status_code == 200
    assert grades(buyer, "?saved=true") == []


# --- Contact requests ---


def test_contact_details_appear_only_after_acceptance(portal, admin, seller, buyer):
    lot = seller.add_lot()
    path = f"/lots/{lot['id']}/contact"
    assert buyer.post(path).status_code == 201
    assert error(buyer.post(path)) == (409, "duplicate")
    for browser, hidden in ((seller, "buyer@example.com"), (buyer, "seller@example.com")):
        response = browser.get("/contacts")
        assert response.json()["items"][0]["person"] is None and hidden not in response.text
    assert "seller@example.com" not in buyer.get("/lots").text
    contact = seller.get("/contacts").json()["items"][0]
    answer = f"/contacts/{contact['id']}/answer"
    assert error(buyer.post(answer, {"status": "accepted"})) == (403, "forbidden")
    other = portal.browser().trader("other@example.com", "seller", admin)
    assert error(other.post(answer, {"status": "accepted"})) == (404, "notFound")
    assert other.get("/contacts").json()["total"] == 0
    assert seller.post(answer, {"status": "accepted"}).json()["person"]["email"] == "buyer@example.com"
    assert error(seller.post(answer, {"status": "declined"})) == (409, "stateConflict")
    assert buyer.get("/contacts").json()["items"][0]["person"]["email"] == "seller@example.com"
    assert buyer.get("/lots").json()["items"][0]["contact"] == "accepted"
    assert error(buyer.post(path)) == (409, "duplicate")
    assert portal.emails("seller@example.com")[-1].subject == "New contact request"
    mail = portal.emails("buyer@example.com")[-1]
    assert mail.subject == "Contact request accepted" and "seller@example.com" not in mail.body
    overview = seller.get("/overview").json()
    assert (overview["publishedLots"], overview["drafts"], overview["waitingRequests"]) == (1, 0, 0)


def test_declined_buyers_can_ask_again_and_drafts_cannot_be_asked_about(seller, buyer):
    lot, draft = seller.add_lot(), seller.add_lot(status="draft")
    assert error(buyer.post(f"/lots/{draft['id']}/contact")) == (404, "notFound")
    buyer.post(f"/lots/{lot['id']}/contact")
    contact = seller.get("/contacts?status=requested").json()["items"][0]
    seller.post(f"/contacts/{contact['id']}/answer", {"status": "declined"})
    assert buyer.get("/contacts").json()["items"][0]["person"] is None
    assert buyer.post(f"/lots/{lot['id']}/contact").status_code == 201
    assert buyer.get("/lots").json()["items"][0]["contact"] == "requested"


def test_simultaneous_requests_create_one(portal, seller, buyer):
    lot = seller.add_lot()
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda _: buyer.post(f"/lots/{lot['id']}/contact").status_code, range(4)))
    assert sorted(codes) == [201, 409, 409, 409]
    with portal.database.reader() as db:
        assert len(db.scalars(select(ContactRequest)).all()) == 1


def test_seed_adds_example_lots_once(portal, buyer, capsys):
    for _ in range(2):
        cli.seed_demo(portal.app.state.settings)
    lots = buyer.get("/lots").json()["items"]
    assert len(lots) == 3
    assert all(buyer.get(f"/photos/{lot['photo_id']}").status_code == 200 for lot in lots)

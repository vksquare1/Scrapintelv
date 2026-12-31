"""Weaknesses found in the security review, kept as tests so they can't come back."""

import json
import zipfile
from datetime import timedelta
from io import BytesIO

import pytest
from conftest import LOT, PASSWORD
from sqlalchemy import func, select

from app.db import now
from app.models import LoginThrottle

VICTIM = "victim@example.com"
STOLEN = "Attacker-Pass-1"


def confirm(portal, password):
    data = {"token": portal.link_token(VICTIM), "password": password}
    return portal.browser().post("/auth/verify-email", data)


def test_a_stranger_cannot_prepare_an_account_for_someone_else(portal):
    """The stranger registers first; later the owner registers and opens the link."""
    stranger, owner = portal.browser(), portal.browser()
    stranger.register(VICTIM, password=STOLEN, role="seller", company="Stranger Ltd")
    owner.register(VICTIM)
    assert confirm(portal, PASSWORD).status_code == 200
    assert stranger.login(VICTIM, STOLEN).status_code == 401
    user = owner.login(VICTIM).json()["user"]
    assert (user["company"], user["role"], user["country"]) == ("Pune Metals", "buyer", "India")


def test_opening_a_strangers_link_confirms_nothing(portal):
    """The stranger registers last, so the newest link belongs to their password."""
    stranger, owner = portal.browser(), portal.browser()
    owner.register(VICTIM)
    stranger.register(VICTIM, password=STOLEN)
    refused = confirm(portal, PASSWORD)
    assert (refused.status_code, refused.json()["fields"]) == (422, {"password": "wrongPassword"})
    assert stranger.login(VICTIM, STOLEN).json()["error"] == "emailNotVerified"
    # The owner still gets in: a reset link proves the mailbox is theirs.
    owner.post("/auth/forgot-password", {"email": VICTIM})
    reset = {"token": portal.link_token(VICTIM), "password": PASSWORD}
    assert owner.post("/auth/reset-password", reset).status_code == 200
    assert stranger.login(VICTIM, STOLEN).status_code == 401
    assert owner.login(VICTIM).status_code == 200


def test_the_first_email_carries_no_text_from_the_sender(portal):
    portal.browser().register(VICTIM, name="Win a prize at evil.example")
    assert "evil.example" not in portal.emails(VICTIM)[-1].body


def test_text_is_kept_to_one_line_and_has_no_hidden_characters(seller, buyer):
    lot = seller.add_lot(grade="Millberry\r\n\tBcc:  all", spec="First line\nSecond line")
    assert (lot["grade"], lot["spec"]) == ("Millberry Bcc: all", "First line\nSecond line")
    for hidden in ("\x00", "\x1b", "\u202e"):
        refused = seller.post("/my/lots", LOT | {"grade": f"Copper{hidden}"})
        assert refused.json()["fields"] == {"grade": "invalidValue"}
    # Hindi needs joiners, which are invisible but legitimate.
    assert seller.add_lot(grade="क्\u200dष तांबा")["grade"] == "क्\u200dष तांबा"


def test_administrators_do_not_see_drafts_in_exports(admin, seller):
    seller.add_lot(status="draft", grade="Private draft")
    assert "Private draft" not in admin.get("/export/lots.csv").text
    assert "Private draft" in seller.get("/export/lots.csv").text


def test_the_fee_stays_between_buyer_and_platform(buyer, seller, inspector, accepted):
    def inspection(browser):
        archive = zipfile.ZipFile(BytesIO(browser.get("/account/data.zip").content))
        return json.loads(archive.read("data.json"))["inspections"][0]

    assert inspection(buyer)["fee_cents"] == 50_000
    for other in (seller, inspector):
        assert "fee_cents" not in inspection(other)
        assert other.get(accepted).json()["fee_cents"] is None


@pytest.mark.parametrize("until", ["0001-01-01T00:00:00+14:00", "9999-12-31T23:59:59-14:00"])
def test_extreme_dates_are_refused(buyer, until):
    assert buyer.post("/notices/read", {"until": until}).status_code == 422


def test_line_breaks_in_addresses_cannot_forge_log_lines(portal, caplog):
    caplog.set_level("INFO", logger="scrapintel")
    portal.browser().get("/x%0aFAKE")
    assert "/api/x" in caplog.text and "\nFAKE" not in caplog.text


def test_old_sign_in_counters_are_removed(portal):
    browser = portal.browser()
    browser.login("nobody@example.com")
    with portal.database.writer() as db:
        for row in db.scalars(select(LoginThrottle)):
            row.window_started_at = now() - timedelta(hours=1)
        db.commit()
    browser.login("admin@example.com")
    with portal.database.reader() as db:
        assert db.scalar(select(func.count()).select_from(LoginThrottle)) == 0


def test_https_sites_ask_browsers_to_stay_on_https(make_portal):
    header = "strict-transport-security"
    assert header not in make_portal().browser().get("/health").headers
    secure = make_portal(public_url="https://portal.example")
    assert header in secure.browser().get("/health").headers
    login = secure.browser().login("admin@example.com")
    assert "Secure" in login.headers["set-cookie"] and "HttpOnly" in login.headers["set-cookie"]


@pytest.mark.parametrize(
    "path", ["", "/report", "/report/submit", "/payment", "/cancel", "/assign", "/answer"]
)
def test_outsiders_cannot_reach_an_inspection(portal, admin, accepted, path):
    """Every role, with an approved account that has no part in this inspection."""
    bodies = {
        "/report": {"version": 0}, "/report/submit": {"version": 0}, "/payment": {"outcome": "success"},
        "/assign": {"inspector_id": "x"}, "/answer": {"status": "accepted"},
    }  # fmt: skip
    method = {"": "GET", "/report": "PUT"}.get(path, "POST")
    for role in ("buyer", "seller", "inspector"):
        outsider = portal.browser().trader(f"outside-{role}@example.com", role, admin)
        reply = outsider.call(method, accepted + path, None if method == "GET" else bodies.get(path, {}))
        assert reply.status_code in (403, 404), (role, path)


def test_photos_need_a_reason_to_be_seen(portal, admin, seller, buyer):
    from PIL import Image

    raw = BytesIO()
    Image.new("RGB", (20, 20), "red").save(raw, "PNG")
    photo = seller.upload(raw.getvalue()).json()["id"]
    for other in (buyer, admin, portal.browser().trader("b@example.com", "seller", admin)):
        assert other.get(f"/photos/{photo}").status_code == 404
    seller.add_lot(photo_id=photo)
    assert buyer.get(f"/photos/{photo}").status_code == 200

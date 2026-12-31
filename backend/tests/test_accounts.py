from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from conftest import PASSWORD
from sqlalchemy import select

from app.db import now
from app.models import AuditEntry, EmailToken, User, UserSession

NEW_PASSWORD = "Another-Good-One-9"


def error(response):
    return response.status_code, response.json()["error"]


def edit(portal, model, **values):
    with portal.database.writer() as db:
        for row in db.scalars(select(model)).unique():
            for key, value in values.items():
                setattr(row, key, value)
        db.commit()


# --- Registration ---


@pytest.mark.parametrize(
    "role,country", [("buyer", "India"), ("seller", "Germany"), ("inspector", "Germany")]
)
def test_register_verify_and_login(portal, role, country):
    browser = portal.browser()
    assert browser.register("New.User@Example.com ", role=role).status_code == 202
    assert error(browser.login("new.user@example.com")) == (403, "emailNotVerified")
    token = portal.link_token("new.user@example.com")
    assert browser.post("/auth/verify-email", {"token": token, "password": PASSWORD}).status_code == 200
    assert error(browser.post("/auth/verify-email", {"token": token, "password": PASSWORD})) == (
        400,
        "invalidLink",
    )
    user = browser.login("NEW.user@example.com").json()["user"]
    assert (user["role"], user["country"], user["approval"]) == (role, country, "pending")
    assert browser.get("/auth/session").json()["user"]["email"] == "new.user@example.com"


def test_nobody_can_register_as_admin_or_set_extra_fields(portal):
    browser = portal.browser()
    assert browser.register(role="admin").json()["fields"] == {"role": "invalidValue"}
    assert browser.register(approval="approved").status_code == 422


def test_invalid_fields_are_named_and_input_is_never_echoed(portal):
    response = portal.browser().register(
        email="nope", phone="abc", company=" ", details="short", password="secret-value"
    )
    assert response.status_code == 422
    assert response.json() == {
        "error": "checkFields",
        "fields": {
            "email": "invalidEmail", "phone": "invalidPhone", "company": "tooShort", "details": "tooShort",
        },
    }  # fmt: skip
    assert "secret-value" not in response.text


@pytest.mark.parametrize("password", ["short", "password123", "aaaaaaaaaaaa", "buyer-is-my-name"])
def test_weak_passwords_are_refused(portal, password):
    response = portal.browser().register(password=password)
    assert response.status_code == 422 and "weakPassword" in response.text


def test_registering_a_known_email_reveals_and_changes_nothing(portal):
    first = portal.browser().join()
    again = portal.browser().register(name="Intruder", password=NEW_PASSWORD)
    fresh = portal.browser().register("fresh@example.com")
    assert (again.status_code, again.json()) == (fresh.status_code, fresh.json())
    assert "already have" in portal.emails("buyer@example.com")[-1].subject
    assert first.get("/auth/session").json()["user"]["name"] == "Asha Rao"
    assert portal.browser().login("buyer@example.com", NEW_PASSWORD).status_code == 401


def test_resend_replaces_the_link_and_expired_links_fail(portal):
    browser = portal.browser()
    browser.register()
    old = portal.link_token("buyer@example.com")
    assert browser.post("/auth/resend-verification", {"email": "buyer@example.com"}).status_code == 202
    assert browser.post("/auth/resend-verification", {"email": "unknown@example.com"}).status_code == 202
    assert portal.emails("unknown@example.com") == []
    assert error(browser.post("/auth/verify-email", {"token": old, "password": PASSWORD})) == (
        400,
        "invalidLink",
    )
    edit(portal, EmailToken, expires_at=now() - timedelta(seconds=1))
    token = portal.link_token("buyer@example.com")
    assert error(browser.post("/auth/verify-email", {"token": token, "password": PASSWORD})) == (
        400,
        "invalidLink",
    )


# --- Sign-in and sessions ---


def test_wrong_password_and_unknown_email_look_the_same_and_lock(portal):
    portal.browser().join()
    for email in ("buyer@example.com", "unknown@example.com"):
        browser = portal.browser()
        results = [error(browser.login(email, "wrong-password")) for _ in range(6)]
        assert results == [(401, "wrongCredentials")] * 5 + [(429, "tooManyAttempts")]
    assert error(portal.browser().login("buyer@example.com")) == (429, "tooManyAttempts")


def test_parallel_guesses_cannot_pass_the_lock(portal):
    portal.browser().join()
    browsers = [portal.browser() for _ in range(12)]
    with ThreadPoolExecutor(12) as pool:
        codes = list(pool.map(lambda b: b.login("buyer@example.com", "wrong-password").status_code, browsers))
    assert sorted(codes) == [401] * 5 + [429] * 7


def test_logout_revokes_the_session_on_the_server(portal):
    browser = portal.browser().join()
    stolen = browser.http.cookies["scrapintel_session"]
    assert browser.post("/auth/logout").status_code == 200
    thief = portal.browser()
    thief.http.cookies["scrapintel_session"] = stolen
    assert thief.get("/auth/session").json()["user"] is None


@pytest.mark.parametrize(
    "values",
    [{"expires_at": now() - timedelta(seconds=1)}, {"last_seen_at": now() - timedelta(minutes=121)}],
)
def test_expired_and_idle_sessions_end(portal, values):
    browser = portal.browser().join()
    edit(portal, UserSession, **values)
    assert browser.get("/auth/session").json()["user"] is None


@pytest.mark.parametrize("method,path,data", [
    ("GET", "/auth/session", None),
    ("PATCH", "/account/profile", {"name": "Asha R", "phone": "+91 20 5555 0101"}),
])  # fmt: skip
def test_activity_keeps_a_session_alive(portal, method, path, data):
    browser = portal.browser().join()
    edit(portal, UserSession, last_seen_at=now() - timedelta(minutes=60))
    assert browser.call(method, path, data).status_code == 200
    with portal.database.reader() as db:
        assert db.scalar(select(UserSession)).last_seen_at > now() - timedelta(minutes=1)


def test_suspended_account_loses_access_at_once(portal):
    browser = portal.browser().join()
    edit(portal, User, status="suspended")
    assert browser.get("/auth/session").json()["user"] is None
    assert error(browser.login("buyer@example.com")) == (403, "accountSuspended")


def test_cookie_and_secrets_at_rest(portal):
    browser = portal.browser().join()
    cookie = browser.login("buyer@example.com").headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    with portal.database.reader() as db:
        stored = [s.token_hash for s in db.scalars(select(UserSession))]
        assert browser.http.cookies["scrapintel_session"] not in stored
        assert all(u.password_hash.startswith("$argon2id$") for u in db.scalars(select(User)).unique())


# --- Passwords ---


def test_forgot_and_reset_password(portal):
    browser = portal.browser().join()
    for email in ("buyer@example.com", "unknown@example.com"):
        assert browser.post("/auth/forgot-password", {"email": email}).status_code == 202
    assert portal.emails("unknown@example.com") == []
    token = portal.link_token("buyer@example.com")
    weak = browser.post("/auth/reset-password", {"token": token, "password": "short"})
    assert weak.json()["fields"] == {"password": "weakPassword"}  # and the link still works
    assert error(browser.post("/auth/verify-email", {"token": token, "password": PASSWORD})) == (
        400,
        "invalidLink",
    )
    reset = {"token": token, "password": NEW_PASSWORD}
    assert browser.post("/auth/reset-password", reset).status_code == 200
    assert error(browser.post("/auth/reset-password", reset)) == (400, "invalidLink")
    assert browser.get("/auth/session").json()["user"] is None
    assert browser.login("buyer@example.com").status_code == 401
    assert browser.login("buyer@example.com", NEW_PASSWORD).status_code == 200


def test_reset_also_verifies_an_unconfirmed_email(portal):
    browser = portal.browser()
    browser.register()
    browser.post("/auth/forgot-password", {"email": "buyer@example.com"})
    token = portal.link_token("buyer@example.com")
    browser.post("/auth/reset-password", {"token": token, "password": NEW_PASSWORD})
    assert browser.login("buyer@example.com", NEW_PASSWORD).status_code == 200


def test_change_password_signs_out_other_browsers(portal):
    here, elsewhere = portal.browser().join(), portal.browser()
    elsewhere.login("buyer@example.com")
    wrong = here.post("/auth/change-password", {"current": "not-it", "password": NEW_PASSWORD})
    assert wrong.json()["fields"] == {"current": "wrongPassword"}
    changed = here.post("/auth/change-password", {"current": PASSWORD, "password": NEW_PASSWORD})
    assert changed.status_code == 200
    here.csrf = changed.json()["csrf"]
    assert here.post("/auth/logout").status_code == 200
    assert elsewhere.get("/auth/session").json()["user"] is None


# --- Applications ---


def test_application_rejected_corrected_and_approved(portal, admin):
    member = portal.browser().join()
    row = admin.get("/admin/applications").json()["items"][0]
    path = f"/admin/applications/{row['id']}/decision"
    assert admin.post(path, {"status": "rejected"}).json()["fields"] == {"reason": "reasonRequired"}
    assert (
        admin.post(path, {"status": "rejected", "reason": "Registration number missing"}).status_code == 200
    )
    assert error(admin.post(path, {"status": "approved"})) == (409, "stateConflict")
    user = member.get("/auth/session").json()["user"]
    assert (user["approval"], user["reason"]) == ("rejected", "Registration number missing")
    assert "Registration number missing" in portal.emails("buyer@example.com")[-1].body

    fixed = {
        "company": "Pune Metals Ltd",
        "city": "Pune",
        "registration": "REG-2",
        "details": "Copper importer",
    }
    assert member.call("PUT", "/account/application", fixed).json()["approval"] == "pending"
    assert error(member.call("PUT", "/account/application", fixed)) == (409, "stateConflict")
    assert admin.post(path, {"status": "approved"}).status_code == 200
    user = member.get("/auth/session").json()["user"]
    assert (user["approval"], user["company"], user["reason"]) == ("approved", "Pune Metals Ltd", None)
    with portal.database.reader() as db:
        actions = [a.action for a in db.scalars(select(AuditEntry)) if a.action.startswith("application.")]
    assert actions == ["application.rejected", "application.resubmitted", "application.approved"]


def test_queue_hides_unverified_and_supports_search_and_pages(portal, admin):
    portal.browser().register("hidden@example.com")
    for n in range(11):
        portal.browser().join(f"member{n}@example.com", company=f"Company {n}")
    first = admin.get("/admin/applications").json()
    assert (first["total"], first["pages"], first["pending"], len(first["items"])) == (11, 2, 11, 10)
    assert first["items"][0]["user"]["email"] == "member0@example.com"
    assert len(admin.get("/admin/applications?page=2").json()["items"]) == 1
    assert admin.get("/admin/applications?q=company%2010").json()["total"] == 1
    assert admin.get("/admin/applications?q=%25").json()["total"] == 0
    assert admin.get("/admin/applications?status=approved").json()["total"] == 0


def test_simultaneous_decisions_only_one_wins(portal):
    portal.browser().join()
    admins = [portal.browser() for _ in range(4)]
    for browser in admins:
        browser.login("admin@example.com")
    path = f"/admin/applications/{admins[0].get('/admin/applications').json()['items'][0]['id']}/decision"
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda b: b.post(path, {"status": "approved"}).status_code, admins))
    assert sorted(codes) == [200, 409, 409, 409]


def test_profile_edits_contact_details_only(portal):
    member = portal.browser().join()
    updated = member.call("PATCH", "/account/profile", {"name": "Asha R", "phone": "+91 20 5555 0101"}).json()
    assert (updated["name"], updated["phone"]) == ("Asha R", "+91 20 5555 0101")
    response = member.call(
        "PATCH", "/account/profile", {"name": "Asha", "phone": "+91 20 5555", "company": "Other"}
    )
    assert response.status_code == 422

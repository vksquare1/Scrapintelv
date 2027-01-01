from datetime import UTC, datetime, timedelta

from app.models import PublicLot


def test_publication_requires_explicit_consent_and_current_version(portal, seller, buyer):
    lot = seller.add_lot()
    path = f"/public/lots/{lot['id']}"
    anonymous = portal.browser()
    assert anonymous.get("/public/lots").json()["total"] == 0
    assert anonymous.get(path).status_code == 404
    assert buyer.post(f"/my/lots/{lot['id']}/public").status_code == 403
    assert seller.post(f"/my/lots/{lot['id']}/public").status_code == 200
    response = anonymous.get(path)
    assert response.status_code == 200
    assert not {"email", "phone", "spec", "registration", "photo_id"} & response.json().keys()
    assert anonymous.get("/public/lots?metal=Copper&min_kg=20000").json()["total"] == 1
    assert anonymous.get("/public/lots?min_kg=999999").json()["total"] == 0
    assert anonymous.get("/public/lots?metal=Zinc").json()["total"] == 0
    with portal.database.writer() as db:
        publication = db.get(PublicLot, lot["id"])
        publication.confirmed_at -= timedelta(days=31)
        db.commit()
    assert anonymous.get(path).status_code == 404
    assert seller.post(f"/my/lots/{lot['id']}/public").status_code == 200
    assert anonymous.get(path).status_code == 200
    assert seller.call("DELETE", f"/my/lots/{lot['id']}/public").status_code == 200
    assert anonymous.get(path).status_code == 404


def test_requirement_crud_and_tenant_isolation(portal, admin, buyer, seller):
    date = (datetime.now(UTC).date() + timedelta(days=30)).isoformat()
    data = {
        "metal": "Copper",
        "grade": "Millberry",
        "quantity_kg": 10000,
        "contamination": "2%",
        "destination": "Mumbai",
        "needed_by": date,
        "public": True,
    }
    anonymous = portal.browser()
    assert anonymous.post("/requirements", data).status_code == 401
    assert seller.post("/requirements", data).status_code == 403
    response = buyer.post("/requirements", data)
    assert response.status_code == 201, response.text
    item = response.json()
    assert anonymous.get("/public/requirements").json()["total"] == 1
    assert seller.get("/requirements").json()["total"] == 1
    assert "buyer_id" not in anonymous.get("/public/requirements").json()["items"][0]
    other = portal.browser().trader("other-buyer@example.com", "buyer", admin)
    path = f"/requirements/{item['id']}"
    assert other.get("/requirements").json()["total"] == 0
    assert other.call("PUT", path, data | {"version": item["version"]}).status_code == 404
    assert other.get(f"{path}/matches").status_code == 404
    lot = seller.add_lot()
    assert buyer.get(f"{path}/matches").json()[0]["id"] == lot["id"]
    assert buyer.call("PUT", path, data | {"status": "paused", "version": item["version"]}).status_code == 200
    assert anonymous.get("/public/requirements").json()["total"] == 0
    assert buyer.call("PUT", path, data | {"version": item["version"]}).status_code == 409
    assert buyer.get(f"{path}/matches").json() == []

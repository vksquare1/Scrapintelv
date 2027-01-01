def test_trade_import_is_admin_only_and_deduplicated(admin, buyer, portal):
    data = {
        "reporter": "Germany",
        "flow": "Exports",
        "partner": "India",
        "rows": [
            {"hs": "7902", "period": "2023-01-01", "net_weight_kg": 12345},
            {"hs": "7902", "period": "2023-03-01", "net_weight_kg": 0},
        ],
    }
    assert buyer.post("/admin/trade/import", data).status_code == 403
    assert admin.post("/admin/trade/import", data).json()["inserted"] == 2
    assert admin.post("/admin/trade/import", data).json()["unchanged"] == 2
    rows = portal.browser().get("/public/trade?hs=7902").json()["items"]
    assert [row["tonnes"] for row in rows] == [12.345, None, 0]
    assert admin.post("/admin/trade/import", data | {"rows": data["rows"] * 2}).status_code == 422
    assert admin.post("/admin/trade/import", data | {"partner": "France"}).status_code == 422
    assert (
        admin.post("/admin/trade/import", data | {"rows": [data["rows"][0] | {"hs": "7204"}]}).status_code
        == 422
    )
    revised = {"rows": [data["rows"][0] | {"net_weight_kg": 20000}]}
    assert admin.post("/admin/trade/import", data | revised).json()["revised"] == 1
    assert portal.browser().get("/public/trade").json()["items"][0]["tonnes"] == 20

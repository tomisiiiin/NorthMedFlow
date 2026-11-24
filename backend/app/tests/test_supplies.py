from fastapi.testclient import TestClient


def test_create_supply_returns_created_supply(client: TestClient):
    response = client.post(
        "/supplies/",
        json={
            "name": "Surgical Gloves",
            "category": "PPE",
            "unit": "box",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Surgical Gloves"
    assert data["category"] == "PPE"
    assert data["unit"] == "box"
    assert data["illness_category"] is None
    assert "id" in data
    assert "created_at" in data


def test_create_supply_with_illness_category(client: TestClient):
    response = client.post(
        "/supplies/",
        json={
            "name": "Chemo Tablets",
            "category": "Medication",
            "unit": "bottle",
            "illness_category": "oncology",
        },
    )

    assert response.status_code == 201
    assert response.json()["illness_category"] == "oncology"


def test_create_supply_rejects_an_unknown_illness_category(client: TestClient):
    response = client.post(
        "/supplies/",
        json={"name": "Chemo Tablets", "category": "Medication", "unit": "bottle", "illness_category": "flu"},
    )

    assert response.status_code == 422


def test_list_supplies_returns_supplies_alphabetically(client: TestClient):
    client.post(
        "/supplies/",
        json={
            "name": "Zinc Tablets",
            "category": "Medicine",
            "unit": "bottle",
        },
    )
    client.post(
        "/supplies/",
        json={
            "name": "Bandages",
            "category": "Wound Care",
            "unit": "pack",
        },
    )

    response = client.get("/supplies/")

    assert response.status_code == 200
    names = [item["name"] for item in response.json()]
    assert names == sorted(names)


def test_get_supply_returns_existing_supply(client: TestClient):
    created = client.post(
        "/supplies/",
        json={
            "name": "Face Masks",
            "category": "PPE",
            "unit": "box",
        },
    )
    assert created.status_code == 201
    supply_id = created.json()["id"]

    response = client.get(f"/supplies/{supply_id}")

    assert response.status_code == 200
    assert response.json()["id"] == supply_id
    assert response.json()["name"] == "Face Masks"


def test_get_missing_supply_returns_404(client: TestClient):
    response = client.get(
        "/supplies/00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Supply not found."


def test_update_supply_changes_fields(client: TestClient):
    created = client.post(
        "/supplies/",
        json={
            "name": "Cotton Rolls",
            "category": "Wound Care",
            "unit": "pack",
        },
    )
    assert created.status_code == 201
    supply_id = created.json()["id"]

    response = client.put(
        f"/supplies/{supply_id}",
        json={"name": "Sterile Cotton Rolls"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Sterile Cotton Rolls"
    assert response.json()["category"] == "Wound Care"


def test_update_missing_supply_returns_404(client: TestClient):
    response = client.put(
        "/supplies/00000000-0000-0000-0000-000000000001",
        json={"name": "Updated Supply"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Supply not found."


def test_update_supply_with_empty_body_returns_400(client: TestClient):
    created = client.post(
        "/supplies/",
        json={
            "name": "Gauze",
            "category": "Wound Care",
            "unit": "roll",
        },
    )
    assert created.status_code == 201
    supply_id = created.json()["id"]

    response = client.put(f"/supplies/{supply_id}", json={})

    assert response.status_code == 400
    assert response.json()["detail"] == "Provide at least one field to update."


def test_delete_supply_returns_204(client: TestClient):
    created = client.post(
        "/supplies/",
        json={
            "name": "Disposable Aprons",
            "category": "PPE",
            "unit": "pack",
        },
    )
    assert created.status_code == 201
    supply_id = created.json()["id"]

    response = client.delete(f"/supplies/{supply_id}")

    assert response.status_code == 204
    assert response.content == b""

    get_response = client.get(f"/supplies/{supply_id}")
    assert get_response.status_code == 404


def test_delete_missing_supply_returns_404(client: TestClient):
    response = client.delete(
        "/supplies/00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Supply not found."


def test_create_supply_rejects_missing_required_fields(client: TestClient):
    response = client.post(
        "/supplies/",
        json={"name": "Bandages"},
    )

    assert response.status_code == 422

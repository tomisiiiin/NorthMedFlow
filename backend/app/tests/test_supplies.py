
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_create_supply_returns_created_supply():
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
    assert "id" in data
    assert "created_at" in data


def test_list_supplies_returns_supplies_alphabetically():
    client.post(
        "/supplies/",
        json={"name": "Zinc Tablets", "category": "Medicine", "unit": "bottle"},
    )
    client.post(
        "/supplies/",
        json={"name": "Bandages", "category": "Wound Care", "unit": "pack"},
    )

    response = client.get("/supplies/")

    assert response.status_code == 200
    names = [item["name"] for item in response.json()]
    assert names == sorted(names)


def test_get_supply_returns_existing_supply():
    created = client.post(
        "/supplies/",
        json={"name": "Face Masks", "category": "PPE", "unit": "box"},
    )
    supply_id = created.json()["id"]

    response = client.get(f"/supplies/{supply_id}")

    assert response.status_code == 200
    assert response.json()["id"] == supply_id
    assert response.json()["name"] == "Face Masks"


def test_get_missing_supply_returns_404():
    response = client.get("/supplies/00000000-0000-0000-0000-000000000001")

    assert response.status_code == 404
    assert response.json()["detail"] == "Supply not found."


def test_update_supply_changes_fields():
    created = client.post(
        "/supplies/",
        json={"name": "Cotton Rolls", "category": "Wound Care", "unit": "pack"},
    )
    supply_id = created.json()["id"]

    response = client.put(
        f"/supplies/{supply_id}",
        json={"name": "Sterile Cotton Rolls"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Sterile Cotton Rolls"
    assert response.json()["category"] == "Wound Care"


def test_update_missing_supply_returns_404():
    response = client.put(
        "/supplies/00000000-0000-0000-0000-000000000001",
        json={"name": "Updated Supply"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Supply not found."


def test_update_supply_with_empty_body_returns_400():
    created = client.post(
        "/supplies/",
        json={"name": "Gauze", "category": "Wound Care", "unit": "roll"},
    )
    supply_id = created.json()["id"]

    response = client.put(f"/supplies/{supply_id}", json={})

    assert response.status_code == 400
    assert response.json()["detail"] == "Provide at least one field to update."


def test_delete_supply_returns_204():
    created = client.post(
        "/supplies/",
        json={"name": "Disposable Aprons", "category": "PPE", "unit": "pack"},
    )
    supply_id = created.json()["id"]

    response = client.delete(f"/supplies/{supply_id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/supplies/{supply_id}").status_code == 404


def test_delete_missing_supply_returns_404():
    response = client.delete(
        "/supplies/00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Supply not found."


def test_create_supply_rejects_missing_required_fields():
    response = client.post("/supplies/", json={"name": "Bandages"})

    assert response.status_code == 422

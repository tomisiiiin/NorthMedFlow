
def create_facility(client):
    response = client.post(
        "/communities/",
        json={
            "name": "Test Health Centre",
            "community": "Test Community",
            "province_territory": "Nunavut",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_supply(client):
    response = client.post(
        "/supplies/",
        json={
            "name": "Test Medical Gloves",
            "category": "PPE",
            "unit": "box",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_inventory_record(client, quantity=10, reorder_point=5):
    facility_id = create_facility(client)
    product_id = create_supply(client)

    response = client.post(
        "/inventory/",
        json={
            "facility_id": facility_id,
            "product_id": product_id,
            "quantity_on_hand": quantity,
            "reorder_point": reorder_point,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_create_inventory_returns_created_record(client):
    record = create_inventory_record(client)

    assert record["quantity_on_hand"] == 10
    assert record["reorder_point"] == 5
    assert record["facility_id"]
    assert record["product_id"]
    assert record["id"]
    assert record["updated_at"]


def test_list_inventory_returns_records(client):
    create_inventory_record(client)

    response = client.get("/inventory/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["quantity_on_hand"] == 10


def test_get_inventory_returns_existing_record(client):
    record = create_inventory_record(client)

    response = client.get(f"/inventory/{record['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == record["id"]


def test_get_missing_inventory_returns_404(client):
    response = client.get(
        "/inventory/00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Inventory record not found."


def test_update_inventory_changes_quantity(client):
    record = create_inventory_record(client)

    response = client.put(
        f"/inventory/{record['id']}",
        json={"quantity_on_hand": 25},
    )

    assert response.status_code == 200
    assert response.json()["quantity_on_hand"] == 25
    assert response.json()["reorder_point"] == 5


def test_update_missing_inventory_returns_404(client):
    response = client.put(
        "/inventory/00000000-0000-0000-0000-000000000001",
        json={"quantity_on_hand": 25},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Inventory record not found."


def test_update_inventory_with_empty_body_returns_400(client):
    record = create_inventory_record(client)

    response = client.put(f"/inventory/{record['id']}", json={})

    assert response.status_code == 400
    assert response.json()["detail"] == "Provide at least one field to update."


def test_update_inventory_with_null_quantity_returns_422(client):
    record = create_inventory_record(client)

    response = client.put(
        f"/inventory/{record['id']}",
        json={"quantity_on_hand": None},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "quantity_on_hand cannot be null."


def test_create_inventory_with_negative_quantity_returns_422(client):
    facility_id = create_facility(client)
    product_id = create_supply(client)

    response = client.post(
        "/inventory/",
        json={
            "facility_id": facility_id,
            "product_id": product_id,
            "quantity_on_hand": -1,
            "reorder_point": 5,
        },
    )

    assert response.status_code == 422


def test_create_duplicate_inventory_returns_409(client):
    record = create_inventory_record(client)

    response = client.post(
        "/inventory/",
        json={
            "facility_id": record["facility_id"],
            "product_id": record["product_id"],
            "quantity_on_hand": 20,
            "reorder_point": 5,
        },
    )

    assert response.status_code == 409


def test_create_inventory_with_missing_facility_returns_409(client):
    product_id = create_supply(client)

    response = client.post(
        "/inventory/",
        json={
            "facility_id": "00000000-0000-0000-0000-000000000001",
            "product_id": product_id,
            "quantity_on_hand": 10,
            "reorder_point": 5,
        },
    )

    assert response.status_code == 409


def test_delete_inventory_returns_204(client):
    record = create_inventory_record(client)

    response = client.delete(f"/inventory/{record['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/inventory/{record['id']}").status_code == 404


def test_delete_missing_inventory_returns_404(client):
    response = client.delete(
        "/inventory/00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Inventory record not found."

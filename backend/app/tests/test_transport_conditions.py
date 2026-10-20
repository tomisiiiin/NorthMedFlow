
import uuid

from app.models import Shipment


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


def create_shipment(client, db_session):
    facility_id = create_facility(client)

    shipment = Shipment(
        id=uuid.uuid4(),
        facility_id=uuid.UUID(facility_id),
        status="planned",
    )

    db_session.add(shipment)
    db_session.commit()
    db_session.refresh(shipment)

    return str(shipment.id)


def create_transport_condition(client, db_session):
    shipment_id = create_shipment(client, db_session)

    response = client.post(
        "/transport-conditions/",
        json={
            "shipment_id": shipment_id,
            "transport_mode": "air",
            "route": "Iqaluit to Rankin Inlet",
            "available": True,
            "delay_hours": 0,
        },
    )

    assert response.status_code == 201
    return response.json()


def test_create_transport_condition_returns_created_record(client, db_session):
    condition = create_transport_condition(client, db_session)

    assert condition["transport_mode"] == "air"
    assert condition["route"] == "Iqaluit to Rankin Inlet"
    assert condition["available"] is True
    assert condition["delay_hours"] == 0
    assert condition["shipment_id"]
    assert condition["id"]
    assert condition["observed_at"]


def test_list_transport_conditions_returns_records(client, db_session):
    create_transport_condition(client, db_session)

    response = client.get("/transport-conditions/")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_transport_condition_returns_existing_record(client, db_session):
    condition = create_transport_condition(client, db_session)

    response = client.get(f"/transport-conditions/{condition['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == condition["id"]


def test_get_missing_transport_condition_returns_404(client):
    response = client.get(
        "/transport-conditions/"
        "00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Transport condition not found."


def test_update_transport_condition_changes_route(client, db_session):
    condition = create_transport_condition(client, db_session)

    response = client.put(
        f"/transport-conditions/{condition['id']}",
        json={"route": "Iqaluit to Cambridge Bay"},
    )

    assert response.status_code == 200
    assert response.json()["route"] == "Iqaluit to Cambridge Bay"
    assert response.json()["transport_mode"] == "air"


def test_update_missing_transport_condition_returns_404(client):
    response = client.put(
        "/transport-conditions/"
        "00000000-0000-0000-0000-000000000001",
        json={"route": "Updated route"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Transport condition not found."


def test_update_transport_condition_with_empty_body_returns_400(client, db_session):
    condition = create_transport_condition(client, db_session)

    response = client.put(
        f"/transport-conditions/{condition['id']}",
        json={},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Provide at least one field to update."


def test_update_transport_condition_with_null_route_returns_422(client, db_session):
    condition = create_transport_condition(client, db_session)

    response = client.put(
        f"/transport-conditions/{condition['id']}",
        json={"route": None},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "route cannot be null."


def test_create_transport_condition_rejects_invalid_mode(client, db_session):
    shipment_id = create_shipment(client, db_session)

    response = client.post(
        "/transport-conditions/",
        json={
            "shipment_id": shipment_id,
            "transport_mode": "train",
            "route": "Test route",
        },
    )

    assert response.status_code == 422


def test_create_transport_condition_rejects_negative_delay(client, db_session):
    shipment_id = create_shipment(client, db_session)

    response = client.post(
        "/transport-conditions/",
        json={
            "shipment_id": shipment_id,
            "transport_mode": "air",
            "route": "Test route",
            "delay_hours": -2,
        },
    )

    assert response.status_code == 422


def test_create_transport_condition_with_missing_shipment_returns_409(client):
    response = client.post(
        "/transport-conditions/",
        json={
            "shipment_id": "00000000-0000-0000-0000-000000000001",
            "transport_mode": "air",
            "route": "Test route",
        },
    )

    assert response.status_code == 409


def test_delete_transport_condition_returns_204(client, db_session):
    condition = create_transport_condition(client, db_session)

    response = client.delete(
        f"/transport-conditions/{condition['id']}"
    )

    assert response.status_code == 204
    assert response.content == b""
    assert (
        client.get(
            f"/transport-conditions/{condition['id']}"
        ).status_code
        == 404
    )


def test_delete_missing_transport_condition_returns_404(client):
    response = client.delete(
        "/transport-conditions/"
        "00000000-0000-0000-0000-000000000001"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Transport condition not found."

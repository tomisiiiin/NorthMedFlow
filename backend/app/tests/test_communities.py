
from uuid import uuid4


def community_payload(**overrides):
    payload = {
        "name": "Test Health Centre",
        "community": "Test Community",
        "province_territory": "Nunavut",
        "latitude": 63.7467,
        "longitude": -68.5167,
    }
    payload.update(overrides)
    return payload


def test_create_community(client):
    response = client.post("/communities/", json=community_payload())

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Health Centre"
    assert data["community"] == "Test Community"
    assert data["province_territory"] == "Nunavut"
    assert data["id"]


def test_list_communities(client):
    client.post("/communities/", json=community_payload())

    response = client.get("/communities/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["community"] == "Test Community"


def test_get_community(client):
    created = client.post(
        "/communities/", json=community_payload()
    ).json()

    response = client.get(f"/communities/{created['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_missing_community_returns_404(client):
    response = client.get(f"/communities/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Community not found."


def test_update_community(client):
    created = client.post(
        "/communities/", json=community_payload()
    ).json()

    response = client.put(
        f"/communities/{created['id']}",
        json={"community": "Updated Community"},
    )

    assert response.status_code == 200
    assert response.json()["community"] == "Updated Community"
    assert response.json()["name"] == "Test Health Centre"


def test_update_missing_community_returns_404(client):
    response = client.put(
        f"/communities/{uuid4()}",
        json={"community": "Updated Community"},
    )

    assert response.status_code == 404


def test_empty_update_returns_400(client):
    created = client.post(
        "/communities/", json=community_payload()
    ).json()

    response = client.put(
        f"/communities/{created['id']}",
        json={},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Provide at least one field to update."


def test_delete_community(client):
    created = client.post(
        "/communities/", json=community_payload()
    ).json()

    response = client.delete(f"/communities/{created['id']}")

    assert response.status_code == 204
    assert response.content == b""

    missing = client.get(f"/communities/{created['id']}")
    assert missing.status_code == 404


def test_delete_missing_community_returns_404(client):
    response = client.delete(f"/communities/{uuid4()}")

    assert response.status_code == 404


def test_create_community_rejects_empty_required_field(client):
    payload = community_payload(name="")

    response = client.post("/communities/", json=payload)

    assert response.status_code == 422

from pathlib import Path

import pytest

def register_user(client, phone, name="Farmer", village="Harohalli"):
    resp = client.post("/api/auth/register", json={
        "full_name": name,
        "phone_number": phone,
        "village": village,
        "district": "Ramanagara",
        "password": "password123",
        "confirm_password": "password123"
    })
    assert resp.status_code == 201
    return resp.json()["access_token"]


def test_unauthenticated_cannot_create_equipment(client):
    """Test 5: Unauthenticated users cannot create equipment listings."""
    payload = {
        "name": "Mahindra 575 DI Tractor",
        "category": "Tractor",
        "village": "Harohalli",
        "district": "Ramanagara",
        "rental_price": 800.0,
        "pricing_unit": "per hour",
        "operator_included": True,
        "fuel_terms": "Farmer provides fuel",
        "transportation_terms": "Delivery available",
        "service_area": "Nearby villages"
    }
    response = client.post("/api/equipment", json=payload)
    assert response.status_code == 401


def test_authenticated_can_create_equipment(client):
    """Test 6: Authenticated users can create equipment listings."""
    token = register_user(client, "9845990011", name="Raju", village="Harohalli")
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "name": "Mahindra 575 DI Tractor",
        "category": "Tractor",
        "description": "Powerful 45 HP tractor in excellent condition.",
        "village": "Harohalli",
        "district": "Ramanagara",
        "rental_price": 800.0,
        "pricing_unit": "per hour",
        "operator_included": True,
        "fuel_terms": "Farmer provides fuel",
        "transportation_terms": "Delivery within 15 km",
        "service_area": "Harohalli and Bidadi"
    }
    response = client.post("/api/equipment", headers=headers, json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Mahindra 575 DI Tractor"
    assert data["rental_price"] == 800.0
    assert data["is_active"] is True


def test_user_cannot_modify_another_users_listing(client):
    """Test 7: Users cannot modify or delete another user's listing."""
    # Farmer 1 creates equipment
    token1 = register_user(client, "9845990022", name="Farmer One", village="Bidadi")
    headers1 = {"Authorization": f"Bearer {token1}"}
    create_resp = client.post("/api/equipment", headers=headers1, json={
        "name": "Shaktiman Rotavator",
        "category": "Rotavator",
        "village": "Bidadi",
        "district": "Ramanagara",
        "rental_price": 900.0,
        "pricing_unit": "per hour",
        "operator_included": True,
        "fuel_terms": "Included",
        "transportation_terms": "Tractor hitch",
        "service_area": "Bidadi"
    })
    assert create_resp.status_code == 201
    equipment_id = create_resp.json()["id"]

    # Farmer 2 tries to edit Farmer 1's equipment
    token2 = register_user(client, "9845990033", name="Farmer Two", village="Magadi")
    headers2 = {"Authorization": f"Bearer {token2}"}

    update_resp = client.put(f"/api/equipment/{equipment_id}", headers=headers2, json={
        "name": "Hacked Equipment Name",
        "rental_price": 100.0
    })
    assert update_resp.status_code == 403
    assert "not authorized" in update_resp.json()["detail"].lower()

    # Farmer 2 tries to delete Farmer 1's equipment
    delete_resp = client.delete(f"/api/equipment/{equipment_id}", headers=headers2)
    assert delete_resp.status_code == 403
    assert "not authorized" in delete_resp.json()["detail"].lower()


def test_equipment_search_by_village_and_category(client):
    """Test 8: Equipment can be searched by cross-village and category filters."""
    # Register owner in Kanakapura
    token = register_user(client, "9845990044", name="Kanakapura Owner", village="Kanakapura")
    headers = {"Authorization": f"Bearer {token}"}

    client.post("/api/equipment", headers=headers, json={
        "name": "Paddy Combine Harvester",
        "category": "Harvester",
        "village": "Kanakapura",
        "district": "Ramanagara",
        "rental_price": 2500.0,
        "pricing_unit": "per hour",
        "operator_included": True,
        "fuel_terms": "Included",
        "transportation_terms": "Trailer transport",
        "service_area": "All taluk villages"
    })

    client.post("/api/equipment", headers=headers, json={
        "name": "Heavy Power Sprayer",
        "category": "Sprayer",
        "village": "Kanakapura",
        "district": "Ramanagara",
        "rental_price": 500.0,
        "pricing_unit": "per acre",
        "operator_included": False,
        "fuel_terms": "Petrol",
        "transportation_terms": "Pickup",
        "service_area": "Kanakapura"
    })

    # Search by category Harvester
    resp_cat = client.get("/api/equipment?category=Harvester")
    assert resp_cat.status_code == 200
    items = resp_cat.json()
    assert len(items) >= 1
    assert any(i["category"] == "Harvester" for i in items)

    # Search by village Kanakapura
    resp_vil = client.get("/api/equipment?village=Kanakapura")
    assert resp_vil.status_code == 200
    items_vil = resp_vil.json()
    assert len(items_vil) >= 2
    assert all("kanakapura" in i["village"].lower() for i in items_vil)

    # Search non-existent village
    resp_none = client.get("/api/equipment?village=NonExistentVillage123")
    assert resp_none.status_code == 200
    assert len(resp_none.json()) == 0

    # Ensure public owner display does not expose phone number
    assert items_vil[0]["owner"]["phone_number"] is None


def _upload_path(url):
    return Path(__file__).resolve().parent.parent / "static" / "uploads" / Path(url).name


def test_uploaded_photo_is_served_and_used_by_listing(client):
    """Owner uploads a photo while listing; the listing stores/serves that
    exact photo (no pasted URL, no stock fallback)."""
    token = register_user(client, "9845997766", name="Upload Farmer", village="Magadi")
    headers = {"Authorization": f"Bearer {token}"}
    image_bytes = b"\x89PNG\r\n\x1a\n-fake-png-bytes-for-test-"

    upload = client.post(
        "/api/equipment/upload-image", headers=headers,
        files={"file": ("my-tractor.png", image_bytes, "image/png")})
    assert upload.status_code == 200
    url = upload.json()["url"]
    assert url.startswith("/static/uploads/")
    uploaded_file = _upload_path(url)
    try:
        # The uploaded file itself is served back byte-for-byte
        served = client.get(url)
        assert served.status_code == 200
        assert served.content == image_bytes

        # A listing created with that URL shows the uploaded photo
        payload = {
            "name": "Uploaded Photo Tractor",
            "category": "Tractor",
            "village": "Magadi",
            "district": "Ramanagara",
            "rental_price": 900.0,
            "pricing_unit": "per hour",
            "operator_included": False,
            "fuel_terms": "Farmer provides fuel",
            "transportation_terms": "Pickup",
            "service_area": "Nearby villages",
            "image_url": url,
        }
        created = client.post("/api/equipment", json=payload, headers=headers)
        assert created.status_code == 201
        assert created.json()["image_url"] == url

        detail = client.get(f"/api/equipment/{created.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["image_url"] == url
    finally:
        if uploaded_file.exists():
            uploaded_file.unlink()


def test_photo_upload_requires_auth_and_image_type(client):
    """Uploads need a signed-in farmer and an image file."""
    unauth = client.post(
        "/api/equipment/upload-image",
        files={"file": ("x.png", b"1234", "image/png")})
    assert unauth.status_code == 401

    token = register_user(client, "9845997767", name="Upload Guard", village="Magadi")
    headers = {"Authorization": f"Bearer {token}"}
    bad_type = client.post(
        "/api/equipment/upload-image", headers=headers,
        files={"file": ("notes.txt", b"hello", "text/plain")})
    assert bad_type.status_code == 400

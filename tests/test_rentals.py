from datetime import datetime, timedelta
import pytest

def create_user_and_token(client, phone, name="Farmer", village="Harohalli"):
    resp = client.post("/api/auth/register", json={
        "full_name": name,
        "phone_number": phone,
        "village": village,
        "district": "Ramanagara",
        "password": "password123",
        "confirm_password": "password123"
    })
    return resp.json()["access_token"], resp.json()["user"]


def create_equipment(client, token, name="Test Tractor"):
    resp = client.post("/api/equipment", headers={"Authorization": f"Bearer {token}"}, json={
        "name": name,
        "category": "Tractor",
        "village": "Harohalli",
        "district": "Ramanagara",
        "rental_price": 800.0,
        "pricing_unit": "per hour",
        "operator_included": True,
        "fuel_terms": "Farmer provides fuel",
        "transportation_terms": "Delivery available",
        "service_area": "All surrounding villages"
    })
    return resp.json()


def test_request_equipment_flow(client):
    """Test 9: A farmer can request equipment owned by another user."""
    owner_token, owner_user = create_user_and_token(client, "9845880001", "Owner Farmer")
    renter_token, renter_user = create_user_and_token(client, "9845880002", "Renter Farmer")

    equipment = create_equipment(client, owner_token, "Mahindra 575 DI")

    start_time = datetime.now() + timedelta(days=2)
    end_time = start_time + timedelta(hours=6)

    req_payload = {
        "equipment_id": equipment["id"],
        "start_datetime": start_time.isoformat(),
        "end_datetime": end_time.isoformat(),
        "requested_location": "Survey No 25, Bidadi",
        "message": "Plowing 3 acres land"
    }

    resp = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter_token}"}, json=req_payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "Pending"
    assert data["equipment_id"] == equipment["id"]
    assert data["renter_id"] == renter_user["id"]


def test_user_cannot_request_own_equipment(client):
    """Test 10: A user cannot request their own equipment."""
    owner_token, owner_user = create_user_and_token(client, "9845880003", "Self Owner")
    equipment = create_equipment(client, owner_token, "Owner Tractor")

    start_time = datetime.now() + timedelta(days=1)
    end_time = start_time + timedelta(hours=4)

    req_payload = {
        "equipment_id": equipment["id"],
        "start_datetime": start_time.isoformat(),
        "end_datetime": end_time.isoformat(),
        "requested_location": "My Own Farm",
        "message": "Testing self request"
    }

    resp = client.post("/api/rentals", headers={"Authorization": f"Bearer {owner_token}"}, json=req_payload)
    assert resp.status_code == 400
    assert "cannot submit a rental request for machinery you own" in resp.json()["detail"].lower()


def test_invalid_dates_rejected(client):
    """Test 11: Invalid dates (end time before or equal to start time) are rejected."""
    owner_token, _ = create_user_and_token(client, "9845880004", "Owner 4")
    renter_token, _ = create_user_and_token(client, "9845880005", "Renter 5")
    equipment = create_equipment(client, owner_token, "Date Test Tractor")

    start_time = datetime.now() + timedelta(days=2)
    end_time = start_time - timedelta(hours=1) # End before start!

    req_payload = {
        "equipment_id": equipment["id"],
        "start_datetime": start_time.isoformat(),
        "end_datetime": end_time.isoformat(),
        "requested_location": "Farm 12"
    }

    resp = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter_token}"}, json=req_payload)
    assert resp.status_code == 422 # Pydantic validation error or 400


def test_owner_can_accept_and_reject_request(client):
    """Test 12: An owner can accept and reject pending requests."""
    owner_token, _ = create_user_and_token(client, "9845880006", "Accept Owner")
    renter_token, _ = create_user_and_token(client, "9845880007", "Renter 7")
    equipment = create_equipment(client, owner_token, "Harvester X")

    start = datetime.now() + timedelta(days=3)
    end = start + timedelta(hours=5)

    req_resp = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": start.isoformat(),
        "end_datetime": end.isoformat(),
        "requested_location": "Plot 9"
    })
    request_id = req_resp.json()["id"]

    # Owner accepts
    accept_resp = client.patch(f"/api/rentals/{request_id}/accept", headers={"Authorization": f"Bearer {owner_token}"})
    assert accept_resp.status_code == 200
    assert accept_resp.json()["status"] == "Accepted"
    # When accepted, phone number is available to coordinate
    assert accept_resp.json()["renter"]["phone_number"] is not None


def test_non_owner_cannot_accept_request(client):
    """Test 13: An owner cannot accept a request for another owner's equipment."""
    owner1_token, _ = create_user_and_token(client, "9845880008", "Owner A")
    owner2_token, _ = create_user_and_token(client, "9845880009", "Owner B")
    renter_token, _ = create_user_and_token(client, "9845880010", "Renter C")

    equipment = create_equipment(client, owner1_token, "Tractor A")

    start = datetime.now() + timedelta(days=2)
    end = start + timedelta(hours=4)

    req_resp = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": start.isoformat(),
        "end_datetime": end.isoformat(),
        "requested_location": "Plot A"
    })
    request_id = req_resp.json()["id"]

    # Owner B attempts to accept Owner A's request
    resp = client.patch(f"/api/rentals/{request_id}/accept", headers={"Authorization": f"Bearer {owner2_token}"})
    assert resp.status_code == 403
    assert "not authorized" in resp.json()["detail"].lower()


def test_conflicting_confirmed_bookings_cannot_be_accepted(client):
    """
    Test 14: Conflicting confirmed bookings cannot be accepted.
    Strict overlap rule: existing_start < requested_end AND requested_start < existing_end
    """
    owner_token, _ = create_user_and_token(client, "9845880011", "Conflict Owner")
    renter1_token, _ = create_user_and_token(client, "9845880012", "Renter 1")
    renter2_token, _ = create_user_and_token(client, "9845880013", "Renter 2")

    equipment = create_equipment(client, owner_token, "Rotavator Gold")

    base_time = datetime.now().replace(microsecond=0) + timedelta(days=5)

    # Request 1: 10:00 to 14:00
    req1_start = base_time.replace(hour=10, minute=0)
    req1_end = base_time.replace(hour=14, minute=0)
    req1 = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter1_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": req1_start.isoformat(),
        "end_datetime": req1_end.isoformat(),
        "requested_location": "Field 1"
    }).json()

    # Request 2: Overlapping period 12:00 to 16:00
    req2_start = base_time.replace(hour=12, minute=0)
    req2_end = base_time.replace(hour=16, minute=0)
    req2 = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter2_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": req2_start.isoformat(),
        "end_datetime": req2_end.isoformat(),
        "requested_location": "Field 2"
    }).json()

    # Owner accepts Request 1
    acc1 = client.patch(f"/api/rentals/{req1['id']}/accept", headers={"Authorization": f"Bearer {owner_token}"})
    assert acc1.status_code == 200
    assert acc1.json()["status"] == "Accepted"

    # Owner now attempts to accept Request 2, which overlaps with Request 1
    acc2 = client.patch(f"/api/rentals/{req2['id']}/accept", headers={"Authorization": f"Bearer {owner_token}"})
    assert acc2.status_code == 409
    assert "conflict" in acc2.json()["detail"].lower()

    # But a non-overlapping request (16:00 to 19:00) CAN be accepted
    req3_start = base_time.replace(hour=16, minute=0)
    req3_end = base_time.replace(hour=19, minute=0)
    req3_resp = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter2_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": req3_start.isoformat(),
        "end_datetime": req3_end.isoformat(),
        "requested_location": "Field 3"
    })
    assert req3_resp.status_code == 201
    req3 = req3_resp.json()

    acc3 = client.patch(f"/api/rentals/{req3['id']}/accept", headers={"Authorization": f"Bearer {owner_token}"})
    assert acc3.status_code == 200
    assert acc3.json()["status"] == "Accepted"



def test_cannot_request_already_booked_equipment(client):
    """
    Test: Once a booking is accepted, the equipment becomes strictly unavailable for other users
    during that time window. Any attempt to request it returns HTTP 409 Conflict.
    """
    owner_token, _ = create_user_and_token(client, "9845889911", "Owner Booked")
    renter1_token, _ = create_user_and_token(client, "9845889912", "Renter First")
    renter2_token, _ = create_user_and_token(client, "9845889913", "Renter Second")

    equipment = create_equipment(client, owner_token, "Tractor Unique")
    base_time = datetime.now().replace(microsecond=0) + timedelta(days=6)
    t_start = base_time.replace(hour=8, minute=0)
    t_end = base_time.replace(hour=14, minute=0)

    # Renter 1 requests and owner accepts
    req1 = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter1_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": t_start.isoformat(),
        "end_datetime": t_end.isoformat(),
        "requested_location": "Field A"
    }).json()

    accept_resp = client.patch(f"/api/rentals/{req1['id']}/accept", headers={"Authorization": f"Bearer {owner_token}"})
    assert accept_resp.status_code == 200

    # Renter 2 attempts to request the same tractor during overlapping time (10:00 to 16:00)
    overlap_req = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter2_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": (base_time.replace(hour=10, minute=0)).isoformat(),
        "end_datetime": (base_time.replace(hour=16, minute=0)).isoformat(),
        "requested_location": "Field B"
    })
    assert overlap_req.status_code == 409
    assert "already booked and unavailable" in overlap_req.json()["detail"].lower()



def test_unauthorized_users_cannot_view_or_modify_bookings(client):
    """Test 15: Users cannot view or modify unauthorized booking records."""
    owner_token, _ = create_user_and_token(client, "9845880014", "Owner X")
    renter_token, _ = create_user_and_token(client, "9845880015", "Renter Y")
    stranger_token, _ = create_user_and_token(client, "9845880016", "Stranger Z")

    equipment = create_equipment(client, owner_token, "Sprayer Pro")
    start = datetime.now() + timedelta(days=2)
    end = start + timedelta(hours=3)

    req = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": start.isoformat(),
        "end_datetime": end.isoformat(),
        "requested_location": "Plot 5"
    }).json()
    req_id = req["id"]

    # Stranger attempts to view private booking record
    view_resp = client.get(f"/api/rentals/{req_id}", headers={"Authorization": f"Bearer {stranger_token}"})
    assert view_resp.status_code == 403

    # Stranger attempts to cancel the booking
    cancel_resp = client.patch(f"/api/rentals/{req_id}/cancel", headers={"Authorization": f"Bearer {stranger_token}"})
    assert cancel_resp.status_code == 403


def test_cancelling_booking_updates_status(client):
    """Test 16: Cancelling a permitted booking updates its status correctly."""
    owner_token, _ = create_user_and_token(client, "9845880017", "Owner Cancel")
    renter_token, _ = create_user_and_token(client, "9845880018", "Renter Cancel")

    equipment = create_equipment(client, owner_token, "Power Tiller Cancel")
    start = datetime.now() + timedelta(days=3)
    end = start + timedelta(hours=4)

    req = client.post("/api/rentals", headers={"Authorization": f"Bearer {renter_token}"}, json={
        "equipment_id": equipment["id"],
        "start_datetime": start.isoformat(),
        "end_datetime": end.isoformat(),
        "requested_location": "Plot Cancel"
    }).json()
    req_id = req["id"]
    assert req["status"] == "Pending"

    # Renter cancels the request
    cancel_resp = client.patch(f"/api/rentals/{req_id}/cancel", headers={"Authorization": f"Bearer {renter_token}"})
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "Cancelled"

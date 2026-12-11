from datetime import timedelta

import pytest

from app.security import create_access_token

def test_user_registration_success(client):
    """Test 1: User registration succeeds with valid data."""
    payload = {
        "full_name": "Ramesh Kumar",
        "phone_number": "9845112233",
        "village": "Harohalli",
        "district": "Ramanagara",
        "preferred_language": "en",
        "password": "securepassword123",
        "confirm_password": "securepassword123"
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["user"]["full_name"] == "Ramesh Kumar"
    assert data["user"]["phone_number"] == "9845112233"
    assert data["user"]["village"] == "Harohalli"


def test_duplicate_mobile_rejected(client):
    """Test 2: Duplicate mobile numbers are rejected."""
    payload = {
        "full_name": "Suresh Gowda",
        "phone_number": "9845223344",
        "village": "Bidadi",
        "district": "Ramanagara",
        "password": "password123",
        "confirm_password": "password123"
    }
    resp1 = client.post("/api/auth/register", json=payload)
    assert resp1.status_code == 201

    # Attempt registration with identical mobile number
    payload_dup = payload.copy()
    payload_dup["full_name"] = "Suresh Second Account"
    resp2 = client.post("/api/auth/register", json=payload_dup)
    assert resp2.status_code == 400
    assert "already exists" in resp2.json()["detail"].lower()


def test_login_success_with_valid_credentials(client):
    """Test 3: Login succeeds with valid credentials."""
    # Register first
    client.post("/api/auth/register", json={
        "full_name": "Manjunath K",
        "phone_number": "9845334455",
        "village": "Kanakapura",
        "district": "Ramanagara",
        "password": "mypassword456",
        "confirm_password": "mypassword456"
    })

    # Login
    response = client.post("/api/auth/login", json={
        "phone_number": "9845334455",
        "password": "mypassword456"
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["full_name"] == "Manjunath K"


def test_login_fails_with_invalid_credentials(client):
    """Test 4: Login fails with invalid credentials."""
    # Try logging in with wrong password
    response = client.post("/api/auth/login", json={
        "phone_number": "9845334455",
        "password": "wrongpassword"
    })
    assert response.status_code == 401
    assert "invalid mobile number or password" in response.json()["detail"].lower()

    # Try non-existent phone number
    response2 = client.post("/api/auth/login", json={
        "phone_number": "9999999999",
        "password": "wrongpassword"
    })
    assert response2.status_code == 401


def test_profile_update_and_protection(client):
    """Test updating permitted profile fields."""
    reg = client.post("/api/auth/register", json={
        "full_name": "Anand Rao",
        "phone_number": "9845445566",
        "village": "Magadi",
        "district": "Ramanagara",
        "password": "password789",
        "confirm_password": "password789"
    }).json()

    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Verify /me endpoint
    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["full_name"] == "Anand Rao"

    # Update profile
    up_resp = client.put("/api/auth/profile", headers=headers, json={
        "full_name": "Anand Rao V",
        "village": "Tavarekere"
    })
    assert up_resp.status_code == 200
    assert up_resp.json()["full_name"] == "Anand Rao V"
    assert up_resp.json()["village"] == "Tavarekere"


def test_malformed_token_subject_rejected_with_401(client):
    """A signed token whose sub claim is not an integer is a bad/expired
    session: it must be rejected with 401, never crash with a 500."""
    token = create_access_token({"sub": "not-an-int"})
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_expired_token_rejected_with_401(client):
    """An expired session token is rejected with 401."""
    token = create_access_token({"sub": "1"}, expires_delta=timedelta(minutes=-5))
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401

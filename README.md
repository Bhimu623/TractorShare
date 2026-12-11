# Farmer Equipment Rental (ರೈತ ಸಲಕರಣೆ ಬಾಡಿಗೆ)

A complete, mobile-first community web application built for agricultural equipment discovery and rental coordination across neighboring villages.

---

## 1. Project Vision & The Real-World Problem

Farmers traditionally arrange equipment rentals through local phone calls and village word-of-mouth. While this works within a village, severe bottlenecks occur when:
* Machinery owners in a farmer's village are already busy during critical harvesting/plowing seasons.
* A farmer lacks direct phone contacts with equipment owners in adjacent villages (5–20 km away).
* Comparing rental rates, operator availability, and service locations requires extensive manual calling.

### Main Differentiator
**Cross-Village Agricultural Machinery Discovery and Rental Coordination:**
Farmers can discover equipment outside their immediate village, inspect rental terms, submit requests with non-conflicting time intervals, and directly coordinate farm work.

---

## 2. Core Architecture Principle: One User, Two Capabilities

There are **no separate account types** restricting farmers to only renting or only providing machinery:
* A farmer who owns a tractor can list it for rent to earn income during idle days.
* That exact same registered farmer can rent a combine harvester or sprayer from an owner in a neighboring village.
* All actions (listing machinery, managing bookings, receiving requests, and renting) are available in a single unified account.

---

## 3. Technology Stack

* **Frontend**: Mobile-first, responsive interface built with pure **HTML5, CSS3, and Vanilla JavaScript**.
  * No heavy frontend frameworks (React, Next.js, Vue) required.
  * Agricultural design system featuring forest greens, readable typography, and accessible touch targets (min 48px).
  * Built-in **English and Kannada (ಕನ್ನಡ)** language localization toggle.
* **Backend**: **Python 3.10+ / 3.14** with **FastAPI** for high-performance REST APIs.
* **Database**: **SQLite** with **SQLAlchemy 2.0 ORM** and persistent storage on disk (`farmer_equips.db`).
* **Authentication**: NIST/OWASP-compliant `hashlib.scrypt` password hashing with cryptographic salt and constant-time verification; **PyJWT** session tokens.
* **Testing**: **pytest** with an isolated test database.

---

## 4. Project Structure

```text
FarmerEquips/
├── app/
│   ├── __init__.py           # Package initializer
│   ├── config.py             # Environment configuration & settings
│   ├── database.py           # SQLite engine, sessionmaker, and foreign key PRAGMA
│   ├── models.py             # SQLAlchemy models (User, Equipment, RentalRequest)
│   ├── schemas.py            # Pydantic v2 schemas for request validation & responses
│   ├── security.py           # scrypt password hashing & JWT token functions
│   ├── dependencies.py       # Current user authentication & DB session injection
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── auth.py           # Register, login, profile view/update
│   │   ├── equipment.py      # Cross-village discovery, search, CRUD, authorization
│   │   └── rentals.py        # Rental request lifecycle, overlap conflict detection
│   └── main.py               # FastAPI application entrypoint, CORS, static mounting
├── static/
│   ├── css/
│   │   └── styles.css        # Agricultural design system, cards, modal styles
│   ├── js/
│   │   ├── api.js            # API client service with token handling
│   │   ├── i18n.js           # English & Kannada translations dictionary
│   │   └── app.js            # SPA navigation, modals, and event controller
│   └── index.html            # Mobile-first responsive HTML skeleton
├── tests/
│   ├── __init__.py
│   ├── conftest.py           # Pytest fixtures and isolated in-memory DB setup
│   ├── test_auth.py          # Registration, login, duplicate mobile tests
│   ├── test_equipment.py     # Equipment CRUD, search, and authorization tests
│   ├── test_rentals.py       # Rental lifecycle and conflict overlap tests
│   └── test_persistence.py   # SQLite disk persistence verification
├── seed_data.py              # Development seed script with fictional demonstration data
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variables template
├── .gitignore                # Git ignore rules
└── README.md                 # Complete documentation
```

---

## 5. Database Schema & Entities

The database uses SQLite with foreign key enforcement (`PRAGMA foreign_keys=ON`):

### 1. `users` Table
* `id` (INTEGER, Primary Key)
* `full_name` (VARCHAR(100), Not Null)
* `phone_number` (VARCHAR(20), Unique, Indexed, Not Null) — Mobile number used for sign in.
* `village` (VARCHAR(100), Indexed, Not Null) — Farmer's home village.
* `district` (VARCHAR(100), Indexed, Not Null) — Farmer's district.
* `password_hash` (VARCHAR(255), Not Null) — Cryptographic scrypt hash (`scrypt$<salt>$<hash>`).
* `preferred_language` (VARCHAR(10), Default 'en')
* `created_at`, `updated_at` (DATETIME)

### 2. `equipment` Table
* `id` (INTEGER, Primary Key)
* `owner_id` (INTEGER, Foreign Key referencing `users.id` ON DELETE CASCADE)
* `name` (VARCHAR(150), Not Null) — Machinery brand & model (e.g. *Mahindra 575 DI*).
* `category` (VARCHAR(50), Indexed, Not Null) — *Tractor, Rotavator, Harvester, Sprayer, etc.*
* `description` (TEXT) — Condition, specifications, attached implements.
* `village` (VARCHAR(100), Indexed, Not Null) — Base village where machinery is kept.
* `district` (VARCHAR(100), Indexed, Not Null)
* `rental_price` (FLOAT, Not Null)
* `pricing_unit` (VARCHAR(20), Not Null) — *per hour, per acre, per day*.
* `operator_included` (BOOLEAN, Default False) — Whether a driver/operator is included.
* `fuel_terms` (VARCHAR(200)) — Fuel responsibility terms.
* `transportation_terms` (VARCHAR(200)) — Pickup or delivery radius terms.
* `service_area` (VARCHAR(200)) — Geographical service radius (e.g. *Within 20 km*).
* `image_url` (VARCHAR(500), Nullable)
* `is_active` (BOOLEAN, Default True, Indexed)

### 3. `rental_requests` Table
* `id` (INTEGER, Primary Key)
* `equipment_id` (INTEGER, Foreign Key referencing `equipment.id` ON DELETE CASCADE)
* `renter_id` (INTEGER, Foreign Key referencing `users.id` ON DELETE CASCADE)
* `start_datetime` (DATETIME, Indexed, Not Null)
* `end_datetime` (DATETIME, Indexed, Not Null)
* `requested_location` (VARCHAR(200), Not Null) — Farm plot/village where machinery is needed.
* `message` (TEXT, Nullable) — Note regarding crop or farm work.
* `status` (VARCHAR(20), Indexed, Default 'Pending') — *Pending, Accepted, Rejected, Cancelled, Completed*.
* `created_at`, `updated_at` (DATETIME)

---

## 6. Rental Booking & Conflict Resolution Logic

To prevent double-booking machinery, the backend strictly enforces the interval overlap condition inside database operations:

$$\text{Overlap Condition: } \text{existing\_start} < \text{requested\_end} \quad \text{AND} \quad \text{requested\_start} < \text{existing\_end}$$

1. **Request Creation Availability Check**:
   * A farmer cannot submit a rental request for machinery they own (`renter_id == equipment.owner_id` returns 400 Bad Request).
   * Validates that `end_datetime > start_datetime`.
   * **Strict Availability Enforcement**: If the machinery already has a confirmed (`Accepted`) booking overlapping with the requested period, the request is **immediately rejected with HTTP 409 Conflict** (`"This equipment is already booked and unavailable from ... to ..."`).
   * Prevents a farmer from submitting duplicate pending requests for the same machinery during the same window.
   * If available, newly submitted requests enter status `Pending`.
2. **Owner Acceptance Overlap Guard**:
   * When the machinery owner clicks **Accept**, the backend re-verifies all confirmed bookings for that equipment inside a transaction.
   * If any confirmed booking overlaps with the requested period, acceptance is blocked with **HTTP 409 Conflict**.
   * If no conflict exists, status updates to `Accepted`.
   * Direct contact phone numbers are made visible to both parties for coordination.

3. **Cancellation & Completion**:
   * The requesting farmer can cancel their request while it is `Pending`.
   * Once farm work is finished, either party can mark an accepted booking as `Completed`.

---

## 7. How to Setup and Run Locally (Windows PowerShell)

### Step 1: Open Terminal in Project Directory
```powershell
cd c:\Users\mudnu\OneDrive\Desktop\FarmerEquips
```

### Step 2: (Optional) Create and Activate Virtual Environment
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Step 3: Install Required Dependencies
```powershell
py -m pip install -r requirements.txt
```

### Step 4: Initialize and Seed the Database
Run the demonstration seed script to populate realistic demonstration farmers and machinery across villages:
```powershell
py seed_data.py
```

### Step 5: Start the FastAPI Server
```powershell
py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Step 6: Open in Browser
* **Web Application**: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
* **Interactive API Documentation (Swagger)**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
* **Alternative API Documentation (ReDoc)**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

## 8. Demonstration Accounts

All demo accounts share the password: `farmer123`

| Farmer Name | Mobile Number | Village | District | Listed Machinery |
| :--- | :--- | :--- | :--- | :--- |
| **Basavaraju Gowda** | `9845012345` | Harohalli | Ramanagara | Mahindra 575 DI Tractor, Seed Drill |
| **Ningappa Patil** | `9845023456` | Bidadi | Ramanagara | Shaktiman Rotavator, Power Weeder |
| **Shankarappa Nayak** | `9845034567` | Kanakapura | Ramanagara | Claas Combine Harvester |
| **Mahadevamma Reddy** | `9845045678` | Magadi | Ramanagara | Boom Sprayer, Axial Thresher |

---

## 9. Running Automated Tests

Run the full pytest suite (18 automated tests covering all critical requirements):
```powershell
py -m pytest -v
```

All 18 tests run against an isolated SQLite test database and verify:
1. User registration succeeds.
2. Duplicate mobile numbers are rejected.
3. Login succeeds with valid credentials.
4. Login fails with invalid credentials.
5. Unauthenticated users cannot create equipment listings.
6. Authenticated users can create equipment listings.
7. Users cannot modify another user's listing.
8. Equipment can be searched across villages and categories.
9. A farmer can request equipment owned by another user.
10. A user cannot request their own equipment.
11. Invalid dates (end time before start time) are rejected.
12. An owner can accept and reject pending requests.
13. An owner cannot accept a request for another owner's machinery.
14. Conflicting confirmed bookings are blocked with HTTP 409 Conflict.
15. Unauthorized users cannot view private booking records.
16. Cancelling a permitted booking updates its status correctly.
17. Equipment and booking data persist across SQLite reconnects.

---

## 10. Manual Testing Checklist (Browser Walkthrough)

1. **Home Page & Language Switch**:
   * Navigate to `http://127.0.0.1:8000/`.
   * Click **ಕನ್ನಡ** in the top bar: all UI headings, buttons, and navigation switch to Kannada.
   * Click **English** to switch back.
2. **Cross-Village Discovery**:
   * Click **Find Equipment**.
   * Type `Bidadi` into the Village filter and click **Apply Filters**. Verify only Bidadi machinery appears.
   * Clear the filter, choose Category `Harvester`, and click **Apply Filters**. Verify the Claas Harvester in Kanakapura appears.
3. **Registration & Login**:
   * Click **Sign In**, enter `9845012345` and `farmer123`.
   * The user pill in the header displays `Basavaraju (Harohalli)`.
4. **One User, Two Capabilities**:
   * In the Dashboard under **My Equipment Listings**, see Basavaraju's Tractor and Seed Drill.
   * Go to **Find Equipment**, open Ningappa's *Shaktiman Rotavator (Bidadi)*, click **View Details & Rent**.
   * Pick rental dates and click **Submit Rental Request**.
   * View the request in **Dashboard > Requests Sent**.
5. **Booking Conflict Prevention**:
   * Log out, sign in as Ningappa (`9845023456` / `farmer123`).
   * In **Dashboard > Requests Received**, accept Basavaraju's request.
   * Verify that any overlapping request cannot be accepted and raises a conflict notice.

---

## 11. Known Limitations & Roadmap for Future Iterations

* **SMS OTP Verification**: Mobile numbers are currently validated without an external SMS gateway to eliminate third-party API costs and keep local execution zero-cost.
* **Geographical Distance**: Search uses village and district text matching rather than GPS coordinates. A future version can integrate OpenStreetMap / Nominatim.
* **Online Payments**: Payments are handled directly between farmers upon machinery inspection. Digital escrow or UPI integration can be introduced in a future phase.

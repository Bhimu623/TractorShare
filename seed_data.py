"""
Development Seed Script for Farmer Equipment Rental
Populates the database with realistic demonstration farmers and cross-village machinery listings.
Notice: All phone numbers and farmer profiles are fictional demonstration data.
"""
import sys
from datetime import datetime, timedelta, timezone

# Ensure stdout handles UTF-8 on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from app.database import SessionLocal, Base, engine
from app.models import User, Equipment, RentalRequest, RequestStatus
from app.security import hash_password

def seed_database():
    print("[INIT] Resetting and initializing database tables...")
    # Drop existing tables and recreate cleanly
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        print("[INFO] Creating demonstration farmer accounts...")

        # Common password for demonstration accounts
        demo_pwd = hash_password("farmer123")

        # 4 Fictional Farmers located across neighboring villages in Ramanagara / Bengaluru Rural
        farmers = [
            User(
                full_name="Basavaraju Gowda",
                phone_number="9845012345",
                village="Harohalli",
                district="Ramanagara",
                password_hash=demo_pwd,
                preferred_language="en"
            ),
            User(
                full_name="Ningappa Patil",
                phone_number="9845023456",
                village="Bidadi",
                district="Ramanagara",
                password_hash=demo_pwd,
                preferred_language="kn"
            ),
            User(
                full_name="Shankarappa Nayak",
                phone_number="9845034567",
                village="Kanakapura",
                district="Ramanagara",
                password_hash=demo_pwd,
                preferred_language="en"
            ),
            User(
                full_name="Mahadevamma Reddy",
                phone_number="9845045678",
                village="Magadi",
                district="Ramanagara",
                password_hash=demo_pwd,
                preferred_language="kn"
            )
        ]

        db.add_all(farmers)
        db.commit()

        for f in farmers:
            db.refresh(f)

        print(f"[OK] Created {len(farmers)} farmer accounts.")

        print("[INFO] Creating agricultural machinery listings across villages...")
        equipment_list = [
            # Basavaraju (Harohalli) owns a 50HP Tractor and a Seed Drill
            Equipment(
                owner_id=farmers[0].id,
                name="Mahindra 575 DI (45 HP) Tractor",
                category="Tractor",
                description="Heavy duty 4-cylinder tractor suitable for heavy plowing, wetland puddling, and haulage. Regularly serviced with high fuel efficiency.",
                village="Harohalli",
                district="Ramanagara",
                rental_price=850.0,
                pricing_unit="per hour",
                operator_included=True,
                fuel_terms="Renter supplies diesel or pays actuals",
                transportation_terms="Free delivery within 10 km; ₹25/km for cross-village transit",
                service_area="Harohalli, Bidadi, Kaggalipura, and Kanakapura road",
                image_url="https://images.unsplash.com/photo-1592982537447-7440770cbfc9?auto=format&fit=crop&w=800&q=80",
                is_active=True
            ),
            Equipment(
                owner_id=farmers[0].id,
                name="9-Tyne Cultivator & Seed Drill",
                category="Seed Drill",
                description="Precision automatic seed-cum-fertilizer drill attachment. Ensures even germination and reduces manual labor by 70%.",
                village="Harohalli",
                district="Ramanagara",
                rental_price=400.0,
                pricing_unit="per acre",
                operator_included=False,
                fuel_terms="Attachment only (runs on tractor PTO/linkage)",
                transportation_terms="Pickup from owner's farm in Harohalli or hitch to rented tractor",
                service_area="Any neighboring village within 25 km",
                image_url="https://images.unsplash.com/photo-1589923188900-85dae523342b?auto=format&fit=crop&w=800&q=80",
                is_active=True
            ),

            # Ningappa (Bidadi) owns a Shaktiman Rotavator and a Power Tiller
            Equipment(
                owner_id=farmers[1].id,
                name="Shaktiman Semi-Champion Rotavator (6 ft)",
                category="Rotavator",
                description="Heavy duty multi-speed gearbox rotavator. Ideal for soil preparation for sugarcane, ragi, and maize crops.",
                village="Bidadi",
                district="Ramanagara",
                rental_price=900.0,
                pricing_unit="per hour",
                operator_included=True,
                fuel_terms="Diesel included up to 10 hours",
                transportation_terms="Self-driven with tractor to nearby fields within 15 km",
                service_area="Bidadi, Ramanagara, Harohalli, and Magadi border",
                image_url="https://images.unsplash.com/photo-1627920769842-6887c6df05ca?auto=format&fit=crop&w=800&q=80",
                is_active=True
            ),
            Equipment(
                owner_id=farmers[1].id,
                name="VST Shakti 130 DI Power Weeder / Tiller",
                category="Power Weeder",
                description="Compact 13 HP power tiller for weeding between rows in vegetable patches and mulberry plantations.",
                village="Bidadi",
                district="Ramanagara",
                rental_price=1200.0,
                pricing_unit="per day",
                operator_included=False,
                fuel_terms="Farmer provides fuel (approx 1.2 L/hr)",
                transportation_terms="Can be loaded onto a small goods auto for transport",
                service_area="Bidadi industrial and rural belt",
                image_url="https://images.unsplash.com/photo-1595974482597-4b8da8879bc5?auto=format&fit=crop&w=800&q=80",
                is_active=True
            ),

            # Shankarappa (Kanakapura) owns a Combine Harvester
            Equipment(
                owner_id=farmers[2].id,
                name="Claas Paddy & Multi-Crop Combine Harvester",
                category="Harvester",
                description="Rubber track combine harvester. Easily works in wet paddy fields, cutting, threshing, and cleaning paddy grain in a single pass.",
                village="Kanakapura",
                district="Ramanagara",
                rental_price=2400.0,
                pricing_unit="per hour",
                operator_included=True,
                fuel_terms="Diesel provided by owner (built into hourly charge)",
                transportation_terms="Flat trailer transport coordinated across taluk",
                service_area="Kanakapura, Harohalli, Sathanur, and Channapatna villages",
                image_url="https://images.unsplash.com/photo-1500937386664-56d1dfef3854?auto=format&fit=crop&w=800&q=80",
                is_active=True
            ),

            # Mahadevamma (Magadi) owns an Agricultural Boom Sprayer & Thresher
            Equipment(
                owner_id=farmers[3].id,
                name="Aspee HTP Tractor-Mounted Boom Sprayer (400L)",
                category="Sprayer",
                description="High pressure 400-litre tank with 14-nozzle folding boom. Perfect for mango orchards, pulses, and large field pest control.",
                village="Magadi",
                district="Ramanagara",
                rental_price=700.0,
                pricing_unit="per acre",
                operator_included=True,
                fuel_terms="PTO driven",
                transportation_terms="Pickup or trailer delivery",
                service_area="Magadi, Tavarekere, Nelamangala, and Bidadi",
                image_url="https://images.unsplash.com/photo-1595838796799-633ff8d1e43e?auto=format&fit=crop&w=800&q=80",
                is_active=True
            ),
            Equipment(
                owner_id=farmers[3].id,
                name="Multi-Crop Axial Flow Thresher",
                category="Thresher",
                description="Stationary thresher with grain cleaner and straw blower. High output of 15-20 quintals per hour for ragi and jowar.",
                village="Magadi",
                district="Ramanagara",
                rental_price=1500.0,
                pricing_unit="per day",
                operator_included=False,
                fuel_terms="Electricity connection or generator required",
                transportation_terms="Towable with tractor or pickup truck",
                service_area="Magadi and surrounding 20 km villages",
                image_url="https://images.unsplash.com/photo-1574943320219-553eb213f72d?auto=format&fit=crop&w=800&q=80",
                is_active=True
            )
        ]

        db.add_all(equipment_list)
        db.commit()

        for eq in equipment_list:
            db.refresh(eq)

        print(f"[OK] Created {len(equipment_list)} machinery listings.")

        print("[INFO] Creating sample cross-village rental requests and bookings...")
        # Demonstration bookings:
        # 1. Ningappa (Bidadi) requested Basavaraju's Tractor (Harohalli) - Accepted booking
        now = datetime.now(timezone.utc)
        booking1 = RentalRequest(
            equipment_id=equipment_list[0].id, # Tractor
            renter_id=farmers[1].id, # Ningappa
            start_datetime=(now + timedelta(days=2)).replace(hour=8, minute=0, second=0, microsecond=0, tzinfo=None),
            end_datetime=(now + timedelta(days=2)).replace(hour=14, minute=0, second=0, microsecond=0, tzinfo=None),
            requested_location="Bidadi East Fields, Survey No. 44",
            message="Need for deep plowing before sowing groundnut crop.",
            status=RequestStatus.ACCEPTED.value
        )

        # 2. Mahadevamma (Magadi) requested Shankarappa's Harvester (Kanakapura) - Pending request
        booking2 = RentalRequest(
            equipment_id=equipment_list[4].id, # Harvester
            renter_id=farmers[3].id, # Mahadevamma
            start_datetime=(now + timedelta(days=4)).replace(hour=9, minute=0, second=0, microsecond=0, tzinfo=None),
            end_datetime=(now + timedelta(days=4)).replace(hour=18, minute=0, second=0, microsecond=0, tzinfo=None),
            requested_location="Magadi Lake Belt Paddy Field",
            message="Paddy is ripe and ready for harvesting, need 1 day complete run.",
            status=RequestStatus.PENDING.value
        )

        # 3. Basavaraju (Harohalli) requested Ningappa's Power Tiller (Bidadi) - Completed booking
        booking3 = RentalRequest(
            equipment_id=equipment_list[3].id, # Power Weeder
            renter_id=farmers[0].id, # Basavaraju
            start_datetime=(now - timedelta(days=3)).replace(hour=7, minute=0, second=0, microsecond=0, tzinfo=None),
            end_datetime=(now - timedelta(days=3)).replace(hour=17, minute=0, second=0, microsecond=0, tzinfo=None),
            requested_location="Harohalli Mulberry Plantation",
            message="Inter-row weeding in 2 acres mulberry garden.",
            status=RequestStatus.COMPLETED.value
        )

        db.add_all([booking1, booking2, booking3])
        db.commit()

        print("[OK] Sample demonstration bookings seeded.")
        print("\n[SUCCESS] Database seed complete! Demonstration accounts created:")
        print("----------------------------------------------------------------------")
        print("Login password for all demo accounts: farmer123")
        for f in farmers:
            print(f" * {f.full_name:<20} | Mobile: {f.phone_number} | Village: {f.village} ({f.district})")
        print("----------------------------------------------------------------------")

    except Exception as e:
        db.rollback()
        print(f"[ERROR] Error seeding database: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()

import os
import tempfile
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import User, Equipment, RentalRequest, RequestStatus
from app.security import hash_password

def test_data_persistence_across_reconnect():
    """
    Test 17: Equipment and booking data persist across application restarts.
    Tests against a persistent temporary SQLite file on disk.
    """
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "persist_test.db")
    db_url = f"sqlite:///{db_path}"

    try:
        # 1. First "application run": Create schema and insert data
        engine1 = create_engine(db_url)
        Base.metadata.create_all(bind=engine1)
        Session1 = sessionmaker(bind=engine1)
        session1 = Session1()

        farmer = User(
            full_name="Persistent Farmer",
            phone_number="9845778899",
            village="Harohalli",
            district="Ramanagara",
            password_hash=hash_password("testpwd123"),
            preferred_language="en"
        )
        session1.add(farmer)
        session1.commit()
        session1.refresh(farmer)

        equipment = Equipment(
            owner_id=farmer.id,
            name="Persistent Harvester",
            category="Harvester",
            village="Harohalli",
            district="Ramanagara",
            rental_price=1500.0,
            pricing_unit="per hour",
            operator_included=True,
            fuel_terms="Diesel included",
            transportation_terms="Pickup",
            service_area="Harohalli and Bidadi",
            is_active=True
        )
        session1.add(equipment)
        session1.commit()
        session1.refresh(equipment)

        rental = RentalRequest(
            equipment_id=equipment.id,
            renter_id=farmer.id, # for persistence schema check
            start_datetime=datetime.now() + timedelta(days=1),
            end_datetime=datetime.now() + timedelta(days=2),
            requested_location="Farm Plot 10",
            status=RequestStatus.PENDING.value
        )
        session1.add(rental)
        session1.commit()

        # Close session and dispose engine (simulates server shutdown)
        session1.close()
        engine1.dispose()

        # 2. Second "application run": Reconnect to the database file
        engine2 = create_engine(db_url)
        Session2 = sessionmaker(bind=engine2)
        session2 = Session2()

        # Verify farmer persisted
        loaded_farmer = session2.query(User).filter(User.phone_number == "9845778899").first()
        assert loaded_farmer is not None
        assert loaded_farmer.full_name == "Persistent Farmer"

        # Verify equipment persisted
        loaded_equipment = session2.query(Equipment).filter(Equipment.name == "Persistent Harvester").first()
        assert loaded_equipment is not None
        assert loaded_equipment.rental_price == 1500.0
        assert loaded_equipment.owner_id == loaded_farmer.id

        # Verify rental request persisted
        loaded_rental = session2.query(RentalRequest).filter(RentalRequest.equipment_id == loaded_equipment.id).first()
        assert loaded_rental is not None
        assert loaded_rental.requested_location == "Farm Plot 10"
        assert loaded_rental.status == RequestStatus.PENDING.value

        session2.close()
        engine2.dispose()

    finally:
        # Cleanup temporary files
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except Exception:
                pass
        if os.path.exists(temp_dir):
            try:
                os.rmdir(temp_dir)
            except Exception:
                pass

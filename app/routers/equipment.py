import uuid
from pathlib import Path
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from app.database import get_db
from app.models import Equipment, User, RentalRequest, RequestStatus
from app.schemas import EquipmentCreate, EquipmentUpdate, EquipmentOut, UserPublicOut, BookedSlot
from app.dependencies import get_current_user, get_optional_current_user


router = APIRouter(prefix="/api/equipment", tags=["Equipment"])

# Owner-uploaded equipment photos are stored as files under static/uploads/
# (served by the existing /static mount) and only their URL is kept in the
# existing equipment.image_url column -- no schema change.
UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "uploads"
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB


@router.post("/upload-image")
async def upload_equipment_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """
    Upload a photo for a new equipment listing. Returns its served URL,
    which the caller then passes as image_url when creating the listing.
    """
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload an image file (JPG, PNG, GIF or WebP)."
        )

    data = await file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded image file is empty."
        )
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image must be 5 MB or smaller."
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{suffix}"
    (UPLOAD_DIR / filename).write_bytes(data)
    return {"url": f"/static/uploads/{filename}"}


@router.get("", response_model=List[EquipmentOut])
def list_equipment(
    category: Optional[str] = Query(None, description="Filter by machinery category (e.g. Tractor, Rotavator)"),
    village: Optional[str] = Query(None, description="Filter by machinery base village"),
    district: Optional[str] = Query(None, description="Filter by district"),
    max_price: Optional[float] = Query(None, description="Maximum rental rate"),
    search: Optional[str] = Query(None, description="Search keyword in equipment name or description"),
    db: Session = Depends(get_db)
):
    """
    Search and discover agricultural equipment across villages.
    Returns only active equipment.
    """
    query = db.query(Equipment).filter(Equipment.is_active == True)

    if category and category.lower() != "all":
        query = query.filter(Equipment.category.ilike(f"%{category.strip()}%"))

    if village and village.strip():
        query = query.filter(Equipment.village.ilike(f"%{village.strip()}%"))

    if district and district.strip():
        query = query.filter(Equipment.district.ilike(f"%{district.strip()}%"))

    if max_price is not None and max_price > 0:
        query = query.filter(Equipment.rental_price <= max_price)

    if search and search.strip():
        keyword = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Equipment.name.ilike(keyword),
                Equipment.description.ilike(keyword),
                Equipment.category.ilike(keyword)
            )
        )

    # Order newest first
    equipments = query.order_by(Equipment.created_at.desc()).all()

    # Fetch accepted bookings for all returned equipment
    eq_ids = [eq.id for eq in equipments]
    bookings_map = {}
    if eq_ids:
        all_accepted = (
            db.query(RentalRequest)
            .filter(
                RentalRequest.equipment_id.in_(eq_ids),
                RentalRequest.status == RequestStatus.ACCEPTED.value
            )
            .order_by(RentalRequest.start_datetime.asc())
            .all()
        )
        for b in all_accepted:
            bookings_map.setdefault(b.equipment_id, []).append(
                BookedSlot(id=b.id, start_datetime=b.start_datetime, end_datetime=b.end_datetime)
            )

    # Build response models with public owner info (phone number hidden publicly)
    results = []
    for eq in equipments:
        eq_out = EquipmentOut(
            id=eq.id,
            owner_id=eq.owner_id,
            name=eq.name,
            category=eq.category,
            description=eq.description,
            village=eq.village,
            district=eq.district,
            rental_price=eq.rental_price,
            pricing_unit=eq.pricing_unit,
            operator_included=eq.operator_included,
            fuel_terms=eq.fuel_terms,
            transportation_terms=eq.transportation_terms,
            service_area=eq.service_area,
            image_url=eq.image_url,
            is_active=eq.is_active,
            created_at=eq.created_at,
            updated_at=eq.updated_at,
            booked_slots=bookings_map.get(eq.id, []),
            owner=UserPublicOut(
                id=eq.owner.id,
                full_name=eq.owner.full_name,
                village=eq.owner.village,
                district=eq.owner.district,
                phone_number=None  # Never reveal phone number to public search
            )
        )
        results.append(eq_out)

    return results



@router.get("/my-listings", response_model=List[EquipmentOut])
def get_my_listings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve all equipment listed by the authenticated farmer, including active and inactive.
    """
    listings = (
        db.query(Equipment)
        .filter(Equipment.owner_id == current_user.id)
        .order_by(Equipment.created_at.desc())
        .all()
    )

    results = []
    for eq in listings:
        results.append(
            EquipmentOut(
                id=eq.id,
                owner_id=eq.owner_id,
                name=eq.name,
                category=eq.category,
                description=eq.description,
                village=eq.village,
                district=eq.district,
                rental_price=eq.rental_price,
                pricing_unit=eq.pricing_unit,
                operator_included=eq.operator_included,
                fuel_terms=eq.fuel_terms,
                transportation_terms=eq.transportation_terms,
                service_area=eq.service_area,
                image_url=eq.image_url,
                is_active=eq.is_active,
                created_at=eq.created_at,
                updated_at=eq.updated_at,
                owner=UserPublicOut(
                    id=current_user.id,
                    full_name=current_user.full_name,
                    village=current_user.village,
                    district=current_user.district,
                    phone_number=current_user.phone_number
                )
            )
        )
    return results


@router.get("/{equipment_id}", response_model=EquipmentOut)
def get_equipment_detail(
    equipment_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Retrieve comprehensive details for a specific equipment listing.
    """
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Equipment listing not found."
        )

    # If the user viewing is the owner, show owner's phone number
    show_phone = (current_user and current_user.id == eq.owner_id)

    # Fetch accepted bookings for this equipment
    accepted_bookings = (
        db.query(RentalRequest)
        .filter(
            RentalRequest.equipment_id == eq.id,
            RentalRequest.status == RequestStatus.ACCEPTED.value
        )
        .order_by(RentalRequest.start_datetime.asc())
        .all()
    )
    slots = [
        BookedSlot(id=b.id, start_datetime=b.start_datetime, end_datetime=b.end_datetime)
        for b in accepted_bookings
    ]

    return EquipmentOut(
        id=eq.id,
        owner_id=eq.owner_id,
        name=eq.name,
        category=eq.category,
        description=eq.description,
        village=eq.village,
        district=eq.district,
        rental_price=eq.rental_price,
        pricing_unit=eq.pricing_unit,
        operator_included=eq.operator_included,
        fuel_terms=eq.fuel_terms,
        transportation_terms=eq.transportation_terms,
        service_area=eq.service_area,
        image_url=eq.image_url,
        is_active=eq.is_active,
        created_at=eq.created_at,
        updated_at=eq.updated_at,
        booked_slots=slots,
        owner=UserPublicOut(
            id=eq.owner.id,
            full_name=eq.owner.full_name,
            village=eq.owner.village,
            district=eq.owner.district,
            phone_number=eq.owner.phone_number if show_phone else None
        )
    )



@router.post("", response_model=EquipmentOut, status_code=status.HTTP_201_CREATED)
def create_equipment(
    eq_data: EquipmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Add a new machinery listing owned by the current user.
    """
    new_eq = Equipment(
        owner_id=current_user.id,
        name=eq_data.name.strip(),
        category=eq_data.category.strip(),
        description=eq_data.description.strip() if eq_data.description else None,
        village=eq_data.village.strip(),
        district=eq_data.district.strip(),
        rental_price=eq_data.rental_price,
        pricing_unit=eq_data.pricing_unit.strip(),
        operator_included=eq_data.operator_included,
        fuel_terms=eq_data.fuel_terms.strip(),
        transportation_terms=eq_data.transportation_terms.strip(),
        service_area=eq_data.service_area.strip(),
        image_url=eq_data.image_url.strip() if eq_data.image_url else None,
        is_active=True
    )

    db.add(new_eq)
    db.commit()
    db.refresh(new_eq)

    return EquipmentOut(
        id=new_eq.id,
        owner_id=new_eq.owner_id,
        name=new_eq.name,
        category=new_eq.category,
        description=new_eq.description,
        village=new_eq.village,
        district=new_eq.district,
        rental_price=new_eq.rental_price,
        pricing_unit=new_eq.pricing_unit,
        operator_included=new_eq.operator_included,
        fuel_terms=new_eq.fuel_terms,
        transportation_terms=new_eq.transportation_terms,
        service_area=new_eq.service_area,
        image_url=new_eq.image_url,
        is_active=new_eq.is_active,
        created_at=new_eq.created_at,
        updated_at=new_eq.updated_at,
        owner=UserPublicOut(
            id=current_user.id,
            full_name=current_user.full_name,
            village=current_user.village,
            district=current_user.district,
            phone_number=current_user.phone_number
        )
    )


@router.put("/{equipment_id}", response_model=EquipmentOut)
def update_equipment(
    equipment_id: int,
    update_data: EquipmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update an existing machinery listing. Only the listing owner is authorized.
    """
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Equipment listing not found."
        )

    if eq.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to edit another farmer's equipment listing."
        )

    # Apply provided updates
    data_dict = update_data.model_dump(exclude_unset=True)
    for key, value in data_dict.items():
        if isinstance(value, str):
            setattr(eq, key, value.strip())
        else:
            setattr(eq, key, value)

    db.commit()
    db.refresh(eq)

    return EquipmentOut(
        id=eq.id,
        owner_id=eq.owner_id,
        name=eq.name,
        category=eq.category,
        description=eq.description,
        village=eq.village,
        district=eq.district,
        rental_price=eq.rental_price,
        pricing_unit=eq.pricing_unit,
        operator_included=eq.operator_included,
        fuel_terms=eq.fuel_terms,
        transportation_terms=eq.transportation_terms,
        service_area=eq.service_area,
        image_url=eq.image_url,
        is_active=eq.is_active,
        created_at=eq.created_at,
        updated_at=eq.updated_at,
        owner=UserPublicOut(
            id=current_user.id,
            full_name=current_user.full_name,
            village=current_user.village,
            district=current_user.district,
            phone_number=current_user.phone_number
        )
    )


@router.delete("/{equipment_id}", status_code=status.HTTP_200_OK)
def delete_equipment(
    equipment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete or deactivate equipment listing. Only the owner is authorized.
    """
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Equipment listing not found."
        )

    if eq.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to delete another farmer's equipment listing."
        )

    db.delete(eq)
    db.commit()
    return {"message": "Equipment listing successfully deleted."}

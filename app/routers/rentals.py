from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.database import get_db
from app.models import RentalRequest, Equipment, User, RequestStatus
from app.schemas import (
    RentalRequestCreate, RentalRequestOut, EquipmentOut, 
    UserPublicOut, BookingsSummaryOut
)
from app.dependencies import get_current_user

router = APIRouter(prefix="/api/rentals", tags=["Rentals and Bookings"])


def format_rental_response(req: RentalRequest, viewer: User) -> RentalRequestOut:
    """
    Helper to construct RentalRequestOut with appropriate privacy rules.
    If the viewer is the owner or renter and the booking is Accepted/Completed,
    full contact phone numbers are shared for coordination.
    """
    is_party = (viewer.id == req.renter_id or viewer.id == req.equipment.owner_id)
    is_confirmed = req.status in [RequestStatus.ACCEPTED.value, RequestStatus.COMPLETED.value]
    share_contact = is_party and is_confirmed

    owner_public = UserPublicOut(
        id=req.equipment.owner.id,
        full_name=req.equipment.owner.full_name,
        village=req.equipment.owner.village,
        district=req.equipment.owner.district,
        phone_number=req.equipment.owner.phone_number if share_contact else None
    )

    renter_public = UserPublicOut(
        id=req.renter.id,
        full_name=req.renter.full_name,
        village=req.renter.village,
        district=req.renter.district,
        phone_number=req.renter.phone_number if share_contact else None
    )

    eq_out = EquipmentOut(
        id=req.equipment.id,
        owner_id=req.equipment.owner_id,
        name=req.equipment.name,
        category=req.equipment.category,
        description=req.equipment.description,
        village=req.equipment.village,
        district=req.equipment.district,
        rental_price=req.equipment.rental_price,
        pricing_unit=req.equipment.pricing_unit,
        operator_included=req.equipment.operator_included,
        fuel_terms=req.equipment.fuel_terms,
        transportation_terms=req.equipment.transportation_terms,
        service_area=req.equipment.service_area,
        image_url=req.equipment.image_url,
        is_active=req.equipment.is_active,
        created_at=req.equipment.created_at,
        updated_at=req.equipment.updated_at,
        owner=owner_public
    )

    return RentalRequestOut(
        id=req.id,
        equipment_id=req.equipment_id,
        renter_id=req.renter_id,
        start_datetime=req.start_datetime,
        end_datetime=req.end_datetime,
        requested_location=req.requested_location,
        message=req.message,
        status=req.status,
        created_at=req.created_at,
        updated_at=req.updated_at,
        equipment=eq_out,
        renter=renter_public
    )


@router.post("", response_model=RentalRequestOut, status_code=status.HTTP_201_CREATED)
def create_rental_request(
    request_data: RentalRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Submit a rental request for equipment.
    Rules:
    - User cannot request their own equipment.
    - End date must be greater than start date.
    - Initial status is Pending.
    """
    equipment = db.query(Equipment).filter(Equipment.id == request_data.equipment_id).first()
    if not equipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested equipment was not found."
        )

    if not equipment.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This equipment is currently inactive and unavailable for rent."
        )

    # Core rule: A farmer cannot rent their own machinery
    if equipment.owner_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot submit a rental request for machinery you own."
        )

    # Ensure start date is before end date
    # In SQLite/Python, timezone-aware vs naive comparisons:
    start_dt = request_data.start_datetime.replace(tzinfo=None) if request_data.start_datetime.tzinfo else request_data.start_datetime
    end_dt = request_data.end_datetime.replace(tzinfo=None) if request_data.end_datetime.tzinfo else request_data.end_datetime

    if end_dt <= start_dt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rental end date and time must be after the start date and time."
        )

    # 1. Strict availability check: Is this machinery already booked (Accepted) during the requested time?
    # Overlap formula: existing_start < requested_end AND requested_start < existing_end
    overlapping_booking = (
        db.query(RentalRequest)
        .filter(
            RentalRequest.equipment_id == equipment.id,
            RentalRequest.status == RequestStatus.ACCEPTED.value,
            RentalRequest.start_datetime < end_dt,
            RentalRequest.end_datetime > start_dt
        )
        .first()
    )

    if overlapping_booking:
        overlap_start = overlapping_booking.start_datetime.strftime("%b %d, %I:%M %p")
        overlap_end = overlapping_booking.end_datetime.strftime("%b %d, %I:%M %p")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This equipment is already booked and unavailable from {overlap_start} to {overlap_end}. Please choose a different date or time."
        )

    # 2. Check if this farmer already submitted a pending request for this machinery during this time window
    duplicate_pending = (
        db.query(RentalRequest)
        .filter(
            RentalRequest.equipment_id == equipment.id,
            RentalRequest.renter_id == current_user.id,
            RentalRequest.status == RequestStatus.PENDING.value,
            RentalRequest.start_datetime < end_dt,
            RentalRequest.end_datetime > start_dt
        )
        .first()
    )
    if duplicate_pending:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You already have a pending rental request for this machinery during this time window."
        )

    # Create the rental request in Pending status
    new_request = RentalRequest(
        equipment_id=equipment.id,
        renter_id=current_user.id,
        start_datetime=start_dt,
        end_datetime=end_dt,
        requested_location=request_data.requested_location.strip(),
        message=request_data.message.strip() if request_data.message else None,
        status=RequestStatus.PENDING.value
    )


    db.add(new_request)
    db.commit()
    db.refresh(new_request)

    return format_rental_response(new_request, current_user)


@router.get("/my-requests", response_model=List[RentalRequestOut])
def get_my_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve all equipment rental requests submitted by the current user.
    """
    requests = (
        db.query(RentalRequest)
        .filter(RentalRequest.renter_id == current_user.id)
        .order_by(RentalRequest.created_at.desc())
        .all()
    )
    return [format_rental_response(r, current_user) for r in requests]


@router.get("/requests-received", response_model=List[RentalRequestOut])
def get_requests_received(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve all rental requests received for machinery owned by the current user.
    """
    requests = (
        db.query(RentalRequest)
        .join(Equipment, RentalRequest.equipment_id == Equipment.id)
        .filter(Equipment.owner_id == current_user.id)
        .order_by(RentalRequest.created_at.desc())
        .all()
    )
    return [format_rental_response(r, current_user) for r in requests]


@router.get("/my-bookings", response_model=BookingsSummaryOut)
def get_my_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve confirmed and completed bookings for the current user,
    divided into:
    - 'renting': Equipment the user is renting from other farmers
    - 'providing': Equipment the user is renting out to other farmers
    """
    confirmed_statuses = [RequestStatus.ACCEPTED.value, RequestStatus.COMPLETED.value]

    # Equipment I am renting
    renting_bookings = (
        db.query(RentalRequest)
        .filter(
            RentalRequest.renter_id == current_user.id,
            RentalRequest.status.in_(confirmed_statuses)
        )
        .order_by(RentalRequest.start_datetime.desc())
        .all()
    )

    # Equipment I am providing
    providing_bookings = (
        db.query(RentalRequest)
        .join(Equipment, RentalRequest.equipment_id == Equipment.id)
        .filter(
            Equipment.owner_id == current_user.id,
            RentalRequest.status.in_(confirmed_statuses)
        )
        .order_by(RentalRequest.start_datetime.desc())
        .all()
    )

    return BookingsSummaryOut(
        renting=[format_rental_response(r, current_user) for r in renting_bookings],
        providing=[format_rental_response(r, current_user) for r in providing_bookings]
    )


@router.patch("/{request_id}/accept", response_model=RentalRequestOut)
def accept_rental_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Equipment owner accepts a rental request.
    CRITICAL OVERLAP RULE:
    Checks if any existing confirmed ('Accepted') booking overlaps:
    existing_start < requested_end AND requested_start < existing_end
    If an overlap is found, acceptance is rejected with 409 Conflict.
    """
    req = db.query(RentalRequest).filter(RentalRequest.id == request_id).first()
    if not req:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rental request not found."
        )

    # Authorization check: only owner of the equipment can accept
    if req.equipment.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to accept requests for equipment you do not own."
        )

    if req.status != RequestStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot accept request: Current status is already '{req.status}'."
        )

    # Strict overlap check:
    # Overlap formula: existing_start < requested_end AND requested_start < existing_end
    overlapping_booking = (
        db.query(RentalRequest)
        .filter(
            RentalRequest.equipment_id == req.equipment_id,
            RentalRequest.status == RequestStatus.ACCEPTED.value,
            RentalRequest.id != req.id,
            RentalRequest.start_datetime < req.end_datetime,
            RentalRequest.end_datetime > req.start_datetime
        )
        .first()
    )

    if overlapping_booking:
        overlap_start = overlapping_booking.start_datetime.strftime("%Y-%m-%d %H:%M")
        overlap_end = overlapping_booking.end_datetime.strftime("%Y-%m-%d %H:%M")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Scheduling conflict: This equipment is already booked from {overlap_start} to {overlap_end}."
        )

    # Update to Accepted
    req.status = RequestStatus.ACCEPTED.value
    db.commit()
    db.refresh(req)

    return format_rental_response(req, current_user)


@router.patch("/{request_id}/reject", response_model=RentalRequestOut)
def reject_rental_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Equipment owner rejects a pending rental request.
    """
    req = db.query(RentalRequest).filter(RentalRequest.id == request_id).first()
    if not req:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rental request not found."
        )

    if req.equipment.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to reject requests for equipment you do not own."
        )

    if req.status != RequestStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reject request: Current status is '{req.status}'."
        )

    req.status = RequestStatus.REJECTED.value
    db.commit()
    db.refresh(req)

    return format_rental_response(req, current_user)


@router.patch("/{request_id}/cancel", response_model=RentalRequestOut)
def cancel_rental_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Renter cancels their rental request.
    """
    req = db.query(RentalRequest).filter(RentalRequest.id == request_id).first()
    if not req:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rental request not found."
        )

    if req.renter_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only cancel your own rental requests."
        )

    if req.status in [RequestStatus.CANCELLED.value, RequestStatus.COMPLETED.value, RequestStatus.REJECTED.value]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel request: Current status is '{req.status}'."
        )

    req.status = RequestStatus.CANCELLED.value
    db.commit()
    db.refresh(req)

    return format_rental_response(req, current_user)


@router.patch("/{request_id}/complete", response_model=RentalRequestOut)
def complete_rental_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Mark an accepted booking as completed after the agricultural work is done.
    Either the owner or the renter can mark it complete.
    """
    req = db.query(RentalRequest).filter(RentalRequest.id == request_id).first()
    if not req:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rental request not found."
        )

    is_party = (req.renter_id == current_user.id or req.equipment.owner_id == current_user.id)
    if not is_party:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage this booking."
        )

    if req.status != RequestStatus.ACCEPTED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only accepted bookings can be marked as completed."
        )

    req.status = RequestStatus.COMPLETED.value
    db.commit()
    db.refresh(req)

    return format_rental_response(req, current_user)


@router.get("/{request_id}", response_model=RentalRequestOut)
def get_rental_detail(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    View details for a specific rental request.
    Only the renter or the equipment owner is authorized.
    """
    req = db.query(RentalRequest).filter(RentalRequest.id == request_id).first()
    if not req:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rental request not found."
        )

    if req.renter_id != current_user.id and req.equipment.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this booking record."
        )

    return format_rental_response(req, current_user)

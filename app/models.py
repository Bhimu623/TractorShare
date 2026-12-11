import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, 
    DateTime, ForeignKey, Enum as SQLEnum, Index
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class RequestStatus(str, enum.Enum):
    PENDING = "Pending"
    ACCEPTED = "Accepted"
    REJECTED = "Rejected"
    CANCELLED = "Cancelled"
    COMPLETED = "Completed"


class PricingUnit(str, enum.Enum):
    PER_HOUR = "per hour"
    PER_ACRE = "per acre"
    PER_DAY = "per day"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    phone_number = Column(String(20), unique=True, index=True, nullable=False)
    village = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    preferred_language = Column(String(10), default="en", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    equipment_listings = relationship("Equipment", back_populates="owner", cascade="all, delete-orphan")
    rental_requests = relationship("RentalRequest", back_populates="renter", foreign_keys="RentalRequest.renter_id")

    def __repr__(self):
        return f"<User id={self.id} name='{self.full_name}' phone='{self.phone_number}' village='{self.village}'>"


class Equipment(Base):
    __tablename__ = "equipment"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(150), nullable=False, index=True)
    category = Column(String(50), nullable=False, index=True)
    description = Column(Text, nullable=True)
    village = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    rental_price = Column(Float, nullable=False)
    pricing_unit = Column(String(20), default="per day", nullable=False)
    operator_included = Column(Boolean, default=False, nullable=False)
    fuel_terms = Column(String(200), default="Farmer provides fuel", nullable=False)
    transportation_terms = Column(String(200), default="Pickup or delivery within local radius", nullable=False)
    service_area = Column(String(200), default="Local village and neighboring villages", nullable=False)
    image_url = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    owner = relationship("User", back_populates="equipment_listings")
    rental_requests = relationship("RentalRequest", back_populates="equipment", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Equipment id={self.id} name='{self.name}' owner_id={self.owner_id} village='{self.village}'>"


class RentalRequest(Base):
    __tablename__ = "rental_requests"

    id = Column(Integer, primary_key=True, index=True)
    equipment_id = Column(Integer, ForeignKey("equipment.id", ondelete="CASCADE"), nullable=False, index=True)
    renter_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    start_datetime = Column(DateTime, nullable=False, index=True)
    end_datetime = Column(DateTime, nullable=False, index=True)
    requested_location = Column(String(200), nullable=False)
    message = Column(Text, nullable=True)
    status = Column(String(20), default=RequestStatus.PENDING.value, nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    equipment = relationship("Equipment", back_populates="rental_requests")
    renter = relationship("User", back_populates="rental_requests", foreign_keys=[renter_id])

    __table_args__ = (
        Index("ix_equipment_dates", "equipment_id", "start_datetime", "end_datetime"),
    )

    def __repr__(self):
        return f"<RentalRequest id={self.id} equip_id={self.equipment_id} renter_id={self.renter_id} status='{self.status}'>"

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator, ConfigDict


# ==========================================
# USER SCHEMAS
# ==========================================

class UserBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100, description="Farmer's full name")
    phone_number: str = Field(..., min_length=10, max_length=15, description="Mobile contact number")
    village: str = Field(..., min_length=2, max_length=100, description="Village name")
    district: str = Field(..., min_length=2, max_length=100, description="District name")
    preferred_language: Optional[str] = Field("en", description="Preferred language code ('en' or 'kn')")

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        cleaned = "".join(filter(str.isdigit, v))
        if len(cleaned) < 10:
            raise ValueError("Phone number must have at least 10 digits")
        return cleaned


class UserRegister(UserBase):
    password: str = Field(..., min_length=6, description="Password (at least 6 characters)")
    confirm_password: str = Field(..., min_length=6, description="Password confirmation")

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match")
        return v


class UserLogin(BaseModel):
    phone_number: str = Field(..., description="Registered mobile number")
    password: str = Field(..., description="Account password")


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    village: Optional[str] = Field(None, min_length=2, max_length=100)
    district: Optional[str] = Field(None, min_length=2, max_length=100)
    preferred_language: Optional[str] = Field(None)


class UserOut(UserBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class UserPublicOut(BaseModel):
    id: int
    full_name: str
    village: str
    district: str
    phone_number: Optional[str] = None # Shown only to authorized booking counterpart
    model_config = ConfigDict(from_attributes=True)



class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ==========================================
# EQUIPMENT SCHEMAS
# ==========================================

class EquipmentBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150, description="Equipment brand & model")
    category: str = Field(..., min_length=2, max_length=50, description="Machinery category")
    description: Optional[str] = Field(None, description="Detailed condition, specs, accessories")
    village: str = Field(..., min_length=2, max_length=100, description="Base village location")
    district: str = Field(..., min_length=2, max_length=100, description="District")
    rental_price: float = Field(..., gt=0, description="Rental rate in Rupees")
    pricing_unit: str = Field("per day", description="'per hour', 'per acre', or 'per day'")
    operator_included: bool = Field(False, description="Trained operator provided with machinery")
    fuel_terms: str = Field("Farmer provides fuel", description="Fuel responsibility terms")
    transportation_terms: str = Field("Pickup by renter or negotiated delivery", description="Delivery details")
    service_area: str = Field("Local village and adjacent villages within 20km", description="Operating radius")
    image_url: Optional[str] = Field(None, description="Image URL or identifier")


class EquipmentCreate(EquipmentBase):
    pass


class EquipmentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    category: Optional[str] = None
    description: Optional[str] = None
    village: Optional[str] = None
    district: Optional[str] = None
    rental_price: Optional[float] = Field(None, gt=0)
    pricing_unit: Optional[str] = None
    operator_included: Optional[bool] = None
    fuel_terms: Optional[str] = None
    transportation_terms: Optional[str] = None
    service_area: Optional[str] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None


class BookedSlot(BaseModel):
    id: int
    start_datetime: datetime
    end_datetime: datetime
    model_config = ConfigDict(from_attributes=True)


class EquipmentOut(EquipmentBase):
    id: int
    owner_id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    owner: UserPublicOut
    booked_slots: List[BookedSlot] = []
    model_config = ConfigDict(from_attributes=True)



# ==========================================
# RENTAL REQUEST SCHEMAS
# ==========================================

class RentalRequestCreate(BaseModel):
    equipment_id: int
    start_datetime: datetime
    end_datetime: datetime
    requested_location: str = Field(..., min_length=2, max_length=200, description="Farm or village location")
    message: Optional[str] = Field(None, description="Note on intended farm work or crop")

    @field_validator("end_datetime")
    @classmethod
    def validate_dates(cls, v: datetime, info) -> datetime:
        if "start_datetime" in info.data:
            start = info.data["start_datetime"]
            if v <= start:
                raise ValueError("End date/time must be strictly after the start date/time")
        return v


class RentalRequestOut(BaseModel):
    id: int
    equipment_id: int
    renter_id: int
    start_datetime: datetime
    end_datetime: datetime
    requested_location: str
    message: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime
    equipment: Optional[EquipmentOut] = None
    renter: Optional[UserPublicOut] = None
    model_config = ConfigDict(from_attributes=True)



class BookingsSummaryOut(BaseModel):
    renting: List[RentalRequestOut]
    providing: List[RentalRequestOut]

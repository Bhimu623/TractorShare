from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import UserRegister, UserLogin, UserUpdate, UserOut, TokenOut
from app.security import hash_password, verify_password, create_access_token
from app.dependencies import get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(user_data: UserRegister, db: Session = Depends(get_db)):
    """
    Register a new farmer account.
    A single account supports both renting and providing machinery.
    """
    # Check if phone number already exists
    existing = db.query(User).filter(User.phone_number == user_data.phone_number).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A farmer account with this mobile number already exists."
        )

    # Hash the password securely
    hashed_pwd = hash_password(user_data.password)

    new_user = User(
        full_name=user_data.full_name.strip(),
        phone_number=user_data.phone_number.strip(),
        village=user_data.village.strip(),
        district=user_data.district.strip(),
        password_hash=hashed_pwd,
        preferred_language=user_data.preferred_language or "en"
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Generate JWT token
    token = create_access_token({"sub": str(new_user.id)})

    return TokenOut(
        access_token=token,
        token_type="bearer",
        user=UserOut.model_validate(new_user)
    )


@router.post("/login", response_model=TokenOut)
def login(login_data: UserLogin, db: Session = Depends(get_db)):
    """
    Authenticate a farmer using their registered mobile number and password.
    """
    cleaned_phone = "".join(filter(str.isdigit, login_data.phone_number))
    user = db.query(User).filter(User.phone_number == cleaned_phone).first()

    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid mobile number or password."
        )

    token = create_access_token({"sub": str(user.id)})

    return TokenOut(
        access_token=token,
        token_type="bearer",
        user=UserOut.model_validate(user)
    )


@router.get("/me", response_model=UserOut)
def get_current_user_profile(current_user: User = Depends(get_current_user)):
    """
    Retrieve the authenticated farmer's profile details.
    """
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    profile_data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update permitted profile fields for the authenticated user.
    """
    if profile_data.full_name is not None:
        current_user.full_name = profile_data.full_name.strip()
    if profile_data.village is not None:
        current_user.village = profile_data.village.strip()
    if profile_data.district is not None:
        current_user.district = profile_data.district.strip()
    if profile_data.preferred_language is not None:
        current_user.preferred_language = profile_data.preferred_language.strip()

    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)

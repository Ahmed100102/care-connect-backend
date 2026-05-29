from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, NurseProfile
from app.schemas import LoginRequest, RegisterRequest, AuthResponse, UserWithProfile, UserUpdate, NurseProfileCreate
from app.auth import hash_password, verify_password, create_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if body.role not in ("customer", "nurse"):
        raise HTTPException(status_code=400, detail="Role must be customer or nurse")

    user = User(
        email=body.email,
        password=hash_password(body.password),
        name=body.name,
        role=body.role,
        phone=body.phone,
    )
    db.add(user)
    db.flush()

    if body.role == "nurse":
        profile = NurseProfile(userId=user.id)
        db.add(profile)

    db.commit()
    db.refresh(user)

    token = create_token(user)
    return AuthResponse(token=token, user=UserWithProfile.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_token(user)
    return AuthResponse(token=token, user=UserWithProfile.model_validate(user))


@router.get("/me", response_model=UserWithProfile)
def me(current_user: User = Depends(get_current_user)):
    return UserWithProfile.model_validate(current_user)


@router.post("/logout")
def logout():
    return {"message": "Logged out"}


@router.put("/me", response_model=UserWithProfile)
def update_me(
    body: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return UserWithProfile.model_validate(current_user)

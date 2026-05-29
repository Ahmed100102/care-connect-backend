from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import Optional, List

from app.database import get_db
from app.models import User, NurseProfile, NurseService, Review, ServiceCategory
from app.schemas import (
    NurseProfileOut, NurseListItem, NurseProfileUpdate,
    NurseServiceCreate, NurseServiceUpdate, NurseServiceOut, ReviewOut,
)
from app.auth import get_current_user, get_current_user_optional, require_roles

router = APIRouter(prefix="/api/nurses", tags=["nurses"])


def _avg_rating(db: Session, nurse_profile_id: str) -> Optional[float]:
    result = db.query(func.avg(Review.rating)).filter(Review.nurseProfileId == nurse_profile_id).scalar()
    return round(float(result), 1) if result else None


def _review_count(db: Session, nurse_profile_id: str) -> int:
    return db.query(Review).filter(Review.nurseProfileId == nurse_profile_id).count()


@router.get("", response_model=dict)
def list_nurses(
    q: Optional[str] = None,
    city: Optional[str] = None,
    category: Optional[str] = None,
    availability: Optional[str] = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = (
        db.query(NurseProfile)
        .join(User, NurseProfile.userId == User.id)
        .filter(NurseProfile.verifyStatus == "approved", NurseProfile.isActive == True)
        .options(
            joinedload(NurseProfile.user),
            joinedload(NurseProfile.services).joinedload(NurseService.category),
        )
    )

    if q:
        query = query.filter(
            User.name.ilike(f"%{q}%") | NurseProfile.bio.ilike(f"%{q}%")
        )
    if city:
        query = query.filter(NurseProfile.serviceCity.ilike(f"%{city}%"))
    if availability:
        query = query.filter(NurseProfile.availStatus == availability)
    if category:
        query = query.join(NurseService, NurseProfile.id == NurseService.nurseProfileId) \
                     .join(ServiceCategory, NurseService.categoryId == ServiceCategory.id) \
                     .filter(ServiceCategory.name.ilike(f"%{category}%"))

    total = query.count()
    profiles = query.offset((page - 1) * pageSize).limit(pageSize).all()

    items = []
    for p in profiles:
        item = NurseListItem.model_validate(p)
        item.avgRating = _avg_rating(db, p.id)
        item.reviewCount = _review_count(db, p.id)
        items.append(item)

    return {
        "data": [i.model_dump() for i in items],
        "total": total,
        "page": page,
        "pageSize": pageSize,
        "totalPages": (total + pageSize - 1) // pageSize,
    }


@router.get("/{nurse_id}", response_model=NurseProfileOut)
def get_nurse(nurse_id: str, db: Session = Depends(get_db)):
    profile = (
        db.query(NurseProfile)
        .filter(NurseProfile.id == nurse_id)
        .options(
            joinedload(NurseProfile.user),
            joinedload(NurseProfile.services).joinedload(NurseService.category),
            joinedload(NurseProfile.receivedReviews).joinedload(Review.reviewer),
        )
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Nurse not found")
    return profile


@router.get("/{nurse_id}/reviews", response_model=List[ReviewOut])
def get_nurse_reviews(nurse_id: str, db: Session = Depends(get_db)):
    return (
        db.query(Review)
        .filter(Review.nurseProfileId == nurse_id)
        .options(joinedload(Review.reviewer))
        .order_by(Review.createdAt.desc())
        .all()
    )


# ── Nurse self-management ─────────────────────────────────────────────────

@router.get("/me/profile", response_model=NurseProfileOut)
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("nurse")),
):
    profile = (
        db.query(NurseProfile)
        .filter(NurseProfile.userId == current_user.id)
        .options(
            joinedload(NurseProfile.user),
            joinedload(NurseProfile.services).joinedload(NurseService.category),
            joinedload(NurseProfile.receivedReviews).joinedload(Review.reviewer),
        )
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@router.put("/me/profile", response_model=NurseProfileOut)
def update_my_profile(
    body: NurseProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("nurse")),
):
    profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile


@router.post("/me/verification/request")
def request_verification(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("nurse")),
):
    """Nurse submits their profile for admin review. Only allowed when status is pending or rejected."""
    profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    if profile.verifyStatus == "approved":
        raise HTTPException(status_code=400, detail="Profile is already approved")
    profile.verifyStatus = "pending"
    profile.verifyNote = None
    db.commit()
    return {"message": "Submitted for review", "verifyStatus": "pending"}


# ── Nurse services ────────────────────────────────────────────────────────

@router.get("/me/services", response_model=List[NurseServiceOut])
def get_my_services(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("nurse")),
):
    profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return (
        db.query(NurseService)
        .filter(NurseService.nurseProfileId == profile.id)
        .options(joinedload(NurseService.category))
        .all()
    )


@router.post("/me/services", response_model=NurseServiceOut)
def create_service(
    body: NurseServiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("nurse")),
):
    profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    service = NurseService(nurseProfileId=profile.id, **body.model_dump())
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


@router.put("/me/services/{service_id}", response_model=NurseServiceOut)
def update_service(
    service_id: str,
    body: NurseServiceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("nurse")),
):
    profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
    service = db.query(NurseService).filter(
        NurseService.id == service_id, NurseService.nurseProfileId == profile.id
    ).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(service, field, value)
    db.commit()
    db.refresh(service)
    return service


@router.delete("/me/services/{service_id}")
def delete_service(
    service_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("nurse")),
):
    profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
    service = db.query(NurseService).filter(
        NurseService.id == service_id, NurseService.nurseProfileId == profile.id
    ).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    db.delete(service)
    db.commit()
    return {"message": "Deleted"}

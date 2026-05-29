from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from typing import List

from app.database import get_db
from app.models import User, Review, ServiceRequest, NurseProfile
from app.schemas import ReviewCreate, ReviewOut
from app.auth import get_current_user, require_roles

router = APIRouter(prefix="/api/reviews", tags=["reviews"])


@router.post("", response_model=ReviewOut)
def create_review(
    body: ReviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("customer")),
):
    # Validate request exists and belongs to customer
    req = db.query(ServiceRequest).filter(
        ServiceRequest.id == body.requestId,
        ServiceRequest.customerId == current_user.id,
    ).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    if req.status not in ("completed", "cancelled"):
        raise HTTPException(status_code=400, detail="Can only review completed or cancelled requests")

    if db.query(Review).filter(Review.requestId == body.requestId).first():
        raise HTTPException(status_code=400, detail="Already reviewed this request")

    if not (1 <= body.rating <= 5):
        raise HTTPException(status_code=400, detail="Rating must be between 1 and 5")

    review = Review(reviewerId=current_user.id, **body.model_dump())
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.get("/my", response_model=List[ReviewOut])
def my_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "nurse":
        profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
        if not profile:
            return []
        return (
            db.query(Review)
            .filter(Review.nurseProfileId == profile.id)
            .options(joinedload(Review.reviewer))
            .order_by(Review.createdAt.desc())
            .all()
        )
    return (
        db.query(Review)
        .filter(Review.reviewerId == current_user.id)
        .options(joinedload(Review.reviewer))
        .order_by(Review.createdAt.desc())
        .all()
    )

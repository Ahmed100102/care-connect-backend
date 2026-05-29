from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import Optional

from app.database import get_db
from app.models import User, NurseProfile, ServiceRequest, Review, Report, Notification, NurseService
from app.schemas import ReportCreate, ReportOut
from app.auth import get_current_user, require_roles

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats")
def get_stats(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    return {
        "totalUsers": db.query(User).count(),
        "totalNurses": db.query(NurseProfile).count(),
        "activeNurses": db.query(NurseProfile).filter(NurseProfile.isActive == True).count(),
        "pendingVerifications": db.query(NurseProfile).filter(NurseProfile.verifyStatus == "pending").count(),
        "totalRequests": db.query(ServiceRequest).count(),
        "activeRequests": db.query(ServiceRequest).filter(ServiceRequest.status.in_(["pending", "accepted", "in_progress"])).count(),
        "completedRequests": db.query(ServiceRequest).filter(ServiceRequest.status == "completed").count(),
        "totalReviews": db.query(Review).count(),
        "openReports": db.query(Report).filter(Report.status == "open").count(),
    }


@router.get("/users")
def list_users(
    q: Optional[str] = None,
    role: Optional[str] = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    query = db.query(User)
    if q:
        query = query.filter(User.name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%"))
    if role:
        query = query.filter(User.role == role)

    total = query.count()
    users = query.order_by(User.createdAt.desc()).offset((page - 1) * pageSize).limit(pageSize).all()

    return {
        "data": [
            {
                "id": u.id, "email": u.email, "name": u.name, "role": u.role,
                "phone": u.phone, "createdAt": u.createdAt.isoformat()
            }
            for u in users
        ],
        "total": total, "page": page, "pageSize": pageSize,
        "totalPages": (total + pageSize - 1) // pageSize,
    }


@router.put("/users/{user_id}")
def update_user(
    user_id: str,
    body: dict,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    allowed = {"name", "phone", "role"}
    for k, v in body.items():
        if k in allowed:
            setattr(user, k, v)
    db.commit()
    return {"message": "Updated"}


@router.delete("/users/{user_id}")
def delete_user(
    user_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(user)
    db.commit()
    return {"message": "Deleted"}


@router.get("/verifications")
def pending_verifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    query = (
        db.query(NurseProfile)
        .filter(NurseProfile.verifyStatus == "pending")
        .options(joinedload(NurseProfile.user), joinedload(NurseProfile.verifyDocs))
        .order_by(NurseProfile.createdAt.desc())
    )
    total = query.count()
    profiles = query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "data": [
            {
                "id": p.id, "userId": p.userId,
                "name": p.user.name if p.user else None,
                "email": p.user.email if p.user else None,
                "licenseNumber": p.licenseNumber,
                "yearsExperience": p.yearsExperience,
                "serviceCity": p.serviceCity,
                "verifyStatus": p.verifyStatus,
                "availStatus": p.availStatus,
                "createdAt": p.createdAt.isoformat(),
                "docs": [{"type": d.type, "fileUrl": d.fileUrl, "fileName": d.fileName} for d in p.verifyDocs],
            }
            for p in profiles
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.put("/nurses/{profile_id}/verify")
def verify_nurse(
    profile_id: str,
    body: dict,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    """body: {status: 'approved'|'rejected', note?: str}"""
    profile = db.query(NurseProfile).filter(NurseProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Nurse profile not found")

    new_status = body.get("status")
    if new_status not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="Status must be approved or rejected")

    profile.verifyStatus = new_status
    if "note" in body:
        profile.verifyNote = body["note"]
    if new_status == "approved":
        profile.isActive = True

    n = Notification(
        userId=profile.userId,
        type="verification_update",
        title="Verification Update",
        body=f"Your account has been {new_status}.",
        link="/nurse/verification",
    )
    db.add(n)
    db.commit()
    return {"message": f"Nurse {new_status}"}


@router.get("/nurses")
def list_all_nurses(
    verifyStatus: Optional[str] = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    query = db.query(NurseProfile).options(joinedload(NurseProfile.user))
    if verifyStatus:
        query = query.filter(NurseProfile.verifyStatus == verifyStatus)
    total = query.count()
    profiles = query.order_by(NurseProfile.createdAt.desc()).offset((page - 1) * pageSize).limit(pageSize).all()

    return {
        "data": [
            {
                "id": p.id, "userId": p.userId,
                "name": p.user.name if p.user else None,
                "email": p.user.email if p.user else None,
                "verifyStatus": p.verifyStatus,
                "availStatus": p.availStatus,
                "isActive": p.isActive,
                "serviceCity": p.serviceCity,
                "yearsExperience": p.yearsExperience,
                "createdAt": p.createdAt.isoformat(),
            }
            for p in profiles
        ],
        "total": total, "page": page, "pageSize": pageSize,
        "totalPages": (total + pageSize - 1) // pageSize,
    }


@router.get("/reports")
def list_reports(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    query = db.query(Report)
    if status:
        query = query.filter(Report.status == status)
    total = query.count()
    reports = query.order_by(Report.createdAt.desc()).offset((page - 1) * pageSize).limit(pageSize).all()

    return {
        "data": [
            {
                "id": r.id, "reporterId": r.reporterId, "targetId": r.targetId,
                "targetType": r.targetType, "reason": r.reason, "details": r.details,
                "status": r.status, "createdAt": r.createdAt.isoformat(),
            }
            for r in reports
        ],
        "total": total, "page": page, "pageSize": pageSize,
        "totalPages": (total + pageSize - 1) // pageSize,
    }


@router.put("/reports/{report_id}")
def update_report(
    report_id: str,
    body: dict,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if "status" in body:
        report.status = body["status"]
    db.commit()
    return {"message": "Updated"}


# ── Seed endpoint ──────────────────────────────────────────────────────────

@router.post("/seed")
def seed_data(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    from app.seed import run_seed
    run_seed(db)
    return {"message": "Database seeded successfully"}


# ── Reports (public) ──────────────────────────────────────────────────────

from fastapi import APIRouter as _AR
report_router = _AR(prefix="/api/reports", tags=["reports"])


@report_router.post("", response_model=ReportOut)
def create_report(
    body: ReportCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = Report(reporterId=current_user.id, **body.model_dump())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report

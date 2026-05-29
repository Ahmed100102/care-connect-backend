from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from typing import Optional

from app.database import get_db
from app.models import User, NurseProfile, ServiceRequest, Address, Conversation, Notification
from app.schemas import RequestCreate, RequestOut, RequestStatusUpdate
from app.auth import get_current_user, require_roles

router = APIRouter(prefix="/api/requests", tags=["requests"])


def _notify(db: Session, user_id: str, type: str, title: str, body: str, link: str = None):
    n = Notification(userId=user_id, type=type, title=title, body=body, link=link)
    db.add(n)


@router.get("", response_model=dict)
def list_requests(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    pageSize: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(ServiceRequest).options(
        joinedload(ServiceRequest.customer),
        joinedload(ServiceRequest.nurseProfile).joinedload(NurseProfile.user),
        joinedload(ServiceRequest.category),
        joinedload(ServiceRequest.address),
    )

    if current_user.role == "customer":
        query = query.filter(ServiceRequest.customerId == current_user.id)
    elif current_user.role == "nurse":
        profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
        if not profile:
            return {"data": [], "total": 0, "page": page, "pageSize": pageSize, "totalPages": 0}
        query = query.filter(ServiceRequest.nurseProfileId == profile.id)
    else:
        pass  # admin sees all

    if status:
        query = query.filter(ServiceRequest.status == status)

    query = query.order_by(ServiceRequest.createdAt.desc())
    total = query.count()
    items = query.offset((page - 1) * pageSize).limit(pageSize).all()

    return {
        "data": [RequestOut.model_validate(r).model_dump() for r in items],
        "total": total,
        "page": page,
        "pageSize": pageSize,
        "totalPages": (total + pageSize - 1) // pageSize,
    }


@router.post("", response_model=RequestOut)
def create_request(
    body: RequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("customer")),
):
    # Validate address belongs to customer
    if body.addressId:
        addr = db.query(Address).filter(
            Address.id == body.addressId, Address.userId == current_user.id
        ).first()
        if not addr:
            raise HTTPException(status_code=400, detail="Address not found or not yours")

    req = ServiceRequest(customerId=current_user.id, **body.model_dump())
    db.add(req)
    db.flush()

    # If direct mode with a specific nurse, open conversation automatically
    if body.nurseProfileId and body.mode == "direct":
        conv = Conversation(requestId=req.id, nurseProfileId=body.nurseProfileId)
        db.add(conv)
        # Notify nurse
        nurse_profile = db.query(NurseProfile).filter(NurseProfile.id == body.nurseProfileId).first()
        if nurse_profile:
            _notify(
                db, nurse_profile.userId,
                "new_request", "New Service Request",
                f"{current_user.name} sent you a new request: {body.title}",
                f"/nurse/requests/{req.id}",
            )

    db.commit()
    db.refresh(req)
    return RequestOut.model_validate(req)


@router.get("/{req_id}", response_model=RequestOut)
def get_request(
    req_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    req = db.query(ServiceRequest).filter(ServiceRequest.id == req_id).options(
        joinedload(ServiceRequest.customer),
        joinedload(ServiceRequest.nurseProfile).joinedload(NurseProfile.user),
        joinedload(ServiceRequest.category),
        joinedload(ServiceRequest.address),
    ).first()

    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    # Authorization check
    profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
    if current_user.role == "customer" and req.customerId != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden")
    if current_user.role == "nurse" and (not profile or req.nurseProfileId != profile.id):
        raise HTTPException(status_code=403, detail="Forbidden")

    return RequestOut.model_validate(req)


@router.put("/{req_id}/status", response_model=RequestOut)
def update_status(
    req_id: str,
    body: RequestStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    req = db.query(ServiceRequest).filter(ServiceRequest.id == req_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()

    allowed_transitions = {
        "nurse": {
            "pending": ["accepted", "declined"],
            "accepted": ["in_progress", "declined"],
            "in_progress": ["completed"],
        },
        "customer": {
            "pending": ["cancelled"],
            "accepted": ["cancelled"],
        },
        "admin": {
            "pending": ["cancelled", "accepted", "declined"],
            "accepted": ["cancelled", "completed"],
            "in_progress": ["completed", "cancelled"],
        },
    }

    role = current_user.role
    allowed = allowed_transitions.get(role, {}).get(req.status, [])
    if body.status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot transition from '{req.status}' to '{body.status}' as {role}"
        )

    # Nurse authorization
    if role == "nurse" and (not profile or req.nurseProfileId != profile.id):
        raise HTTPException(status_code=403, detail="Forbidden")
    # Customer authorization
    if role == "customer" and req.customerId != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden")

    req.status = body.status
    if body.agreedPrice is not None:
        req.agreedPrice = body.agreedPrice

    # Send notification
    if body.status == "accepted":
        _notify(db, req.customerId, "request_accepted", "Request Accepted",
                f"Your request '{req.title}' has been accepted.", f"/customer/requests/{req.id}")
    elif body.status == "declined":
        _notify(db, req.customerId, "request_declined", "Request Declined",
                f"Your request '{req.title}' was declined.", f"/customer/requests/{req.id}")
    elif body.status == "completed":
        _notify(db, req.customerId, "request_completed", "Request Completed",
                f"Your request '{req.title}' has been marked as completed.", f"/customer/requests/{req.id}")

    db.commit()
    db.refresh(req)
    return RequestOut.model_validate(req)


# ── Addresses ─────────────────────────────────────────────────────────────

from app.schemas import AddressOut, AddressCreate, AddressUpdate

address_router = APIRouter(prefix="/api/addresses", tags=["addresses"])


@address_router.get("", response_model=list)
def list_addresses(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("customer")),
):
    return [AddressOut.model_validate(a).model_dump()
            for a in db.query(Address).filter(Address.userId == current_user.id).all()]


@address_router.post("", response_model=AddressOut)
def create_address(
    body: AddressCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("customer")),
):
    if body.isDefault:
        db.query(Address).filter(Address.userId == current_user.id).update({"isDefault": False})
    addr = Address(userId=current_user.id, **body.model_dump())
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return addr


@address_router.put("/{addr_id}", response_model=AddressOut)
def update_address(
    addr_id: str,
    body: AddressUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("customer")),
):
    addr = db.query(Address).filter(Address.id == addr_id, Address.userId == current_user.id).first()
    if not addr:
        raise HTTPException(status_code=404, detail="Address not found")
    if body.isDefault:
        db.query(Address).filter(Address.userId == current_user.id).update({"isDefault": False})
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(addr, field, value)
    db.commit()
    db.refresh(addr)
    return addr


@address_router.delete("/{addr_id}")
def delete_address(
    addr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("customer")),
):
    addr = db.query(Address).filter(Address.id == addr_id, Address.userId == current_user.id).first()
    if not addr:
        raise HTTPException(status_code=404, detail="Address not found")
    db.delete(addr)
    db.commit()
    return {"message": "Deleted"}

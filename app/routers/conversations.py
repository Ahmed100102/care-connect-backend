from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from datetime import datetime, timezone

from app.database import get_db
from app.models import User, NurseProfile, ServiceRequest, Conversation, Message, Notification
from app.schemas import ConversationOut, MessageCreate, MessageOut
from app.auth import get_current_user, require_roles

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _notify(db: Session, user_id: str, type: str, title: str, body: str, link: str = None):
    n = Notification(userId=user_id, type=type, title=title, body=body, link=link)
    db.add(n)


@router.get("", response_model=list)
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "nurse":
        profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
        if not profile:
            return []
        convs = (
            db.query(Conversation)
            .filter(Conversation.nurseProfileId == profile.id)
            .options(
                joinedload(Conversation.request).joinedload(ServiceRequest.customer),
                joinedload(Conversation.nurseProfile).joinedload(NurseProfile.user),
            )
            .order_by(Conversation.lastMessageAt.desc())
            .all()
        )
    elif current_user.role == "customer":
        convs = (
            db.query(Conversation)
            .join(ServiceRequest, Conversation.requestId == ServiceRequest.id)
            .filter(ServiceRequest.customerId == current_user.id)
            .options(
                joinedload(Conversation.request).joinedload(ServiceRequest.customer),
                joinedload(Conversation.nurseProfile).joinedload(NurseProfile.user),
            )
            .order_by(Conversation.lastMessageAt.desc())
            .all()
        )
    else:
        convs = db.query(Conversation).options(
            joinedload(Conversation.request),
            joinedload(Conversation.nurseProfile).joinedload(NurseProfile.user),
        ).order_by(Conversation.lastMessageAt.desc()).all()

    result = []
    for c in convs:
        d = ConversationOut.model_validate(c).model_dump()
        d["messages"] = []  # Don't load messages in list view
        # Unread count
        unread = db.query(Message).filter(
            Message.conversationId == c.id,
            Message.isRead == False,
            Message.senderId != current_user.id,
        ).count()
        d["unreadCount"] = unread
        # Last message preview
        last = db.query(Message).filter(Message.conversationId == c.id).order_by(Message.createdAt.desc()).first()
        d["lastMessage"] = last.content if last else None
        result.append(d)
    return result


@router.get("/{conv_id}", response_model=ConversationOut)
def get_conversation(
    conv_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conv_id)
        .options(
            joinedload(Conversation.request).joinedload(ServiceRequest.customer),
            joinedload(Conversation.nurseProfile).joinedload(NurseProfile.user),
            joinedload(Conversation.messages).joinedload(Message.sender),
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    _check_conv_access(conv, current_user, db)

    # Mark messages as read
    db.query(Message).filter(
        Message.conversationId == conv_id,
        Message.senderId != current_user.id,
        Message.isRead == False,
    ).update({"isRead": True})
    db.commit()

    return conv


@router.post("/{conv_id}/messages", response_model=MessageOut)
def send_message(
    conv_id: str,
    body: MessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = db.query(Conversation).filter(Conversation.id == conv_id).options(
        joinedload(Conversation.request),
        joinedload(Conversation.nurseProfile),
    ).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    _check_conv_access(conv, current_user, db)

    msg = Message(
        conversationId=conv_id,
        senderId=current_user.id,
        content=body.content,
        type=body.type,
        offerAmount=body.offerAmount,
    )
    db.add(msg)

    conv.lastMessageAt = datetime.now(timezone.utc)

    # Notify the other party
    if current_user.role == "nurse":
        recipient_id = conv.request.customerId
        _notify(db, recipient_id, "new_message", "New Message",
                f"{current_user.name} sent you a message.", f"/customer/messages/{conv_id}")
    else:
        recipient_id = conv.nurseProfile.userId
        _notify(db, recipient_id, "new_message", "New Message",
                f"{current_user.name} sent you a message.", f"/nurse/messages/{conv_id}")

    db.commit()
    db.refresh(msg)
    return msg


@router.post("/start")
def start_conversation(
    request_id: str,
    nurse_profile_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("customer")),
):
    """Start or retrieve an existing conversation between customer's request and a nurse."""
    req = db.query(ServiceRequest).filter(
        ServiceRequest.id == request_id, ServiceRequest.customerId == current_user.id
    ).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    nurse = db.query(NurseProfile).filter(NurseProfile.id == nurse_profile_id).first()
    if not nurse:
        raise HTTPException(status_code=404, detail="Nurse not found")

    existing = db.query(Conversation).filter(
        Conversation.requestId == request_id, Conversation.nurseProfileId == nurse_profile_id
    ).first()

    if existing:
        return {"conversationId": existing.id}

    conv = Conversation(requestId=request_id, nurseProfileId=nurse_profile_id)
    db.add(conv)
    _notify(db, nurse.userId, "new_request", "New Request",
            f"{current_user.name} wants to chat about: {req.title}", f"/nurse/messages/{conv.id}")
    db.commit()
    db.refresh(conv)
    return {"conversationId": conv.id}


def _check_conv_access(conv: Conversation, current_user: User, db: Session):
    if current_user.role == "admin":
        return
    if current_user.role == "nurse":
        profile = db.query(NurseProfile).filter(NurseProfile.userId == current_user.id).first()
        if not profile or conv.nurseProfileId != profile.id:
            raise HTTPException(status_code=403, detail="Forbidden")
    elif current_user.role == "customer":
        if conv.request.customerId != current_user.id:
            raise HTTPException(status_code=403, detail="Forbidden")

from sqlalchemy import Column, String, Boolean, Integer, Float, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime, timezone
import uuid

from app.database import Base


def gen_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=gen_id)
    email = Column(String, unique=True, nullable=False, index=True)
    password = Column(String, nullable=False)
    name = Column(String, nullable=False)
    role = Column(String, default="customer")   # customer | nurse | admin
    phone = Column(String, nullable=True)
    avatar = Column(String, nullable=True)
    createdAt = Column(DateTime, default=utcnow)
    updatedAt = Column(DateTime, default=utcnow, onupdate=utcnow)

    addresses = relationship("Address", back_populates="user", cascade="all, delete-orphan")
    customerRequests = relationship("ServiceRequest", foreign_keys="ServiceRequest.customerId", back_populates="customer")
    sentMessages = relationship("Message", foreign_keys="Message.senderId", back_populates="sender")
    givenReviews = relationship("Review", foreign_keys="Review.reviewerId", back_populates="reviewer")
    notifications = relationship("Notification", foreign_keys="Notification.userId", back_populates="user")
    nurseProfile = relationship("NurseProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")


class NurseProfile(Base):
    __tablename__ = "nurse_profiles"

    id = Column(String, primary_key=True, default=gen_id)
    userId = Column(String, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    bio = Column(Text, nullable=True)
    licenseNumber = Column(String, nullable=True)
    yearsExperience = Column(Integer, nullable=True)
    languages = Column(String, default="Arabic, French")
    verifyStatus = Column(String, default="pending")   # pending | approved | rejected
    verifyNote = Column(Text, nullable=True)
    availStatus = Column(String, default="offline")    # available | busy | offline
    workingHours = Column(Text, nullable=True)         # JSON string
    serviceAreaJson = Column(Text, nullable=True)      # JSON string {lat, lng, radiusKm}
    serviceCity = Column(String, nullable=True)
    isActive = Column(Boolean, default=False)
    createdAt = Column(DateTime, default=utcnow)
    updatedAt = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="nurseProfile")
    services = relationship("NurseService", back_populates="nurseProfile", cascade="all, delete-orphan")
    verifyDocs = relationship("VerifyDocument", back_populates="nurseProfile", cascade="all, delete-orphan")
    nurseRequests = relationship("ServiceRequest", foreign_keys="ServiceRequest.nurseProfileId", back_populates="nurseProfile")
    receivedReviews = relationship("Review", foreign_keys="Review.nurseProfileId", back_populates="nurseProfile")
    conversations = relationship("Conversation", back_populates="nurseProfile")


class NurseService(Base):
    __tablename__ = "nurse_services"

    id = Column(String, primary_key=True, default=gen_id)
    nurseProfileId = Column(String, ForeignKey("nurse_profiles.id", ondelete="CASCADE"), nullable=False)
    categoryId = Column(String, ForeignKey("service_categories.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    priceMode = Column(String, default="negotiable")
    priceFrom = Column(Float, nullable=True)
    priceTo = Column(Float, nullable=True)
    durationMin = Column(Integer, nullable=True)
    isActive = Column(Boolean, default=True)
    createdAt = Column(DateTime, default=utcnow)

    nurseProfile = relationship("NurseProfile", back_populates="services")
    category = relationship("ServiceCategory", back_populates="services")


class ServiceCategory(Base):
    __tablename__ = "service_categories"

    id = Column(String, primary_key=True, default=gen_id)
    name = Column(String, unique=True, nullable=False)
    icon = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    isActive = Column(Boolean, default=True)
    order = Column(Integer, default=0)
    createdAt = Column(DateTime, default=utcnow)

    services = relationship("NurseService", back_populates="category")
    requests = relationship("ServiceRequest", back_populates="category")


class VerifyDocument(Base):
    __tablename__ = "verify_documents"

    id = Column(String, primary_key=True, default=gen_id)
    nurseProfileId = Column(String, ForeignKey("nurse_profiles.id", ondelete="CASCADE"), nullable=False)
    type = Column(String, nullable=False)
    fileUrl = Column(String, nullable=False)
    fileName = Column(String, nullable=False)
    uploadedAt = Column(DateTime, default=utcnow)

    nurseProfile = relationship("NurseProfile", back_populates="verifyDocs")


class Address(Base):
    __tablename__ = "addresses"

    id = Column(String, primary_key=True, default=gen_id)
    userId = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    label = Column(String, nullable=False)
    street = Column(String, nullable=False)
    city = Column(String, nullable=False)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    isDefault = Column(Boolean, default=False)
    createdAt = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="addresses")
    requests = relationship("ServiceRequest", back_populates="address")


class ServiceRequest(Base):
    __tablename__ = "service_requests"

    id = Column(String, primary_key=True, default=gen_id)
    customerId = Column(String, ForeignKey("users.id"), nullable=False)
    nurseProfileId = Column(String, ForeignKey("nurse_profiles.id"), nullable=True)
    categoryId = Column(String, ForeignKey("service_categories.id"), nullable=True)
    addressId = Column(String, ForeignKey("addresses.id"), nullable=True)
    type = Column(String, default="listed")    # listed | custom
    mode = Column(String, default="direct")    # direct | broadcast
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    desiredDate = Column(DateTime, nullable=True)
    status = Column(String, default="pending") # pending | accepted | in_progress | completed | cancelled | declined
    agreedPrice = Column(Float, nullable=True)
    patientNotes = Column(Text, nullable=True)
    attachments = Column(Text, nullable=True)  # JSON array of file URLs
    expiresAt = Column(DateTime, nullable=True)
    createdAt = Column(DateTime, default=utcnow)
    updatedAt = Column(DateTime, default=utcnow, onupdate=utcnow)

    customer = relationship("User", foreign_keys=[customerId], back_populates="customerRequests")
    nurseProfile = relationship("NurseProfile", foreign_keys=[nurseProfileId], back_populates="nurseRequests")
    category = relationship("ServiceCategory", back_populates="requests")
    address = relationship("Address", back_populates="requests")
    conversations = relationship("Conversation", back_populates="request", cascade="all, delete-orphan")
    review = relationship("Review", back_populates="request", uselist=False)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (UniqueConstraint("requestId", "nurseProfileId"),)

    id = Column(String, primary_key=True, default=gen_id)
    requestId = Column(String, ForeignKey("service_requests.id", ondelete="CASCADE"), nullable=False)
    nurseProfileId = Column(String, ForeignKey("nurse_profiles.id"), nullable=False)
    status = Column(String, default="open")   # open | closed
    lastMessageAt = Column(DateTime, nullable=True)
    createdAt = Column(DateTime, default=utcnow)

    request = relationship("ServiceRequest", back_populates="conversations")
    nurseProfile = relationship("NurseProfile", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.createdAt")


class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, default=gen_id)
    conversationId = Column(String, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    senderId = Column(String, ForeignKey("users.id"), nullable=False)
    type = Column(String, default="text")   # text | offer | system
    content = Column(Text, nullable=False)
    offerAmount = Column(Float, nullable=True)
    isRead = Column(Boolean, default=False)
    createdAt = Column(DateTime, default=utcnow)

    conversation = relationship("Conversation", back_populates="messages")
    sender = relationship("User", foreign_keys=[senderId], back_populates="sentMessages")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(String, primary_key=True, default=gen_id)
    requestId = Column(String, ForeignKey("service_requests.id"), unique=True, nullable=False)
    reviewerId = Column(String, ForeignKey("users.id"), nullable=False)
    nurseProfileId = Column(String, ForeignKey("nurse_profiles.id"), nullable=False)
    rating = Column(Integer, nullable=False)
    qualityRating = Column(Integer, nullable=True)
    commRating = Column(Integer, nullable=True)
    punctRating = Column(Integer, nullable=True)
    comment = Column(Text, nullable=True)
    reviewType = Column(String, default="service")   # service | platform
    createdAt = Column(DateTime, default=utcnow)

    request = relationship("ServiceRequest", back_populates="review")
    reviewer = relationship("User", foreign_keys=[reviewerId], back_populates="givenReviews")
    nurseProfile = relationship("NurseProfile", foreign_keys=[nurseProfileId], back_populates="receivedReviews")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String, primary_key=True, default=gen_id)
    userId = Column(String, ForeignKey("users.id"), nullable=False)
    type = Column(String, nullable=False)
    title = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    link = Column(String, nullable=True)
    isRead = Column(Boolean, default=False)
    createdAt = Column(DateTime, default=utcnow)

    user = relationship("User", foreign_keys=[userId], back_populates="notifications")


class Report(Base):
    __tablename__ = "reports"

    id = Column(String, primary_key=True, default=gen_id)
    reporterId = Column(String, nullable=False)
    targetId = Column(String, nullable=False)
    targetType = Column(String, nullable=False)   # user | nurse | request
    reason = Column(String, nullable=False)
    details = Column(Text, nullable=True)
    status = Column(String, default="open")   # open | resolved | dismissed
    createdAt = Column(DateTime, default=utcnow)

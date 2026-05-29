from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional, List, Any
from datetime import datetime


# ── Shared ─────────────────────────────────────────────────────────────────

class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ── Auth ────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    role: str = "customer"   # customer | nurse
    phone: Optional[str] = None

class UserOut(OrmModel):
    id: str
    email: str
    name: str
    role: str
    phone: Optional[str] = None
    avatar: Optional[str] = None
    createdAt: datetime

class NurseProfileMinimal(OrmModel):
    id: str
    verifyStatus: str
    availStatus: str
    isActive: bool
    serviceCity: Optional[str] = None

class UserWithProfile(UserOut):
    nurseProfile: Optional[NurseProfileMinimal] = None

class AuthResponse(BaseModel):
    token: str
    user: UserWithProfile


# ── Categories ──────────────────────────────────────────────────────────────

class CategoryOut(OrmModel):
    id: str
    name: str
    icon: Optional[str] = None
    description: Optional[str] = None
    isActive: bool
    order: int

class CategoryCreate(BaseModel):
    name: str
    icon: Optional[str] = None
    description: Optional[str] = None
    order: int = 0

class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    icon: Optional[str] = None
    description: Optional[str] = None
    isActive: Optional[bool] = None
    order: Optional[int] = None


# ── Nurse Service ────────────────────────────────────────────────────────────

class NurseServiceOut(OrmModel):
    id: str
    nurseProfileId: str
    categoryId: str
    title: str
    description: Optional[str] = None
    priceMode: str
    priceFrom: Optional[float] = None
    priceTo: Optional[float] = None
    durationMin: Optional[int] = None
    isActive: bool
    createdAt: datetime
    category: Optional[CategoryOut] = None

class NurseServiceCreate(BaseModel):
    categoryId: str
    title: str
    description: Optional[str] = None
    priceMode: str = "negotiable"
    priceFrom: Optional[float] = None
    priceTo: Optional[float] = None
    durationMin: Optional[int] = None

class NurseServiceUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priceMode: Optional[str] = None
    priceFrom: Optional[float] = None
    priceTo: Optional[float] = None
    durationMin: Optional[int] = None
    isActive: Optional[bool] = None


# ── Nurse Profile ─────────────────────────────────────────────────────────

class ReviewSummary(OrmModel):
    id: str
    rating: int
    comment: Optional[str] = None
    createdAt: datetime
    reviewer: Optional[UserOut] = None

class NurseProfileOut(OrmModel):
    id: str
    userId: str
    bio: Optional[str] = None
    licenseNumber: Optional[str] = None
    yearsExperience: Optional[int] = None
    languages: str
    verifyStatus: str
    availStatus: str
    serviceCity: Optional[str] = None
    serviceAreaJson: Optional[str] = None
    workingHours: Optional[str] = None
    isActive: bool
    createdAt: datetime
    user: Optional[UserOut] = None
    services: List[NurseServiceOut] = []
    receivedReviews: List[ReviewSummary] = []

class NurseListItem(OrmModel):
    id: str
    userId: str
    bio: Optional[str] = None
    yearsExperience: Optional[int] = None
    languages: str
    verifyStatus: str
    availStatus: str
    serviceCity: Optional[str] = None
    isActive: bool
    avgRating: Optional[float] = None
    reviewCount: int = 0
    user: Optional[UserOut] = None
    services: List[NurseServiceOut] = []

class NurseProfileUpdate(BaseModel):
    bio: Optional[str] = None
    licenseNumber: Optional[str] = None
    yearsExperience: Optional[int] = None
    languages: Optional[str] = None
    serviceCity: Optional[str] = None
    serviceAreaJson: Optional[str] = None
    workingHours: Optional[str] = None
    availStatus: Optional[str] = None
    isActive: Optional[bool] = None

class NurseProfileCreate(BaseModel):
    bio: Optional[str] = None
    licenseNumber: Optional[str] = None
    yearsExperience: Optional[int] = None
    languages: str = "Arabic, French"
    serviceCity: Optional[str] = None


# ── Address ──────────────────────────────────────────────────────────────────

class AddressOut(OrmModel):
    id: str
    userId: str
    label: str
    street: str
    city: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    isDefault: bool
    createdAt: datetime

class AddressCreate(BaseModel):
    label: str
    street: str
    city: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    isDefault: bool = False

class AddressUpdate(BaseModel):
    label: Optional[str] = None
    street: Optional[str] = None
    city: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    isDefault: Optional[bool] = None


# ── Service Requests ──────────────────────────────────────────────────────

class RequestCreate(BaseModel):
    title: str
    description: Optional[str] = None
    categoryId: Optional[str] = None
    nurseProfileId: Optional[str] = None
    addressId: Optional[str] = None
    type: str = "listed"
    mode: str = "direct"
    desiredDate: Optional[datetime] = None
    patientNotes: Optional[str] = None
    expiresAt: Optional[datetime] = None

class RequestStatusUpdate(BaseModel):
    status: str
    agreedPrice: Optional[float] = None

class RequestOut(OrmModel):
    id: str
    customerId: str
    nurseProfileId: Optional[str] = None
    categoryId: Optional[str] = None
    addressId: Optional[str] = None
    type: str
    mode: str
    title: str
    description: Optional[str] = None
    desiredDate: Optional[datetime] = None
    status: str
    agreedPrice: Optional[float] = None
    patientNotes: Optional[str] = None
    createdAt: datetime
    updatedAt: datetime
    customer: Optional[UserOut] = None
    nurseProfile: Optional[NurseListItem] = None
    category: Optional[CategoryOut] = None
    address: Optional[AddressOut] = None


# ── Messages & Conversations ──────────────────────────────────────────────

class MessageOut(OrmModel):
    id: str
    conversationId: str
    senderId: str
    type: str
    content: str
    offerAmount: Optional[float] = None
    isRead: bool
    createdAt: datetime
    sender: Optional[UserOut] = None

class MessageCreate(BaseModel):
    content: str
    type: str = "text"
    offerAmount: Optional[float] = None

class ConversationOut(OrmModel):
    id: str
    requestId: str
    nurseProfileId: str
    status: str
    lastMessageAt: Optional[datetime] = None
    createdAt: datetime
    request: Optional[RequestOut] = None
    nurseProfile: Optional[NurseListItem] = None
    messages: List[MessageOut] = []


# ── Reviews ──────────────────────────────────────────────────────────────────

class ReviewCreate(BaseModel):
    requestId: str
    nurseProfileId: str
    rating: int
    qualityRating: Optional[int] = None
    commRating: Optional[int] = None
    punctRating: Optional[int] = None
    comment: Optional[str] = None
    reviewType: str = "service"

class ReviewOut(OrmModel):
    id: str
    requestId: str
    reviewerId: str
    nurseProfileId: str
    rating: int
    qualityRating: Optional[int] = None
    commRating: Optional[int] = None
    punctRating: Optional[int] = None
    comment: Optional[str] = None
    reviewType: str
    createdAt: datetime
    reviewer: Optional[UserOut] = None


# ── Notifications ─────────────────────────────────────────────────────────

class NotificationOut(OrmModel):
    id: str
    userId: str
    type: str
    title: str
    body: str
    link: Optional[str] = None
    isRead: bool
    createdAt: datetime


# ── Reports ──────────────────────────────────────────────────────────────────

class ReportCreate(BaseModel):
    targetId: str
    targetType: str
    reason: str
    details: Optional[str] = None

class ReportOut(OrmModel):
    id: str
    reporterId: str
    targetId: str
    targetType: str
    reason: str
    details: Optional[str] = None
    status: str
    createdAt: datetime


# ── User Updates ──────────────────────────────────────────────────────────

class UserUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    avatar: Optional[str] = None


# ── Pagination ────────────────────────────────────────────────────────────

class PaginatedResponse(BaseModel):
    data: List[Any]
    total: int
    page: int
    pageSize: int
    totalPages: int

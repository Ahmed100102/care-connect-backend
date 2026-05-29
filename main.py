from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, Base
from app.config import FRONTEND_URL
from app.routers import auth, categories, nurses, requests, conversations, reviews, notifications, admin

# Create all DB tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="CareConnect API",
    description="Home nursing marketplace backend",
    version="1.0.0",
)

# CORS — allow the Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, "http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(nurses.router)
app.include_router(requests.router)
app.include_router(requests.address_router)
app.include_router(conversations.router)
app.include_router(reviews.router)
app.include_router(notifications.router)
app.include_router(admin.router)
app.include_router(admin.report_router)


@app.get("/")
def root():
    return {"message": "CareConnect API is running", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "ok"}

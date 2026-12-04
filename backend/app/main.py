
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db, create_tables
from app.routes import auth, documents, chat, admin, audit_logs




from fastapi.middleware.cors import CORSMiddleware




@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version,
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
    # Existing local Vite development
    "http://localhost:5173",
    "http://127.0.0.1:5173",

    # Docker frontend
    "http://localhost:3000",
    "http://127.0.0.1:3000",
],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["General"])
def home():
    return {
        "message": "SecureDocs AI is running"
    }


@app.get("/health", tags=["General"])
def health_check():
    return {
        "status": "healthy"
    }


@app.get("/health/database", tags=["Database"])
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "database": "connected",
        "status": "healthy"
    }



app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)

# Admin routes
app.include_router(admin.router)

# Admin audit logs
app.include_router(
    audit_logs.router,
    prefix="/admin",
    tags=["Admin Audit Logs"],
)

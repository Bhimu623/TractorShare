import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine, Base
from app.routers import auth, equipment, rentals

# Define static directories
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all database tables on startup
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=settings.PROJECT_DESCRIPTION,
    version=settings.PROJECT_VERSION,
    lifespan=lifespan
)

# Enable CORS for local development flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def no_cache_frontend(request, call_next):
    """
    Force browsers to revalidate the HTML/JS/CSS on every load.

    Without this, browsers may heuristically cache index.html and the static
    scripts and keep running stale session code (e.g. the old localStorage,
    shared-across-tabs session) long after the files on disk changed.
    API responses are not affected.
    """
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response

# Include API Routers
app.include_router(auth.router)
app.include_router(equipment.router)
app.include_router(rentals.router)

# Mount static files directory if it exists
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/api/health", tags=["Health"])
def health_check():
    """
    Application health status endpoint.
    """
    return {
        "status": "healthy",
        "app": settings.PROJECT_NAME,
        "version": settings.PROJECT_VERSION
    }


@app.get("/", include_in_schema=False)
def serve_frontend():
    """
    Serve the mobile-first frontend single page application.
    """
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return JSONResponse(
        content={
            "message": "Welcome to Farmer Equipment Rental API",
            "docs": "/docs",
            "health": "/api/health"
        }
    )


# Catch-all route to support client-side view routing directly
@app.get("/{full_path:path}", include_in_schema=False)
def catch_all(full_path: str):
    # Only route HTML if it's not an API or static call
    if not full_path.startswith("api/") and not full_path.startswith("static/") and not full_path.startswith("docs") and not full_path.startswith("openapi.json"):
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
    return JSONResponse(status_code=404, content={"detail": "Not Found"})

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import settings
from app.api.v1 import (
    health, auth_routes, profiles, documents, opportunities, matches, applications, approvals, locations, cv_routes
)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="SavemyIT API — Personal Application Agent with Live Discovery & Account Management"
)

logger = logging.getLogger("savemyit.api")

# Enable CORS for the configured frontend origins only.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith(settings.API_V1_STR):
        # API responses carry personal data; never let shared caches keep them.
        response.headers.setdefault("Cache-Control", "no-store")
    if settings.is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception):
    # Log the type server-side; never return stack traces or internal details to clients.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "An unexpected error occurred. Please try again."})

# Mount API routers
app.include_router(health.router, prefix=settings.API_V1_STR, tags=["Health"])
app.include_router(auth_routes.router, prefix=f"{settings.API_V1_STR}/auth", tags=["Auth"])
app.include_router(profiles.router, prefix=f"{settings.API_V1_STR}/profile", tags=["Profile"])
app.include_router(documents.router, prefix=f"{settings.API_V1_STR}/documents", tags=["Documents"])
app.include_router(opportunities.router, prefix=f"{settings.API_V1_STR}/opportunities", tags=["Opportunities"])
app.include_router(matches.router, prefix=f"{settings.API_V1_STR}/matches", tags=["Matches"])
app.include_router(applications.router, prefix=f"{settings.API_V1_STR}/applications", tags=["Applications"])
app.include_router(approvals.router, prefix=f"{settings.API_V1_STR}/approvals", tags=["Approvals"])
app.include_router(locations.router, prefix=f"{settings.API_V1_STR}/locations", tags=["Locations"])
app.include_router(cv_routes.router, prefix=f"{settings.API_V1_STR}/cv", tags=["CV & AI Intelligence"])

@app.get("/")
def root():
    return {
        "message": "Welcome to SavemyIT Multi-User API",
        "docs_url": "/docs",
        "health": f"{settings.API_V1_STR}/health"
    }

@app.get("/health", tags=["Health"])
def health_check():
    """Root-level unauthenticated health check endpoint for cloud platforms & load balancers."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT
    }

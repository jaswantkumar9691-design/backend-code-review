from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app import models  # noqa: F401  registers models before create_all
from app.routers import auth, reviews

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI Code Review Assistant API",
    description=(
        "Upload or paste Python code and get an automated review combining "
        "Pylint, Bandit, and Radon static analysis with an optional "
        "AI-generated review (bugs, security issues, refactoring advice)."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this to your frontend's origin in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(reviews.router)


@app.get("/api/health", tags=["Health"])
def health():
    from app.services.ai_service import is_configured
    return {"status": "ok", "service": "AI Code Review Assistant API", "ai_review_enabled": is_configured()}

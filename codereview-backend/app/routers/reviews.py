from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import settings
from app.models.user import User
from app.models.review import Review, ReviewFinding, ReviewStatus
from app.schemas.review import ReviewCreate, ReviewDetailOut, ReviewSummaryOut
from app.auth.dependencies import get_current_user, get_owned_review
from app.services import analysis

router = APIRouter(prefix="/api/reviews", tags=["Code Review"])


def _persist_review(db: Session, owner_id: int, title: str, combined_source: str, result: dict) -> Review:
    review = Review(
        owner_id=owner_id,
        title=title,
        source_code=combined_source,
        status=ReviewStatus.COMPLETE,
        quality_score=result["quality_score"],
        pylint_score=result["pylint_score"],
        maintainability_index=result["maintainability_index"],
        avg_cyclomatic_complexity=result["avg_cyclomatic_complexity"],
        total_lines=result["total_lines"],
        function_count=result["function_count"],
        class_count=result["class_count"],
        bandit_issue_count=result["bandit_issue_count"],
        ai_summary=result["ai_summary"],
        ai_available=result["ai_available"],
    )
    db.add(review)
    db.commit()
    db.refresh(review)

    for f in result["findings"]:
        db.add(ReviewFinding(
            review_id=review.id,
            source=f["source"],
            severity=f["severity"],
            message=f["message"],
            file_name=f.get("file_name"),
            line_number=f.get("line_number"),
            rule_id=f.get("rule_id"),
        ))
    db.commit()
    db.refresh(review)
    return review


@router.post("/paste", response_model=ReviewDetailOut, status_code=201)
def submit_pasted_code(
    payload: ReviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not payload.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty.")

    try:
        result = analysis.analyze_source(payload.code, filename=payload.title)
    except Exception as e:
        review = Review(
            owner_id=current_user.id, title=payload.title, source_code=payload.code,
            status=ReviewStatus.FAILED, error_message=str(e),
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")

    review = _persist_review(db, current_user.id, payload.title, payload.code, result)
    return review


@router.post("/upload", response_model=ReviewDetailOut, status_code=201)
async def submit_uploaded_files(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if len(files) > settings.MAX_FILES_PER_SUBMISSION:
        raise HTTPException(status_code=400, detail=f"Max {settings.MAX_FILES_PER_SUBMISSION} files per submission.")

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    file_pairs: list[tuple[str, str]] = []
    for f in files:
        if not f.filename.endswith((".py",)):
            raise HTTPException(status_code=400, detail=f"Only .py files are supported (got {f.filename}).")
        content = await f.read()
        if len(content) > max_bytes:
            raise HTTPException(status_code=400, detail=f"{f.filename} exceeds the {settings.MAX_UPLOAD_MB}MB limit.")
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail=f"{f.filename} is not valid UTF-8 text.")
        file_pairs.append((f.filename, text))

    title = files[0].filename if len(files) == 1 else f"{len(files)} files uploaded"

    try:
        result = analysis.analyze_submission(file_pairs)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")

    review = _persist_review(db, current_user.id, title, result["combined_source"], result)
    return review


@router.get("", response_model=list[ReviewSummaryOut])
def list_reviews(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return (
        db.query(Review)
        .filter(Review.owner_id == current_user.id)
        .order_by(Review.id.desc())
        .all()
    )


@router.get("/{review_id}", response_model=ReviewDetailOut)
def get_review(review: Review = Depends(get_owned_review)):
    return review


@router.delete("/{review_id}", status_code=204)
def delete_review(review: Review = Depends(get_owned_review), db: Session = Depends(get_db)):
    db.delete(review)
    db.commit()
    return None

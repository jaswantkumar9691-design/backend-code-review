from datetime import datetime
from pydantic import BaseModel, ConfigDict

from app.models.review import ReviewStatus


class ReviewCreate(BaseModel):
    """Used for the paste-code flow (JSON body). File uploads are handled
    separately via multipart form fields in the router."""
    title: str = "Pasted snippet"
    code: str


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    severity: str
    message: str
    suggestion: str | None
    file_name: str | None
    line_number: int | None
    rule_id: str | None


class ReviewSummaryOut(BaseModel):
    """Lightweight shape for the reviews list page."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    status: ReviewStatus
    quality_score: float | None
    bandit_issue_count: int | None
    created_at: datetime


class ReviewDetailOut(ReviewSummaryOut):
    source_code: str
    error_message: str | None
    pylint_score: float | None
    maintainability_index: float | None
    avg_cyclomatic_complexity: float | None
    total_lines: int | None
    function_count: int | None
    class_count: int | None
    ai_summary: str | None
    ai_available: str
    findings: list[FindingOut]

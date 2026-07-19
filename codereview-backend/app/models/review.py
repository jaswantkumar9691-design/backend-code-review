import enum
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum, Text, Float
from sqlalchemy.orm import relationship

from app.database import Base


class ReviewStatus(str, enum.Enum):
    PENDING = "PENDING"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"


class Review(Base):
    """
    One code submission and its full analysis result: static analysis
    metrics (Pylint/Bandit/Radon) plus an optional AI-generated review.
    Individual issues are stored separately in ReviewFinding rows.
    """
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    title = Column(String(255), nullable=False)          # filename, or "Pasted snippet"
    source_code = Column(Text, nullable=False)             # the code that was analyzed
    status = Column(Enum(ReviewStatus), default=ReviewStatus.PENDING, nullable=False)
    error_message = Column(Text, nullable=True)

    # --- Static analysis metrics ---
    quality_score = Column(Float, nullable=True)           # 0-100, overall
    pylint_score = Column(Float, nullable=True)             # 0-10, pylint's own rating
    maintainability_index = Column(Float, nullable=True)    # 0-100, radon MI
    avg_cyclomatic_complexity = Column(Float, nullable=True)
    total_lines = Column(Integer, nullable=True)
    function_count = Column(Integer, nullable=True)
    class_count = Column(Integer, nullable=True)
    bandit_issue_count = Column(Integer, nullable=True)

    # --- AI review ---
    ai_summary = Column(Text, nullable=True)
    ai_available = Column(String(10), default="no")         # "yes" | "no" — whether AI ran

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    owner = relationship("User", back_populates="reviews")
    findings = relationship("ReviewFinding", back_populates="review", cascade="all, delete-orphan")


class ReviewFinding(Base):
    """A single issue surfaced by Pylint, Bandit, or the AI reviewer."""
    __tablename__ = "review_findings"

    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(Integer, ForeignKey("reviews.id"), nullable=False, index=True)

    source = Column(String(20), nullable=False)    # PYLINT | BANDIT | AI
    severity = Column(String(20), nullable=False)   # error/warning/convention/refactor, or high/medium/low
    message = Column(Text, nullable=False)
    suggestion = Column(Text, nullable=True)
    file_name = Column(String(255), nullable=True)
    line_number = Column(Integer, nullable=True)
    rule_id = Column(String(100), nullable=True)     # pylint symbol / bandit test_id

    review = relationship("Review", back_populates="findings")

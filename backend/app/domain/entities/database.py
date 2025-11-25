"""
Database models for chat history
"""
import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    create_engine,
    Column,
    String,
    Text,
    DateTime,
    ForeignKey,
    Boolean,
    Integer,
    Enum as SQLEnum,
    CheckConstraint,
)
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

from app.core.config import settings


# Enums for feedback system
class FeedbackType(str, Enum):
    """Types of feedback that can be given on messages"""

    THUMBS_UP = "thumbs_up"
    THUMBS_DOWN = "thumbs_down"
    REPORT_ISSUE = "report_issue"


class IssueCategory(str, Enum):
    """Categories for issues reported in feedback"""

    ACCURACY = "accuracy"
    BUG = "bug"
    INAPPROPRIATE = "inappropriate"
    OTHER = "other"


# Rating constraints constants
RATING_MIN = 1
RATING_MAX = 5


# Create PostgreSQL engine with optimized connection pooling from config
engine = create_engine(
    settings.DATABASE_URL,
    **settings.SQLALCHEMY_ENGINE_OPTIONS,
    echo=False,  # Disable SQL logging in production
    connect_args={
        "connect_timeout": 60,
        "keepalives_idle": 30,
        "keepalives_interval": 5,
        "keepalives_count": 5,
    }
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class ChatSession(Base):
    """Chat session model"""
    __tablename__ = "chat_sessions"

    session_id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=True)  # Auto-generated from first message
    persona = Column(String, nullable=False)  # elev, profesor, parinte
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))
    is_active = Column(Boolean, default=True)

    # Relationship to messages
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")


class ChatMessage(Base):
    """Chat message model"""
    __tablename__ = "chat_messages"

    id = Column(String, primary_key=True, index=True)  # UUID
    session_id = Column(String, ForeignKey("chat_sessions.session_id"), nullable=False)
    role = Column(String, nullable=False)  # system, user, assistant
    content = Column(Text, nullable=False)
    sources = Column(Text, nullable=True)  # JSON string of sources
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationship to session
    session = relationship("ChatSession", back_populates="messages")
    # Relationship to feedback
    feedback = relationship(
        "MessageFeedback", back_populates="message", cascade="all, delete-orphan"
    )


class MessageFeedback(Base):
    """Feedback for chat messages"""

    __tablename__ = "message_feedback"

    id = Column(
        String, primary_key=True, index=True, default=lambda: str(uuid.uuid4())
    )  # UUID
    message_id = Column(
        String, ForeignKey("chat_messages.id"), nullable=False, index=True
    )
    feedback_type = Column(SQLEnum(FeedbackType), nullable=False, index=True)
    rating = Column(
        Integer,
        nullable=True,
        comment=f"Rating from {RATING_MIN}-{RATING_MAX} for positive feedback (DB constraint enforced). If an invalid rating is provided, a database error (e.g., IntegrityError) will be raised.",
    )
    issue_category = Column(SQLEnum(IssueCategory), nullable=True, index=True)
    comment = Column(Text, nullable=True)
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), index=True
    )
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    is_active = Column(Boolean, default=True, index=True)

    # Relationship to message
    message = relationship("ChatMessage", back_populates="feedback")

    # Table constraints
    __table_args__ = (
        CheckConstraint(
            f"rating >= {RATING_MIN} AND rating <= {RATING_MAX}",
            name="rating_range_check",
        ),
    )


# Create tables
def create_tables():
    """Create all database tables"""
    Base.metadata.create_all(bind=engine)


# Dependency to get database session
def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

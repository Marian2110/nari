"""
Database models for chat history
"""
from datetime import datetime, timezone

from sqlalchemy import create_engine, Column, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

from app.core.config import settings

# Create PostgreSQL engine with optimized connection pooling
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=20,  # Increased from 10
    max_overflow=30,  # Increased from 20
    pool_pre_ping=True,
    pool_recycle=300,  # 5 minutes
    pool_timeout=60,  # Increased timeout from 30 to 60 seconds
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

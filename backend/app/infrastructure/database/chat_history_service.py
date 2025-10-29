"""
Chat history service for managing chat sessions and messages
"""
import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.domain.entities.database import ChatSession, ChatMessage


class ChatHistoryService:
    """Service for managing chat history"""

    def __init__(self, db: Session):
        self.db = db

    def create_session(self, session_id: str, persona: str, title: Optional[str] = None) -> ChatSession:
        """Create a new chat session"""
        session = ChatSession(
            session_id=session_id,
            persona=persona,
            title=title or "Nova conversație"
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session

    def get_session(self, session_id: str) -> Optional[ChatSession]:
        """Get chat session by ID"""
        return self.db.query(ChatSession).filter(ChatSession.session_id == session_id).first()

    def get_or_create_session(self, session_id: str, persona: str) -> ChatSession:
        """Get existing session or create new one"""
        session = self.get_session(session_id)
        if not session:
            session = self.create_session(session_id, persona)
        return session

    def update_session_title(self, session_id: str, title: str) -> Optional[ChatSession]:
        """Update session title"""
        session = self.get_session(session_id)
        if session:
            session.title = title
            session.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(session)
        return session

    def add_message(
            self,
            session_id: str,
            role: str,
            content: str,
            sources: Optional[List[Dict[str, Any]]] = None
    ) -> ChatMessage:
        """Add a message to a session"""
        message = ChatMessage(
            id=str(uuid.uuid4()),
            session_id=session_id,
            role=role,
            content=content,
            sources=json.dumps(sources) if sources else None
        )
        self.db.add(message)

        # Update session timestamp
        session = self.get_session(session_id)
        if session:
            session.updated_at = datetime.now(timezone.utc)

            # Auto-generate title from first user message
            if not session.title or session.title == "Nova conversație":
                if role == "user" and content.strip():
                    # Use first 50 characters as title
                    title = content.strip()[:50]
                    if len(content.strip()) > 50:
                        title += "..."
                    session.title = title

        self.db.commit()
        self.db.refresh(message)
        return message

    def get_session_messages(self, session_id: str) -> List[ChatMessage]:
        """Get all messages for a session"""
        return (
            self.db.query(ChatMessage)
            .filter(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at)
            .all()
        )

    def get_user_sessions(self, limit: int = 50) -> List[ChatSession]:
        """Get all chat sessions ordered by last update"""
        return (
            self.db.query(ChatSession)
            .filter(ChatSession.is_active.is_(True))
            .order_by(desc(ChatSession.updated_at))
            .limit(limit)
            .all()
        )

    def get_user_sessions_with_counts(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get all chat sessions with message counts in a single optimized query"""
        from sqlalchemy import func

        # Single query with LEFT JOIN and GROUP BY to get message counts
        results = (
            self.db.query(
                ChatSession.session_id,
                ChatSession.title,
                ChatSession.persona,
                ChatSession.created_at,
                ChatSession.updated_at,
                func.count(ChatMessage.id).label('message_count')
            )
            .outerjoin(ChatMessage, ChatSession.session_id == ChatMessage.session_id)
            .filter(ChatSession.is_active.is_(True))
            .group_by(
                ChatSession.session_id,
                ChatSession.title,
                ChatSession.persona,
                ChatSession.created_at,
                ChatSession.updated_at
            )
            .order_by(desc(ChatSession.updated_at))
            .limit(limit)
            .all()
        )

        # Convert to list of dicts
        sessions = []
        for row in results:
            sessions.append({
                "session_id": row.session_id,
                "title": row.title,
                "persona": row.persona,
                "created_at": row.created_at.isoformat(),
                "updated_at": row.updated_at.isoformat(),
                "message_count": row.message_count
            })

        return sessions

    def delete_session(self, session_id: str) -> bool:
        """Soft delete a session"""
        session = self.get_session(session_id)
        if session:
            session.is_active = False
            self.db.commit()
            return True
        return False

    def get_session_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session summary with message count"""
        session = self.get_session(session_id)
        if not session or not session.is_active:
            return None

        message_count = (
            self.db.query(ChatMessage)
            .filter(ChatMessage.session_id == session_id)
            .count()
        )

        return {
            "session_id": session.session_id,
            "title": session.title,
            "persona": session.persona,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "message_count": message_count
        }

    def format_messages_for_api(
            self, messages: List[ChatMessage], include_sources: bool = True
    ) -> List[Dict[str, Any]]:
        """Format messages for API response.

        Args:
            messages: list of ChatMessage ORM objects
            include_sources: if False, sources will be stripped (used for Chat V2 when reloading history)
        """
        formatted_messages = []
        for msg in messages:
            formatted_msg = {
                "role": msg.role,
                "content": msg.content,
                "created_at": msg.created_at.isoformat()
            }
            if include_sources and msg.sources:
                try:
                    formatted_msg["sources"] = json.loads(msg.sources)
                except json.JSONDecodeError:
                    pass
            formatted_messages.append(formatted_msg)
        return formatted_messages

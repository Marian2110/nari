"""
Centralized database operations service for chat functionality.

This service replaces multiple ChatHistoryService instantiations and provides
efficient, unit-of-work based database operations for chat sessions and messages.
"""

import json
import logging
import uuid
from contextlib import contextmanager
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.domain.entities.database import SessionLocal, ChatSession, ChatMessage

logger = logging.getLogger(__name__)


class ChatUnitOfWork:
    """
    Unit of Work pattern implementation for chat database operations.

    Ensures that all related database operations are performed within
    a single transaction and session, with proper cleanup.
    """

    def __init__(self):
        self._session: Optional[Session] = None
        self._committed = False

    def __enter__(self) -> Session:
        """Start a new database session for the unit of work."""
        try:
            self._session = SessionLocal()
            logger.debug("ChatUnitOfWork: Started new database session")
            return self._session
        except Exception as e:
            logger.error(f"ChatUnitOfWork: Failed to create session: {str(e)}")
            raise

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Clean up the database session."""
        if self._session:
            try:
                if exc_type is None and not self._committed:
                    # No exception and not yet committed - commit the transaction
                    self._session.commit()
                    self._committed = True
                    logger.debug("ChatUnitOfWork: Transaction committed successfully")
                elif exc_type is not None:
                    # Exception occurred - rollback
                    self._session.rollback()
                    logger.warning(
                        f"ChatUnitOfWork: Transaction rolled back due to {exc_type.__name__}"
                    )

            except Exception as cleanup_ex:
                logger.error(f"ChatUnitOfWork: Error during cleanup: {str(cleanup_ex)}")
            finally:
                # Always close the session
                self._session.close()
                logger.debug("ChatUnitOfWork: Database session closed")
                self._session = None

    def commit(self):
        """Explicitly commit the current transaction."""
        if self._session and not self._committed:
            try:
                self._session.commit()
                self._committed = True
                logger.debug("ChatUnitOfWork: Transaction explicitly committed")
            except Exception as e:
                logger.error(f"ChatUnitOfWork: Failed to commit transaction: {str(e)}")
                self._session.rollback()
                raise

    def rollback(self):
        """Explicitly rollback the current transaction."""
        if self._session:
            try:
                self._session.rollback()
                logger.debug("ChatUnitOfWork: Transaction explicitly rolled back")
            except Exception as e:
                logger.error(
                    f"ChatUnitOfWork: Failed to rollback transaction: {str(e)}"
                )


class ChatDatabaseOperations:
    """
    Centralized database operations service for chat functionality.

    This service provides all chat-related database operations using
    the Unit of Work pattern for efficient session management.
    """

    @staticmethod
    def ensure_session_exists(session_id: str, persona: str) -> Dict[str, Any]:
        """
        Ensure chat session exists, create if missing.

        Args:
            session_id: Chat session identifier
            persona: User persona (elev, profesor, parinte)

        Returns:
            Dict containing session info

        Raises:
            HTTPException: If persona is missing for new sessions
        """
        from fastapi import HTTPException

        with ChatUnitOfWork() as session:
            try:
                # Check if session exists
                existing_session = (
                    session.query(ChatSession)
                    .filter(ChatSession.session_id == session_id)
                    .first()
                )

                if existing_session:
                    logger.debug(f"Found existing chat session: {session_id}")
                    return {
                        "session_id": session_id,
                        "persona": existing_session.persona,
                        "exists": True,
                        "created_at": existing_session.created_at,
                        "title": existing_session.title,
                    }
                else:
                    # Validate persona for new sessions
                    if not persona:
                        raise HTTPException(
                            status_code=400,
                            detail="Persona is required for new chat sessions. Please specify 'elev', 'profesor', or 'parinte'.",
                        )

                    # Create new session
                    new_session = ChatSession(
                        session_id=session_id, persona=persona, is_active=True
                    )
                    session.add(new_session)
                    # Commit happens automatically via context manager

                    logger.info(
                        f"Created new chat session: {session_id} with persona: {persona}"
                    )
                    return {
                        "session_id": session_id,
                        "persona": persona,
                        "exists": False,
                        "created_at": new_session.created_at,
                        "title": None,
                    }

            except SQLAlchemyError as e:
                logger.error(f"Database error in ensure_session_exists: {str(e)}")
                raise
            except Exception as e:
                logger.error(f"Unexpected error in ensure_session_exists: {str(e)}")
                raise

    @staticmethod
    def get_recent_messages(session_id: str, limit: int = 6) -> List[Dict[str, Any]]:
        """
        Get recent messages for a chat session.

        Args:
            session_id: Chat session identifier
            limit: Maximum number of messages to retrieve

        Returns:
            List of message dictionaries
        """
        with ChatUnitOfWork() as session:
            try:
                messages = (
                    session.query(ChatMessage)
                    .filter(ChatMessage.session_id == session_id)
                    .order_by(ChatMessage.created_at.desc())
                    .limit(limit)
                    .all()
                )

                # Reverse to get chronological order
                messages = messages[::-1]

                result = []
                for msg in messages:
                    result.append(
                        {
                            "id": msg.id,
                            "role": msg.role,
                            "content": msg.content,
                            "created_at": msg.created_at,
                            "sources": json.loads(msg.sources) if msg.sources else None,
                        }
                    )

                logger.debug(
                    f"Retrieved {len(result)} recent messages for session: {session_id}"
                )
                return result

            except SQLAlchemyError as e:
                logger.error(f"Database error in get_recent_messages: {str(e)}")
                raise
            except Exception as e:
                logger.error(f"Unexpected error in get_recent_messages: {str(e)}")
                raise

    @staticmethod
    def add_messages_batch(
        session_id: str, messages: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Add multiple messages to a chat session in a single transaction.

        Args:
            session_id: Chat session identifier
            messages: List of message dictionaries with keys: role, content, sources(optional)

        Returns:
            List of created message IDs
        """
        with ChatUnitOfWork() as session:
            try:
                created_ids = []

                for msg_data in messages:
                    message_id = str(uuid.uuid4())

                    # Prepare sources for storage
                    sources_json = None
                    if msg_data.get("sources"):
                        sources_json = json.dumps(msg_data["sources"])

                    new_message = ChatMessage(
                        id=message_id,
                        session_id=session_id,
                        role=msg_data["role"],
                        content=msg_data["content"],
                        sources=sources_json,
                    )

                    session.add(new_message)
                    created_ids.append(message_id)

                # Commit happens automatically via context manager
                logger.debug(f"Added {len(messages)} messages to session {session_id}")
                return created_ids

            except SQLAlchemyError as e:
                logger.error(f"Database error in add_messages_batch: {str(e)}")
                raise
            except Exception as e:
                logger.error(f"Unexpected error in add_messages_batch: {str(e)}")
                raise

    @staticmethod
    def add_single_message(
        session_id: str,
        role: str,
        content: str,
        sources: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """
        Add a single message to a chat session.

        Args:
            session_id: Chat session identifier
            role: Message role (user, assistant, system)
            content: Message content
            sources: Optional list of sources for the message

        Returns:
            Created message ID
        """
        message_data = {"role": role, "content": content, "sources": sources}

        created_ids = ChatDatabaseOperations.add_messages_batch(
            session_id, [message_data]
        )
        return created_ids[0]

    @staticmethod
    def update_session_title(session_id: str, title: str) -> None:
        """
        Update the title of a chat session.

        Args:
            session_id: Chat session identifier
            title: New title for the session
        """
        with ChatUnitOfWork() as session:
            try:
                chat_session = (
                    session.query(ChatSession)
                    .filter(ChatSession.session_id == session_id)
                    .first()
                )

                if chat_session:
                    chat_session.title = title
                    chat_session.updated_at = datetime.now(timezone.utc)
                    # Commit happens automatically via context manager
                    logger.debug(f"Updated title for session {session_id}")
                else:
                    logger.warning(f"Session {session_id} not found for title update")

            except SQLAlchemyError as e:
                logger.error(f"Database error in update_session_title: {str(e)}")
                raise
            except Exception as e:
                logger.error(f"Unexpected error in update_session_title: {str(e)}")
                raise


# Legacy compatibility - quick operation functions for specific use cases
@contextmanager
def quick_db_operation():
    """
    Context manager for quick database operations that need immediate session cleanup.

    Use this for operations that should not hold connections for extended periods.
    """
    with ChatUnitOfWork() as session:
        yield session


def get_session_info_quick(session_id: str) -> Optional[Dict[str, Any]]:
    """Quick session info retrieval without holding connection."""
    with quick_db_operation() as session:
        chat_session = (
            session.query(ChatSession)
            .filter(ChatSession.session_id == session_id)
            .first()
        )

        if chat_session:
            return {
                "session_id": session_id,
                "persona": chat_session.persona,
                "title": chat_session.title,
                "created_at": chat_session.created_at,
            }
        return None

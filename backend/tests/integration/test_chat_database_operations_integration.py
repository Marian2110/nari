"""
Integration tests for ChatDatabaseOperations with real testcontainer database
"""
import pytest
from sqlalchemy import create_engine
from app.domain.entities.database import Base, ChatSession, ChatMessage
from app.application.services.chat_database_operations import ChatDatabaseOperations, get_session_info_quick


def test_add_messages_batch_generates_title_with_real_db(db_engine):
    """Integration test: auto-title generation with real database"""

    # Test data
    session_id = "integration-test-session"
    messages = [
        {
            "role": "user",
            "content": "Ce este fotosinteza și cum funcționează în plante?",
        }
    ]

    # First ensure session exists
    ChatDatabaseOperations.ensure_session_exists(session_id, "elev")

    # Add messages - should trigger title auto-generation
    result_ids = ChatDatabaseOperations.add_messages_batch(session_id, messages)

    # Verify message was created
    assert len(result_ids) == 1

    # Check that title was auto-generated from first user message
    session_info = get_session_info_quick(session_id)
    expected_title = "Ce este fotosinteza și cum funcționează în plante?"
    assert session_info["title"] == expected_title

    print(f"✅ Integration test: Title auto-generated correctly: '{expected_title}'")


def test_add_messages_batch_truncates_long_titles_integration(db_engine):
    """Integration test: long title truncation with real database"""

    session_id = "integration-long-title-test"
    long_content = "Această este o întrebare foarte lungă despre procese biologice complexe care depășește limita de 50 caractere și ar trebui să fie trunchiată"

    messages = [{"role": "user", "content": long_content}]

    # Ensure session and add messages - should trigger title auto-generation with truncation
    ChatDatabaseOperations.ensure_session_exists(session_id, "profesor")
    ChatDatabaseOperations.add_messages_batch(session_id, messages)

    # Check truncated title
    session_info = get_session_info_quick(session_id)
    expected_title = long_content[:50] + "..."
    assert session_info["title"] == expected_title
    assert len(session_info["title"]) == 53  # 50 + "..."

    print(f"✅ Integration test: Long title truncated correctly")


def test_add_messages_batch_preserves_existing_custom_titles(db_engine):
    """Integration test: existing custom titles should not be overwritten"""

    session_id = "integration-custom-title-test"

    # Create session and manually set a custom title
    ChatDatabaseOperations.ensure_session_exists(session_id, "profesor")
    custom_title = "Discuție despre Biologie Avansată"
    ChatDatabaseOperations.update_session_title(session_id, custom_title)

    # Verify custom title is set
    session_info = get_session_info_quick(session_id)
    assert session_info["title"] == custom_title

    # Add a new user message that would normally trigger title generation
    messages = [
        {"role": "user", "content": "Ce sunt ribozomii și care este funcția lor?"}
    ]
    ChatDatabaseOperations.add_messages_batch(session_id, messages)

    # Verify that the custom title was NOT changed
    session_info_after = get_session_info_quick(session_id)
    assert session_info_after["title"] == custom_title  # Should remain unchanged

    print(f"✅ Integration test: Custom title preserved: '{custom_title}'")


def test_add_messages_batch_skips_assistant_messages_for_title(db_engine):
    """Integration test: assistant messages should not trigger title generation"""

    session_id = "integration-assistant-message-test"

    # Create session (will have None title initially)
    ChatDatabaseOperations.ensure_session_exists(session_id, "elev")

    # Add only assistant message (should not generate title)
    messages = [{"role": "assistant", "content": "Salut! Cum te pot ajuta astăzi?"}]
    ChatDatabaseOperations.add_messages_batch(session_id, messages)

    # Verify title remains None (not auto-generated from assistant message)
    session_info = get_session_info_quick(session_id)
    assert session_info["title"] is None  # Should remain None

    print(f"✅ Integration test: Assistant message did not generate title")

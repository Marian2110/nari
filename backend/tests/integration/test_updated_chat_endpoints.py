"""
Integration test for updated chat endpoints using real testcontainer database
"""
import pytest
from fastapi.testclient import TestClient

import main
from app.application.services.chat_database_operations import ChatDatabaseOperations


def test_session_lifecycle_with_real_db(db_engine):
    """Test full session lifecycle: create, update title, delete"""
    client = TestClient(main.app)
    
    # 1. Create a session with a message (this will auto-generate title)
    session_id = "test-lifecycle-session"
    ChatDatabaseOperations.ensure_session_exists(session_id, "elev")
    ChatDatabaseOperations.add_single_message(
        session_id, "user", "Ce este gravitația?"
    )
    
    # 2. Get session messages - should work now
    response = client.get(f"/api/v2/chat/sessions/{session_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == session_id
    assert data["title"] == "Ce este gravitația?"
    assert len(data["messages"]) == 1
    
    # 3. Update session title - should work now
    update_response = client.put(
        f"/api/v2/chat/sessions/{session_id}/title",
        json={"title": "Discuție despre Fizică"}
    )
    assert update_response.status_code == 200
    update_data = update_response.json()
    assert update_data["title"] == "Discuție despre Fizică"
    
    # 4. Verify title was updated
    verify_response = client.get(f"/api/v2/chat/sessions/{session_id}")
    assert verify_response.status_code == 200
    verify_data = verify_response.json()
    assert verify_data["title"] == "Discuție despre Fizică"
    
    # 5. Delete session - should work now
    delete_response = client.delete(f"/api/v2/chat/sessions/{session_id}")
    assert delete_response.status_code == 200
    assert "deleted successfully" in delete_response.json()["message"]
    
    # 6. Verify session is gone
    get_deleted_response = client.get(f"/api/v2/chat/sessions/{session_id}")
    assert get_deleted_response.status_code == 404
    
    print("✅ Full session lifecycle test passed!")


def test_get_sessions_list_with_real_db(db_engine):
    """Test getting sessions list with real data"""
    client = TestClient(main.app)
    
    # Create a few test sessions
    for i in range(3):
        session_id = f"test-list-session-{i}"
        ChatDatabaseOperations.ensure_session_exists(session_id, "profesor")
        ChatDatabaseOperations.add_single_message(
            session_id, "user", f"Test message {i}"
        )
    
    # Get sessions list
    response = client.get("/api/v2/chat/sessions")
    assert response.status_code == 200
    data = response.json()
    
    sessions = data["sessions"]
    assert len(sessions) >= 3  # At least our 3 test sessions
    
    # Check that our sessions are in the list
    session_ids = [s["session_id"] for s in sessions]
    assert "test-list-session-0" in session_ids
    assert "test-list-session-1" in session_ids
    assert "test-list-session-2" in session_ids
    
    # Verify session data structure
    test_session = next(s for s in sessions if s["session_id"] == "test-list-session-0")
    assert test_session["title"] == "Test message 0"
    assert test_session["persona"] == "profesor"
    assert test_session["message_count"] >= 1
    assert test_session["is_active"] is True
    
    print("✅ Sessions list test passed!")
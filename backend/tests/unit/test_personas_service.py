"""
Tests for personas_service module
"""
import os
import sys
from unittest.mock import patch, mock_open

import pytest

# Ensure backend root on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.personas_service import PersonasService


@pytest.fixture
def personas_service():
    """Fixture providing PersonasService instance"""
    return PersonasService()


def test_prompts_loaded(personas_service):
    """Test that prompts dictionary is loaded"""
    # PersonasService loads prompts on init into self.prompts dict
    assert isinstance(personas_service.prompts, dict)
    # Should have at least the main personas
    assert len(personas_service.prompts) > 0


def test_get_system_prompt_student():
    """Test getting system prompt for student persona"""
    prompt_content = "You are a helpful educational assistant for students."

    with patch("builtins.open", mock_open(read_data=prompt_content)):
        # Create service after patching open
        service = PersonasService()
        prompt = service.get_system_prompt("student")
        assert prompt == prompt_content


def test_get_system_prompt_teacher():
    """Test getting system prompt for teacher persona"""
    prompt_content = "You are an educational assistant for teachers."

    with patch("builtins.open", mock_open(read_data=prompt_content)):
        service = PersonasService()
        prompt = service.get_system_prompt("teacher")
        assert prompt == prompt_content


def test_get_system_prompt_parent():
    """Test getting system prompt for parent persona"""
    prompt_content = "You are an educational assistant for parents."

    with patch("builtins.open", mock_open(read_data=prompt_content)):
        service = PersonasService()
        prompt = service.get_system_prompt("parent")
        assert prompt == prompt_content


def test_get_system_prompt_invalid_persona():
    """Test getting system prompt for invalid persona falls back to parent"""
    parent_prompt = "You are an educational assistant for parents."

    # Mock to return parent_prompt for all personas
    with patch("builtins.open", mock_open(read_data=parent_prompt)):
        service = PersonasService()
        # Invalid persona should fall back to parent (per implementation)
        prompt = service.get_system_prompt("invalid_persona")
        assert prompt == parent_prompt


def test_get_system_prompt_file_not_found():
    """Test get_system_prompt handles missing file"""
    with patch("builtins.open", side_effect=FileNotFoundError()):
        service = PersonasService()
        # Should not raise, should return fallback (empty string if not found)
        prompt = service.get_system_prompt("student")
        # Service should handle gracefully - returns empty if persona not loaded
        assert prompt == ""


def test_get_model_parameters_student(personas_service):
    """Test getting model parameters for student persona"""
    params = personas_service.get_model_parameters("student")
    assert isinstance(params, dict)
    assert "temperature" in params
    assert "max_tokens" in params
    assert 0.0 <= params["temperature"] <= 1.0


def test_get_model_parameters_teacher(personas_service):
    """Test getting model parameters for teacher persona"""
    params = personas_service.get_model_parameters("teacher")
    assert isinstance(params, dict)
    assert "temperature" in params
    assert "max_tokens" in params


def test_get_model_parameters_parent(personas_service):
    """Test getting model parameters for parent persona"""
    params = personas_service.get_model_parameters("parent")
    assert isinstance(params, dict)
    assert "temperature" in params
    assert "max_tokens" in params


def test_get_model_parameters_invalid_persona_fallback(personas_service):
    """Test getting model parameters for invalid persona falls back to default"""
    params = personas_service.get_model_parameters("invalid_persona")
    assert isinstance(params, dict)
    assert "temperature" in params
    assert "max_tokens" in params
    # Should get student defaults
    student_params = personas_service.get_model_parameters("student")
    assert params["temperature"] == student_params["temperature"]

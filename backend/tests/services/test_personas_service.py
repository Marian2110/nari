import pytest

from app.services.personas_service import PersonasService


def test_get_system_prompt():
    service = PersonasService()
    
    # Test English personas
    student_prompt = service.get_system_prompt("student")
    assert "Narada" in student_prompt
    assert "educational assistant" in student_prompt
    assert "same language as the user" in student_prompt

    teacher_prompt = service.get_system_prompt("teacher")
    assert "Narada" in teacher_prompt
    assert "educational assistant" in teacher_prompt
    assert "same language as the user" in teacher_prompt

    parent_prompt = service.get_system_prompt("parent")
    assert "Narada" in parent_prompt
    assert "educational assistant" in parent_prompt
    assert "same language as the user" in parent_prompt
    
    # Test Romanian compatibility keys (should return same prompts)
    elev_prompt = service.get_system_prompt("elev")
    assert elev_prompt == student_prompt
    
    profesor_prompt = service.get_system_prompt("profesor")
    assert profesor_prompt == teacher_prompt
    
    parinte_prompt = service.get_system_prompt("parinte")
    assert parinte_prompt == parent_prompt

    # Test unknown persona defaults to student
    default_prompt = service.get_system_prompt("persona_inexistenta")
    assert default_prompt == service.get_system_prompt("student")


def test_get_model_parameters():
    service = PersonasService()
    
    # Test English personas
    student_params = service.get_model_parameters("student")
    assert student_params["temperature"] == pytest.approx(0.7)
    assert student_params["max_tokens"] == 800

    teacher_params = service.get_model_parameters("teacher")
    assert teacher_params["temperature"] == pytest.approx(0.4)
    assert teacher_params["max_tokens"] == 1200

    parent_params = service.get_model_parameters("parent")
    assert parent_params["temperature"] == pytest.approx(0.6)
    assert parent_params["max_tokens"] == 1000
    
    # Test Romanian compatibility keys
    elev_params = service.get_model_parameters("elev")
    assert elev_params["temperature"] == pytest.approx(0.7)
    assert elev_params["max_tokens"] == 800

    profesor_params = service.get_model_parameters("profesor")
    assert profesor_params["temperature"] == pytest.approx(0.4)
    assert profesor_params["max_tokens"] == 1200

    parinte_params = service.get_model_parameters("parinte")
    assert parinte_params["temperature"] == pytest.approx(0.6)
    assert parinte_params["max_tokens"] == 1000

    default_params = service.get_model_parameters("persona_inexistenta")
    assert default_params == service.get_model_parameters("elev")


def test_get_persona_description():
    service = PersonasService()
    
    # Test English descriptions
    student_desc = service.get_persona_description("student", 'en')
    assert "Assistant for school students" in student_desc
    assert "grades 1-12" in student_desc
    assert "simple and encouraging explanations" in student_desc

    teacher_desc = service.get_persona_description("teacher", 'en')
    assert "Assistant for teachers" in teacher_desc
    assert "methodological and academic information" in teacher_desc

    parent_desc = service.get_persona_description("parent", 'en')
    assert "Assistant for parents" in parent_desc
    assert "practical advice for supporting children" in parent_desc
    
    # Test Romanian descriptions
    elev_desc = service.get_persona_description("elev", 'ro')
    assert "Asistent pentru elevi de școală" in elev_desc
    assert "clasele 1-12" in elev_desc
    assert "explicații simple și încurajatoare" in elev_desc

    profesor_desc = service.get_persona_description("profesor", 'ro')
    assert "Asistent pentru profesori" in profesor_desc
    assert "informații metodologice și academice" in profesor_desc

    parinte_desc = service.get_persona_description("parinte", 'ro')
    assert "Asistent pentru părinți" in parinte_desc
    assert "sfaturi practice pentru sprijinirea copiilor" in parinte_desc

    default_desc = service.get_persona_description("persona_inexistenta", 'ro')
    assert default_desc == service.get_persona_description("elev", 'ro')

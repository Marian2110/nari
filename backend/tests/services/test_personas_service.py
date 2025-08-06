import pytest

from app.services.personas_service import PersonasService


def test_get_system_prompt():
    service = PersonasService()
    
    elev_prompt = service.get_system_prompt("elev")
    assert "Narada" in elev_prompt
    assert "asistent educațional" in elev_prompt
    assert "elev" in elev_prompt.lower() or "student" in elev_prompt.lower()

    profesor_prompt = service.get_system_prompt("profesor")
    assert "Narada" in profesor_prompt
    assert "asistent educațional" in profesor_prompt
    assert "profesor" in profesor_prompt.lower() or "teacher" in profesor_prompt.lower()

    parinte_prompt = service.get_system_prompt("parinte")
    assert "Narada" in parinte_prompt
    assert "asistent educațional" in parinte_prompt
    assert "părinte" in parinte_prompt.lower() or "parent" in parinte_prompt.lower()

    default_prompt = service.get_system_prompt("persona_inexistenta")
    assert default_prompt == service.get_system_prompt("elev")


def test_get_model_parameters():
    service = PersonasService()
    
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
    
    elev_desc = service.get_persona_description("elev")
    assert "Asistent pentru elevi" in elev_desc
    assert "explicații simple și încurajatoare" in elev_desc

    profesor_desc = service.get_persona_description("profesor")
    assert "Asistent pentru profesori" in profesor_desc
    assert "informații metodologice și academice" in profesor_desc

    parinte_desc = service.get_persona_description("parinte")
    assert "Asistent pentru părinți" in parinte_desc
    assert "sfaturi practice pentru sprijinirea copiilor" in parinte_desc

    default_desc = service.get_persona_description("persona_inexistenta")
    assert default_desc == service.get_persona_description("elev")

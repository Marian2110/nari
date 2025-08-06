import pytest

from app.services.personas_service import PersonasService


def test_get_system_prompt():
    elev_prompt = PersonasService.get_system_prompt("elev")
    assert "asistent educațional prietenos pentru elevi" in elev_prompt
    assert "explicații detaliate, dar accesibile" in elev_prompt

    profesor_prompt = PersonasService.get_system_prompt("profesor")
    assert "asistent educațional profesionist pentru profesori" in profesor_prompt
    assert "formal și academic" in profesor_prompt

    parinte_prompt = PersonasService.get_system_prompt("parinte")
    assert "asistent educațional pentru părinți" in parinte_prompt
    assert "empatic și suportiv" in parinte_prompt

    default_prompt = PersonasService.get_system_prompt("persona_inexistenta")
    assert default_prompt == PersonasService.get_system_prompt("elev")


def test_get_model_parameters():
    elev_params = PersonasService.get_model_parameters("elev")
    assert elev_params["temperature"] == pytest.approx(0.7)
    assert elev_params["max_tokens"] == 800

    profesor_params = PersonasService.get_model_parameters("profesor")
    assert profesor_params["temperature"] == pytest.approx(0.4)
    assert profesor_params["max_tokens"] == 1200

    parinte_params = PersonasService.get_model_parameters("parinte")
    assert parinte_params["temperature"] == pytest.approx(0.6)
    assert parinte_params["max_tokens"] == 1000

    default_params = PersonasService.get_model_parameters("persona_inexistenta")
    assert default_params == PersonasService.get_model_parameters("elev")


def test_get_persona_description():
    elev_desc = PersonasService.get_persona_description("elev")
    assert "Asistent pentru elevi" in elev_desc
    assert "explicații simple și încurajatoare" in elev_desc

    profesor_desc = PersonasService.get_persona_description("profesor")
    assert "Asistent pentru profesori" in profesor_desc
    assert "informații metodologice și academice" in profesor_desc

    parinte_desc = PersonasService.get_persona_description("parinte")
    assert "Asistent pentru părinți" in parinte_desc
    assert "sfaturi practice pentru sprijinirea copiilor" in parinte_desc

    default_desc = PersonasService.get_persona_description("persona_inexistenta")
    assert default_desc == PersonasService.get_persona_description("elev")

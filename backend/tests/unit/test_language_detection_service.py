import os
import sys
from unittest.mock import Mock, patch

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.language_detection import LanguageDetectionService


def _mk_service(monkeypatch):
    # Avoid loading real model
    with patch.object(LanguageDetectionService, "_load_model", return_value=None):
        svc = LanguageDetectionService(models_dir="/tmp")
        svc.fasttext_model = Mock()
        return svc


def test_detect_primary_language_empty_returns_unknown(monkeypatch):
    svc = _mk_service(monkeypatch)
    assert svc.detect_primary_language("") == "unknown"


def test_high_confidence_ro_and_en(monkeypatch):
    svc = _mk_service(monkeypatch)

    # ro high confidence
    svc.fasttext_model.predict.return_value = (["__label__ro"], [0.9])
    assert svc.detect_primary_language("Salut lume") == "ro"

    # en high confidence
    svc.fasttext_model.predict.return_value = (["__label__en"], [0.95])
    assert svc.detect_primary_language("Hello world") == "en"


def test_medium_confidence_mixed_and_single(monkeypatch):
    svc = _mk_service(monkeypatch)

    # Mixed ro/en medium confidence
    svc.fasttext_model.predict.return_value = (["__label__ro", "__label__en", "__label__fr"], [0.5, 0.3, 0.2])
    assert svc.detect_primary_language("Salut hello") == "mixed"

    # Single medium ro only
    svc.fasttext_model.predict.return_value = (["__label__ro", "__label__fr"], [0.6, 0.2])
    assert svc.detect_primary_language("Salut") == "ro"


def test_no_model_loaded_returns_unknown(monkeypatch):
    with patch.object(LanguageDetectionService, "_load_model", return_value=None):
        svc = LanguageDetectionService(models_dir="/tmp")
        svc.fasttext_model = None
        assert svc.detect_primary_language("Salut") == "unknown"


def test_get_detailed_prediction(monkeypatch):
    svc = _mk_service(monkeypatch)
    svc.fasttext_model.predict.return_value = (["__label__en", "__label__ro"], [0.8, 0.1])
    details = svc.get_detailed_prediction("Hello Salut", k=2)
    assert details["primary_detection"] in ("en", "ro", "mixed", "unknown")
    assert len(details["all_predictions"]) == 2

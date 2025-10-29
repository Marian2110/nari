import os
import sys
import types

import pytest

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.application.services.llm.azure_openai_llm_service import AzureOpenAILLMService
from app.application.interfaces.llm_interfaces import ChatMessage


def test_llm_service_info_and_helpers():
    svc = AzureOpenAILLMService(
        api_key="k", api_version="v", azure_endpoint="e", deployment_name="d"
    )
    assert svc.get_model_info()["provider"] == "Azure OpenAI"
    msg = svc.create_chat_message("user", "hi")
    assert isinstance(msg, ChatMessage)
    req = svc.create_request([msg], max_tokens=10, temperature=0.1, stream=True, model="m")
    assert req.max_tokens == 10 and req.model == "m"


def test_complete_chat_error_path(monkeypatch):
    svc = AzureOpenAILLMService(
        api_key="k", api_version="v", azure_endpoint="e", deployment_name="d"
    )

    # Fake client to produce no choices
    class C:
        class CC:
            def create(self, **kwargs):
                class R:
                    choices = []

                return R()

        chat = types.SimpleNamespace(completions=CC())

    svc.client = C()

    with pytest.raises(ValueError):
        req = svc.create_request([ChatMessage(role="user", content="q")], stream=False)
        # complete_chat should raise ValueError("No response content")
        import anyio
        anyio.run(svc.complete_chat, req)

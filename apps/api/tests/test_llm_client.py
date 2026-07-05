import json
import sys
import types

import pytest

from app.services import llm_client
from app.services.llm_client import LLMNotConfigured, chat_json


def _install_fake_openai(monkeypatch, capture: dict):
    """Install a fake `openai` module whose OpenAI(...).chat.completions.create
    records how it was constructed/called and returns a fixed JSON reply."""

    class FakeCompletions:
        def create(self, **kwargs):
            capture["create_kwargs"] = kwargs
            msg = types.SimpleNamespace(content=json.dumps({"ok": True, "score": 42}))
            choice = types.SimpleNamespace(message=msg)
            return types.SimpleNamespace(choices=[choice])

    class FakeChat:
        completions = FakeCompletions()

    class FakeOpenAI:
        def __init__(self, **kwargs):
            capture["client_kwargs"] = kwargs
            self.chat = FakeChat()

    fake_module = types.ModuleType("openai")
    fake_module.OpenAI = FakeOpenAI
    monkeypatch.setitem(sys.modules, "openai", fake_module)


def test_ollama_provider_hits_local_endpoint_without_a_key(monkeypatch):
    capture: dict = {}
    _install_fake_openai(monkeypatch, capture)

    monkeypatch.setattr(llm_client.settings, "eval_provider", "ollama")
    monkeypatch.setattr(llm_client.settings, "eval_model", "qwen2.5")
    monkeypatch.setattr(llm_client.settings, "ollama_base_url", "http://localhost:11434/v1")

    result = chat_json("system prompt", "user prompt")

    assert result == {"ok": True, "score": 42}
    # Points the OpenAI-compatible client at the local Ollama server, keyless.
    assert capture["client_kwargs"]["base_url"] == "http://localhost:11434/v1"
    assert capture["create_kwargs"]["model"] == "qwen2.5"


def test_ollama_does_not_require_any_api_key(monkeypatch):
    capture: dict = {}
    _install_fake_openai(monkeypatch, capture)
    monkeypatch.setattr(llm_client.settings, "eval_provider", "ollama")
    monkeypatch.setattr(llm_client.settings, "anthropic_api_key", "")
    monkeypatch.setattr(llm_client.settings, "openai_api_key", "")

    # Must not raise LLMNotConfigured — ollama is keyless.
    chat_json("s", "u")


def test_unknown_provider_raises(monkeypatch):
    monkeypatch.setattr(llm_client.settings, "eval_provider", "bananas")
    with pytest.raises(ValueError, match="Unknown eval_provider"):
        chat_json("s", "u")


def test_claude_without_key_raises_not_configured(monkeypatch):
    monkeypatch.setattr(llm_client.settings, "eval_provider", "claude")
    monkeypatch.setattr(llm_client.settings, "anthropic_api_key", "")
    with pytest.raises(LLMNotConfigured):
        chat_json("s", "u")

"""Thin provider-agnostic wrapper so evaluation/question-gen can swap between
Claude and GPT-4o via EVAL_PROVIDER without touching call sites.
"""

import json

from app.config import get_settings

settings = get_settings()


class LLMNotConfigured(Exception):
    pass


def chat_json(system: str, user: str) -> dict:
    """Call the configured LLM and parse its reply as JSON.

    Raises LLMNotConfigured if no API key is set yet (e.g. before secrets are
    provisioned) — callers should catch this and fall back to a stub result
    rather than crashing the whole pipeline.
    """
    provider = settings.eval_provider.lower()

    if provider == "claude":
        if not settings.anthropic_api_key:
            raise LLMNotConfigured("ANTHROPIC_API_KEY not set")
        import anthropic

        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        resp = client.messages.create(
            model=settings.eval_model,
            max_tokens=1500,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        raw = resp.content[0].text

    elif provider == "gpt-4o":
        if not settings.openai_api_key:
            raise LLMNotConfigured("OPENAI_API_KEY not set")
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        resp = client.chat.completions.create(
            model="gpt-4o",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        raw = resp.choices[0].message.content

    else:
        raise ValueError(f"Unknown eval_provider: {provider}")

    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw
    return json.loads(raw)

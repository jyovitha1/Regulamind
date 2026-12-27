from app.core.config import settings
from app.generation.groq import GroqClient


def test_groq_client_uses_configured_settings():
    client = GroqClient(settings.groq_api_key, settings.groq_model)

    assert client.model == settings.groq_model
    assert bool(client.api_key) == bool(settings.groq_api_key)


def test_groq_client_requires_key():
    client = GroqClient("", "openai/gpt-oss-20b")

    try:
        import asyncio

        asyncio.run(client.generate("system", "user"))
        assert False, "Expected RuntimeError"
    except RuntimeError as exc:
        assert str(exc) == "GROQ_API_KEY is not configured"

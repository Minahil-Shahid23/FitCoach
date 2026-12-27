"""Chat providers (spec 10.6). Both receive text that has already been sanitized."""

from typing import Protocol

import httpx

from app.core.config import get_settings

SYSTEM_PROMPT = (
    "You are FitCoach, a coach for exercise technique only. Do not give medical diagnoses. "
    "If the user mentions pain or injury, advise seeing a qualified professional. "
    "Keep answers short."
)
TIMEOUT_S = 15


class ProviderError(Exception):
    """The provider failed, timed out or answered nonsense."""


class ChatProvider(Protocol):
    async def reply(self, messages: list[dict], context: str) -> str:
        """messages are {'role', 'content'} pairs, oldest first; the last one is the question."""


class MockProvider:
    """Canned answers, so the feature works without any key."""

    TIPS = {
        "squat": "Keep your chest up and push your knees out over your toes.",
        "pushup": "Brace your core so your hips stay level, and lower under control.",
        "lunge": "Step long enough that your front knee stays over your foot.",
    }

    async def reply(self, messages: list[dict], context: str) -> str:
        question = messages[-1]["content"].lower()
        if any(word in question for word in ("pain", "hurt", "injur")):
            return "Please stop if it hurts and see a qualified professional before continuing."
        text = f"{question} {context.lower()}"
        for exercise, tip in self.TIPS.items():
            if exercise in text.replace("-", ""):
                return tip
        return "Move slowly, keep a full range of motion and stop the set when your form slips."


class HttpProvider:
    """Any chat-completions style HTTP API."""

    async def reply(self, messages: list[dict], context: str) -> str:
        settings = get_settings()
        system = f"{SYSTEM_PROMPT}\n{context}".strip()
        body = {
            "model": settings.LLM_MODEL,
            "messages": [{"role": "system", "content": system}, *messages],
            "max_tokens": 400,
        }
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
                response = await client.post(
                    f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions",
                    json=body,
                    headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
            raise ProviderError(type(error).__name__) from error
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("empty reply")
        return content.strip()[:4000]


def get_chat_provider() -> ChatProvider:
    return HttpProvider() if get_settings().LLM_PROVIDER == "http" else MockProvider()

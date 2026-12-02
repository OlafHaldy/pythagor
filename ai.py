
import os
import requests

from dotenv import load_dotenv

load_dotenv()

TIMEOUT = 120

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"
GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    "models/gemini-2.5-flash:generateContent"
)


class AIError(Exception):
    """Ошибка при обращении ко всем доступным AI-провайдерам."""
    pass


def _call_openai_compatible(
    api_url: str,
    api_key: str,
    model: str,
    prompt: str,
    temperature: float = 0.7,
    max_tokens: int = 4000,
) -> str:

    response = requests.post(
        api_url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        },
        timeout=TIMEOUT,
    )

    response.raise_for_status()

    data = response.json()
    content = data["choices"][0]["message"]["content"]

    if not content or not content.strip():
        raise ValueError("Провайдер вернул пустой ответ")

    return content.strip()


def _call_groq(prompt: str) -> str:
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY не найден")

    return _call_openai_compatible(
        api_url=GROQ_API_URL,
        api_key=api_key,
        model="openai/gpt-oss-120b",
        prompt=prompt,
    )


def _call_deepseek(prompt: str) -> str:
    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY не найден")

    return _call_openai_compatible(
        api_url=DEEPSEEK_API_URL,
        api_key=api_key,
        model="deepseek-chat",
        prompt=prompt,
    )


def _call_gemini(
    prompt: str,
    temperature: float = 0.7,
    max_tokens: int = 4000,
) -> str:

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY не найден")

    response = requests.post(
        GEMINI_API_URL,
        params={"key": api_key},
        json={
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        },
        timeout=TIMEOUT,
    )

    response.raise_for_status()

    data = response.json()
    content = data["candidates"][0]["content"]["parts"][0]["text"]

    if not content or not content.strip():
        raise ValueError("Gemini вернул пустой ответ")

    return content.strip()


def generate(prompt: str) -> str:
    """
    Генерация текста с автоматическим переключением провайдеров.
    Порядок: Groq → DeepSeek → Gemini.
    """

    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Промпт должен быть непустой строкой")

    providers = [
        ("Groq", _call_groq),
        ("DeepSeek", _call_deepseek),
        ("Gemini", _call_gemini),
    ]

    errors = []

    for name, provider in providers:
        try:
            result = provider(prompt)
            print(f"[AI] Успешный ответ от {name}")
            return result

        except Exception as error:
            errors.append(f"{name}: {error}")
            print(f"[AI] {name} недоступен: {error}")

    details = "\n".join(errors)

    raise AIError(
        "Все AI-провайдеры недоступны.\n" + details
    )


import os
import requests

from dotenv import load_dotenv

load_dotenv()

TIMEOUT = 120

# РРјРµРЅР° РјРѕРґРµР»РµР№ РїСЂРѕРІР°Р№РґРµСЂРѕРІ (РёСЃРїРѕР»СЊР·СѓСЋС‚СЃСЏ РґР»СЏ Р·Р°РїСЂРѕСЃРѕРІ Рё РјРµС‚Р°РґР°РЅРЅС‹С… Р›РµРіРµРЅРґС‹).
MODELS = {
    "Groq": "openai/gpt-oss-120b",
    "DeepSeek": "deepseek-flash",
    "Gemini": "gemini-3.5-flash",
}

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"
GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODELS['Gemini']}:generateContent"
)


class AIError(Exception):
    """Ошибка при обращении ко всем доступным AI-провайдерам."""
    pass


def _api_request(url, headers, payload, params=None):
    """Выполняет запрос и возвращает JSON с диагностикой ошибок."""

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            params=params,
            timeout=TIMEOUT,
        )
    except requests.Timeout:
        raise RuntimeError("Тайм-аут: провайдер не ответил за 120 секунд")
    except requests.ConnectionError:
        raise RuntimeError("Ошибка соединения с провайдером")
    except requests.RequestException as error:
        raise RuntimeError(f"Ошибка HTTP-запроса: {type(error).__name__}")

    if not response.ok:
        status = response.status_code
        details = response.text[:700].replace("\n", " ")

        if status == 401:
            reason = "неверный или недействительный API-ключ"
        elif status == 402:
            reason = "недостаточно средств или баланс исчерпан"
        elif status == 403:
            reason = "доступ запрещён: проверьте разрешения и доступность модели"
        elif status == 404:
            reason = "модель или API endpoint не найдены"
        elif status == 429:
            reason = "превышена квота или ограничение частоты запросов"
        elif status == 500:
            reason = "внутренняя ошибка сервера провайдера"
        elif status == 502:
            reason = "ошибка шлюза провайдера"
        elif status == 503:
            reason = "сервис временно перегружен или недоступен"
        else:
            reason = "ошибка API"

        raise RuntimeError(
            f"HTTP {status}: {reason}. Ответ сервера: {details}"
        )

    try:
        return response.json()
    except ValueError:
        raise RuntimeError("Провайдер вернул некорректный JSON")



def _call_openai_compatible(
    api_url,
    api_key,
    model,
    prompt,
    extra_payload=None,
):
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7,
        "max_completion_tokens": 8000,
    }

    if extra_payload:
        payload.update(extra_payload)

    data = _api_request(
        url=api_url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        payload=payload,
    )

    try:
        choice = data["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Неожиданный формат ответа провайдера")

    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Провайдер вернул пустой ответ")

    # Диагностика завершения генерации
    finish_reason = choice.get("finish_reason", "неизвестно")
    usage = data.get("usage", {})

    prompt_tokens = usage.get("prompt_tokens", "неизвестно")
    completion_tokens = usage.get("completion_tokens", "неизвестно")
    total_tokens = usage.get("total_tokens", "неизвестно")

    print(f"[AI DEBUG] Finish reason: {finish_reason}")
    print(
        f"[AI DEBUG] Tokens: "
        f"prompt={prompt_tokens}, "
        f"completion={completion_tokens}, "
        f"total={total_tokens}"
    )

    if finish_reason == "length":
        raise RuntimeError(
            f"Генерация оборвана лимитом токенов. "
            f"Получено {completion_tokens} токенов."
        )

    if finish_reason == "content_filter":
        raise RuntimeError(
            "Генерация остановлена фильтром безопасности провайдера."
        )

    return content.strip()



def _call_groq(prompt):
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY не найден в окружении")

    return _call_openai_compatible(
        api_url=GROQ_API_URL,
        api_key=api_key,
        model=MODELS["Groq"],
        prompt=prompt,
    )


def _call_deepseek(prompt):
    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY не найден в окружении")

    return _call_openai_compatible(
        api_url=DEEPSEEK_API_URL,
        api_key=api_key,
        model=MODELS["DeepSeek"],
        prompt=prompt,
        extra_payload={
            "thinking": {"type": "disabled"},
        },
    )



def _call_gemini(prompt):
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY не найден в окружении")

    data = _api_request(
        url=GEMINI_API_URL,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        payload={
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 4000,
            },
        },
    )

    try:
        candidate = data["candidates"][0]
    except (KeyError, IndexError, TypeError):
        feedback = data.get("promptFeedback", {})
        raise RuntimeError(
            f"Gemini не вернул кандидата. Feedback: {feedback}"
        )

    finish_reason = candidate.get("finishReason", "неизвестно")

    usage = data.get("usageMetadata", {})

    prompt_tokens = usage.get("promptTokenCount", "неизвестно")
    completion_tokens = usage.get(
        "candidatesTokenCount", "неизвестно"
    )
    thoughts_tokens = usage.get(
        "thoughtsTokenCount", "неизвестно"
    )
    total_tokens = usage.get("totalTokenCount", "неизвестно")

    print(f"[AI DEBUG] Gemini model: {data.get('modelVersion', 'unknown')}")
    print(f"[AI DEBUG] Gemini finish reason: {finish_reason}")
    print(
        f"[AI DEBUG] Gemini tokens: "
        f"prompt={prompt_tokens}, "
        f"thoughts={thoughts_tokens}, "
        f"completion={completion_tokens}, "
        f"total={total_tokens}"
    )

    parts = candidate.get("content", {}).get("parts", [])
    content = "".join(
        part.get("text", "")
        for part in parts
        if isinstance(part, dict)
    )

    if finish_reason == "MAX_TOKENS":
        raise RuntimeError(
            f"Gemini оборвал генерацию по лимиту токенов. "
            f"Получено {completion_tokens} токенов."
        )

    if finish_reason in ("SAFETY", "RECITATION"):
        raise RuntimeError(
            f"Gemini остановил генерацию: {finish_reason}"
        )

    if not content.strip():
        raise RuntimeError(
            f"Gemini вернул пустой текст. Причина: {finish_reason}"
        )

    return content.strip()



def generate_with_meta(prompt):
    """
    Генерация текста с автоматическим переключением провайдеров.
    Порядок: Groq → Gemini (DeepSeek временно отключён: 402, баланс 0).

    Возвращает кортеж ``(текст, {"provider": имя, "model": модель})``.
    """

    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Промпт должен быть непустой строкой")

    providers = [
        ("Groq", _call_groq),
        ("Gemini", _call_gemini),
    ]

    errors = []

    for name, provider in providers:
        try:
            result = provider(prompt)
            print(f"[AI] Успешный ответ от {name}")
            return result, {"provider": name, "model": MODELS.get(name)}

        except Exception as error:
            message = f"{name}: {type(error).__name__}: {error}"
            errors.append(message)
            print(f"[AI] {message}")

    details = "\n".join(errors)

    raise AIError(
        "Все AI-провайдеры недоступны:\n" + details
    )


def generate(prompt):
    """
    Генерация текста с автоматическим переключением провайдеров.
    Порядок: Groq → Gemini (DeepSeek временно отключён: 402, баланс 0).
    """

    return generate_with_meta(prompt)[0]


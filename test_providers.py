from ai import _call_groq, _call_deepseek, _call_gemini

prompt = "Ответь одной фразой: проверка связи успешна."

providers = [
    ("Groq", _call_groq),
    ("DeepSeek", _call_deepseek),
    ("Gemini", _call_gemini),
]

for name, provider in providers:
    print(f"\n--- {name} ---")
    try:
        print(provider(prompt))
    except Exception as error:
        print(f"ОШИБКА: {error}")
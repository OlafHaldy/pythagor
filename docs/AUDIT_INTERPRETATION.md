# Аудит механизма интерпретации (Pythagor v2.15)

## 1. Схема пути: от расчёта до готовой Легенды

### 1.1. Расчёт (numerology.py + facts.py)
- `build_matrix(d, m, y)` → матрица 3×3 (9 цифр).
- `interpret_digits(matrix)` → список цифр с `count`, `text`, `symbol_title`, `symbol_text`.
- `interpret_lines(matrix)` → список линий с `filled`, `total`, `overloaded`, `captured_digits`, `captured_digits_filled`, `text`.
- `build_facts(matrix, lines, digits, birthdate, current_year)` → **словарь фактов**:
  - `digits` (с `thesis`, `captures` — текстами)
  - `lines` (с `thesis`, `captures`)
  - `planes`, `dominant`, `conflicts`, `karma`, `temporal`, `luoshu`
  - `transitions` (с `text`, `short`)
  - `relationships` (новое: `captures` — плоский список с текстами, `transitions` — с текстами)

### 1.2. Интерпретация (interpreter.py + passport.py)
- `interpreter.py`:
  - `build_narrative(matrix, lines, facts)` → 5 тем (тексты через `narrative.json`).
  - `build_planes(matrix)` → 3 плоскости (тексты через `_plane_text`).
  - `build_portrait(facts)` → портрет (текст на основе `dominant`).
  - `build_conflicts_block(facts)` → противоречия (тексты на основе `conflicts`).
  - `build_transitions_block(facts)` → переходы (тексты через `transitions.json`).
  - `build_karma_block(facts)`, `build_scenarios_block(facts)`, `build_temporal_block(facts)`, `build_recommendations_block(facts)`, `build_luoshu_block(facts)` — аналогично.
- `passport.py`:
  - `build_passport(ai_data, author_interpretations)` → **список глав** (foundation, will, vitality, intellect, relations, ...).
  - Каждая глава: `data` (расчёт) + `author` (тексты из `interpretations.json`).

### 1.3. Легенда (ai.py + square_prompt.py + analysis_protocol.py)
- `square_prompt.build_square_prompt(ai_data, author_interpretations)` → промпт для ИИ (с `analysis_protocol`).
- `ai.generate(prompt)` → вызов Groq / Gemini / DeepSeek (через `requests`).
- `ai_legend` → текст от ИИ (fallback: `ai_error`).

### 1.4. Сборка (app.py)
- `facts = build_facts(...)` → расчёт.
- `passport = build_passport(ai_data, author_interpretations)` → структура «Паспорта».
- `ai_legend = generate(prompt)` → Легенда.
- `calculation_data = build_calculation_data(...)` → **новый** слой (пока не используется в шаблонах).
- `render_template(...)` → передаёт **всё** (facts, passport, narrative, planes, portrait, conflicts, karma, temporal, recommendations, luoshu, ai_legend, calculation_data).

## 2. Точки дублирования

1. **`interpreter.py` и `passport.py`**:
   - Оба подгружают тексты из `interpretations.json` (по уровню).
   - Оба вычисляют `level` (interpreter через `_digit_short`/`_line_short`, passport через `_digit_level`/`_line_level`).
   - Оба собирают `captures` (interpreter через `facts["digits"][d]["captures"]`, passport через `_get_captures(facts)`).
   - **Вывод:** `passport.py` — **более новая** и **структурированная** версия `interpreter.py`. Они **дублируют** логику подгрузки текстов.

2. **`facts.py` и `calculation.py`**:
   - `facts.build_facts` возвращает `relationships` (с текстами).
   - `calculation.build_calculation_data` возвращает `relationships` (без текстов, с `interpretation_ref`).
   - **Вывод:** `calculation_data` — **чистый** слой, `facts` — **с текстами**. Дублирования нет, но есть **пересечение** (оба собирают `relationships`).

3. **`square_prompt.py` и `analysis_protocol.py`**:
   - `square_prompt` собирает промпт для ИИ.
   - `analysis_protocol` — **новый** слой анализа (что именно анализировать).
   - **Вывод:** `analysis_protocol` **дополняет** `square_prompt`, не дублирует.

## 3. Где тексты (и где используются)

| Поле | Источник | Где используется |
|---|---|---|
| `digits[d].text` | `interpretations.json` | `interpreter._digit_short`, `passport._select_digit_author` |
| `digits[d].thesis` | `interpretations.json` (первое предложение) | `facts.build_facts` (только для внутреннего использования) |
| `digits[d].symbol_title` / `symbol_text` | `interpretations.json` | `interpreter._digit_short`, `passport._select_digit_author`, popup |
| `lines[cells].text` | `interpretations.json` | `interpreter._line_short`, `passport._select_line_author` |
| `lines[cells].thesis` | `interpretations.json` | `facts.build_facts` |
| `captures[].short` / `full` | `captures.json` | `facts.build_facts` (в `captures`), `passport._get_captures` |
| `transitions[].short` / `text` | `transitions.json` | `facts.build_transitions`, `interpreter.build_transitions_block`, `passport._get_transitions` |
| `narrative` | `narrative.json` | `interpreter.build_narrative` |
| `karma.digits[].text` / `karma.lines[].text` | `narrative.json` (или `interpreter`) | `interpreter.build_karma_block` |
| `temporal.text` | `narrative.json` (или `interpreter`) | `interpreter.build_temporal_block` |
| `schools.py` / `school_interpretations.json` | TODO: уточнить по коду | TODO: уточнить по коду |
| `square_prompt.py` | собирает тексты из `facts` / `interpretations.json` | `ai.generate` (промпт для ИИ) |
| `analysis_protocol.py` | TODO: уточнить по коду | TODO: уточнить по коду |
| `ai_legend` | `ai.generate` | `app.py` → `render_template` |

## 4. Где `calculation_data`

- `app.py` **добавляет** `calculation_data = build_calculation_data(...)` (шаг 4).
- **Пока не используется** в шаблонах (`templates/result.html` **не содержит** `calculation_data`).
- **Потенциал:** `calculation_data` — **основание** для `passport.py` (вместо `facts`) и `square_prompt.py` (вместо `ai_data`). Но это **большой** рефакторинг.

## 4.1. Покрытие тестами (дополнение)

`check_calculation.py` сравнивает `calculation_data` с `build_facts()` на 5 датах.
Это покрывает **только** слой `calculation.py` ↔ `facts.py`.

**Не покрыты тестами:**
- `passport.py` — структура «Паспорта» (data + author), логика `_digit_level` / `_line_level` / `_get_captures` / `_get_transitions`.
- `interpreter.py` — `build_narrative`, `build_planes`, `build_portrait`, `build_conflicts_block`, `build_transitions_block`, `build_karma_block`, `build_scenarios_block`, `build_temporal_block`, `build_recommendations_block`, `build_luoshu_block`.
- `ai.py` — fallback на `AIError` (сетевые ошибки) не проверяется автоматически.
- `schools.py` — TODO: уточнить по коду, есть ли тесты.
- `square_prompt.py` — сборка промпта не покрыта.
- `analysis_protocol.py` — TODO: уточнить по коду.

**Риск:** при изменении `facts.py` или JSON-файлов текстов (`interpretations.json`, `captures.json`, `transitions.json`, `narrative.json`) регрессии в `passport`/`interpreter`/`ai` не будут пойманы автоматически.

## 5. Риски при переходе на `calculation_data`

1. **`passport.py`** ожидает `facts` (с текстами: `thesis`, `captures`, `transitions`). Если передать `calculation_data` (без текстов), `_get_captures` / `_get_transitions` **не найдут** текстов. **Решение:** `passport.py` должен **подгружать** тексты из JSON по `interpretation_ref` (как `interpreter.py`).
2. **`interpreter.py`** ожидает `facts` (с текстами). Если передать `calculation_data`, `build_narrative` / `build_portrait` **не найдут** `thesis` / `captures`. **Решение:** добавить **новые** функции `build_*_from_calc`, которые читают `calculation_data` и **подгружают** тексты.
3. **`app.py`** передаёт `facts` в `render_template`. Если переключить на `calculation_data`, шаблоны **сломаются** (они ожидают `facts.digits`, `facts.lines` и т.д.). **Решение:** передавать **и** `facts`, **и** `calculation_data` (параллельно), пока шаблоны не будут обновлены.
4. **`square_prompt.py`** ожидает `ai_data` (с `facts`). Если переключить на `calculation_data`, промпт **потеряет** тексты (`thesis`, `captures`). **Решение:** `square_prompt` должен **подгружать** тексты из JSON по `interpretation_ref`.

## 6. Рекомендации (3–5 шагов)

1. **Не менять `passport.py` и `interpreter.py`** на этом этапе. Они **работают** (200 на проде). `calculation_data` — **параллельный** слой.
2. **Добавить в `interpreter.py`** новые функции `build_*_from_calc(calculation_data)`, которые **подгружают** тексты из JSON по `interpretation_ref`. **Старые** функции **оставить** (для fallback).
3. **Добавить в `app.py`** вызов новых функций **параллельно** со старыми (передать в шаблон `narrative_from_calc`, `portrait_from_calc` и т.д.). Шаблоны **пока не менять**.
4. **Постепенно** (шаги 5–6) **переключать** шаблоны на новые данные (`narrative_from_calc` → `narrative`, `portrait_from_calc` → `portrait`).
5. **`passport.py`** — **отдельная задача** (объединить с `interpreter.py` или оставить как «Паспорт» с текстами). **Не трогать** на шагах 4–6.

## 7. Открытые вопросы

1. **`passport.py` vs `interpreter.py`** — объединять или оставить два слоя? Сейчас они дублируют логику подгрузки текстов (см. раздел 2.1).
2. **`schools.py` / `school_interpretations.json`** — кто владелец, какая структура, где используются? В таблице раздела 3 не отражены.
3. **`square_prompt.py` vs `analysis_protocol.py`** — где граница ответственности? `analysis_protocol` в контексте v2.15 не упоминался — это новый слой?
4. **Тесты** — какие модули покрыты, какие нет (см. раздел 4.1)? Есть ли CI, который их запускает?
5. **`calculation_data`** — когда и как переключать шаблоны на новый слой (шаги 5–6 плана)? Нужен ли feature-flag?

---

**Вывод:** `calculation_data` — **правильный** слой (чистый расчёт). Но **переход** на него **рискован** (шаблоны, `passport`, `interpreter`). **Безопасный путь:** добавить **параллельно**, **не ломая** старое. **Шаги 4–6** — постепенно.
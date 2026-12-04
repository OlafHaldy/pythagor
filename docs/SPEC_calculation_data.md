# SPEC: Единый расчётный объект `calculation_data`

**Версия:** 1.2
**Статус:** утверждён
**Проект:** Pythagor
**Связанные модули:** `numerology.py`, `facts.py`, `calculation.py` (новый), `resolver.py` (новый), `metadata.json` (новый), `passport.py`, `app.py`

> Примечание о версионировании: **версия документа** (1.2) и поле `schema_version`
> внутри объекта (`"1.0"`) — разные вещи. `schema_version` описывает форму самого
> `calculation_data` и в v1.2 не менялась.

---

## 1. Назначение

`calculation_data` — **единый объект расчётных данных**, который используется как основание для:

- **Паспорта** (структурированные факты, аккордеоны);
- **Легенды** (ИИ-интерпретация, `ai.py`);
- любых будущих представлений (PDF, шаринг, API).

**Главный принцип:** расчётный объект содержит **только значения, классификации и ссылки на смысловые источники**, но **не содержит готовых повествовательных текстов**. Тексты хранятся в JSON-словарях (`interpretations.json`, `narrative.json`, `transitions.json`, `captures.json`) и подгружаются при отображении по `interpretation_ref`.
*«Полная спецификация — в приложенном файле `docs/SPEC_calculation_data.md`. Прочитай его перед началом работы».*
---

## 2. Структура объекта

```json
{
  "schema_version": "1.0",
  "meta": {
    "system": "pythagor",
    "calculation_version": "3.1"
  },
  "input": {
    "birthdate": "YYYY-MM-DD",
    "working_numbers": [int, int, int, int]
  },
  "matrix": {
    "1": int, "2": int, "3": int,
    "4": int, "5": int, "6": int,
    "7": int, "8": int, "9": int
  },
  "indicators": {
    "digits": {
      "1": { "count": int, "level": "zone|weak|balanced|strong|overload" }
    },
    "lines": {
      "147": {
        "filled": int,
        "total": int,
        "overloaded": bool,
        "level": "zone|weak|balanced|strong|overload",
        "captured_digits": [str]
      }
    },
    "planes": {
      "mental":   { "total": int, "filled": int, "level": "..." },
      "emotional":{ "total": int, "filled": int, "level": "..." },
      "physical": { "total": int, "filled": int, "level": "..." }
    },
    "dominant": {
      "line":  { "cells": "147", "type": "человек-цель", "arch": "action", "overloaded": bool, "total": int },
      "digit": { "digit": "1", "count": int },
      "plane": { "key": "mental", "level": "..." }
    },
    "conflicts": [
      {
        "line": "Духовность",
        "cells": "159",
        "strong": ["1", "9"],
        "weak": ["5"],
        "empty": [],
        "overloaded": true,
        "weight": 8
      },
      {
        "line": "Темперамент",
        "cells": "357",
        "strong": [],
        "weak": [],
        "empty": [],
        "overloaded": false,
        "weight": 0,
        "plane": "Эмоциональная плоскость"
      }
    ],
    "karma": {
      "digits": ["3", "6", "8"],
      "lines":  ["369"],
      "karma_refs": {
        "digits": { "3": "karma.digits.3", "6": "karma.digits.6", "8": "karma.digits.8" },
        "lines":  { "369": "karma.lines.369" }
      }
    },
    "temporal": {
      "current_year": int,
      "personal_year": int,
      "interpretation_ref": "temporal.years.<personal_year>"
    },
    "luoshu": {
      "planes": { "key": { "total": int, "level": "..." } }
    }
  },
  "relationships": {
    "captures": [
      {
        "digit": "1",
        "line_cells": "147",
        "archetype": "action",
        "interpretation_ref": "captures.1.action"
      }
    ],
    "transitions": [
      {
        "from": "1",
        "to": "8",
        "interpretation_ref": "transitions.1_to_8"
      }
    ]
  }
}
---

## 4. Пояснения к отдельным полям

- `indicators.lines[<cells>].captured_digits` — только те цифры линии, которые **реально присутствуют в матрице** (`matrix[digit] > 0`) и участвуют в захвате. Семантика совпадает с `captured_digits_filled` из `numerology.interpret_lines`: при перегрузке линии (`overloaded == true`) перечисляются присутствующие цифры линии, для не перегруженной линии — пустой список. Алгоритм определения захватов при этом не меняется (цифра «захватывается», если линия перегружена, `total >= 6`).
- `indicators.conflicts[].weak` — цифры линии со значением `matrix[digit] <= 1`. Поскольку `empty` — это цифры со значением `matrix[digit] == 0`, множество `empty` **вложено** в `weak` (`empty ⊆ weak`): пустая цифра одновременно попадает и в `weak`, и в `empty`. Это соответствует алгоритму `facts._build_conflicts`.
- `indicators.conflicts[].plane` — **необязательное** поле. Присутствует только у конфликтов правила «перегруженная плоскость ↔ пустая линия» и содержит заголовок перегруженной плоскости. У остальных конфликтов поля `plane` нет.
- `relationships.captures[].interpretation_ref` **может повторяться**: разные связи вправе ссылаться на одну и ту же авторскую трактовку (например, две линии захватывают одну цифру с одинаковым `archetype`). Каждая связь сохраняется отдельной записью; множественные захваты не теряются. Уникальность обеспечивает комбинация `digit + line_cells + archetype`, а **не** `interpretation_ref`.
- `indicators.karma.karma_refs` — **вторичная** карта «идентификатор → ссылка» для резолва текстов кармы. Первичные `digits` / `lines` (списки идентификаторов) сохранены без изменений; `karma_refs` дублирует их в виде ссылок. Текстов кармы в `calculation_data` нет (см. раздел 5).
- `indicators.temporal` **может быть `null`** — если год не рассчитан. При этом ссылка `interpretation_ref` также отсутствует (её нет у `null`). Когда год рассчитан, `interpretation_ref` указывает на тему и текст персонального года (см. раздел 5).

---

## 5. Формат `interpretation_ref`

**Для захватов:** `captures.{digit}.{archetype}`
Пример: `captures.1.action` → `captures.json["captures"]["1"]["action"]["full"]`

**Для переходов:** `transitions.{from}_to_{to}`
Пример: `transitions.1_to_8` → `transitions.json["pairs"]` с `from="1", to="8"`

**Для кармы — цифры:** `karma.digits.{digit}`
Пример: `karma.digits.3` → `narrative.json["karma"]["digits"]["3"]` (строка-текст).

**Для кармы — линии:** `karma.lines.{cells}`
Пример: `karma.lines.369` → `narrative.json["karma"]["lines"]["369"]` (строка-текст).

**Для персонального года (temporal):** `temporal.years.{personal_year}`
Пример: `temporal.years.8` → `narrative.json["temporal"]["years"]["8"]` = `{theme, text}`.
Ключ — персональный год `1..9` (не календарный). Если `indicators.temporal == null`, ссылки нет.

Резолв выполняет `resolver.py`: `resolve_capture(ref)`, `resolve_transition(ref)`,
`resolve_karma(ref)`, `resolve_temporal(personal_year)`. Отсутствующий `ref` → пустые строки
(`""` или `{theme: "", text: ""}`), исключений не бросается.

**Правило:** `interpretation_ref` — **стабильный строковый ключ**, не зависящий от текста. Если текст в JSON меняется — `ref` остаётся.

**Повторяемость:** `interpretation_ref` **не обязан быть уникальным** внутри `relationships.captures` / `relationships.transitions`. Разные связи могут ссылаться на одну и ту же трактовку, поэтому повторяющийся `ref` — не ошибка. Дедупликация по `ref` запрещена: она приводила бы к потере множественных захватов. Уникальность связи задаётся её составным идентификатором: для захвата — `digit + line_cells + archetype`, для перехода — `from + to`.

---

## 6. Правила классификации (`level`)

| Уровень | Условие |
|---|---|
| `zone` | `count == 0` / `filled == 0` / `total == 0` |
| `weak` | `count == 1` / `filled == 1` |
| `balanced` | `count == 2` / `filled == 2` |
| `strong` | `count >= 3` / `filled >= 3` / `total` в норме |
| `overload` | `total >= 6` (для линий и плоскостей) |

**Область применения:** таблица выше задаёт уровень (`level`) для `indicators.digits`, `indicators.lines` и `indicators.planes`. Поля `strong` / `weak` / `empty` внутри `indicators.conflicts` — это **наборы цифр**, а не уровни, и классифицируются иначе: `strong` = `matrix[digit] >= 3`, `weak` = `matrix[digit] <= 1`, `empty` = `matrix[digit] == 0`. Поэтому пустая цифра одновременно входит и в `weak`, и в `empty` (см. раздел 4).

---

## 7. Критерии завершения задачи № 1

1. Создан модуль `calculation.py` с функцией `build_calculation_data(...)`.
2. Объект для `14.02.1991` содержит **все** ключи из раздела 2.
3. `matrix` совпадает с `build_matrix()`.
4. `indicators.lines["147"]["total"] == 6`.
5. `indicators.dominant["line"]["cells"] == "159"`.
6. `relationships.transitions` содержит 5 элементов (`1→8, 2→5, 2→6, 9→3, 9→5`).
7. `relationships.captures` содержит все захваты (для `14.02.1991` — минимум 6).
8. Ни одно поле `thesis`, `short`, `full`, `text` **не присутствует** в `calculation_data`.
9. Проверочный скрипт `check_calculation.py` печатает `OK` для 3–5 дат (включая `14.02.1991` и дату ≥ 2000).
10. `git diff` после шага 1 — **только** новые файлы (`calculation.py`, `check_calculation.py`). `facts.py`, `app.py`, `interpreter.py`, шаблоны — **не изменены**.
11. В объекте присутствуют `indicators.karma.karma_refs` (карта `digits`/`lines`) и `indicators.temporal.interpretation_ref`; оба разрешаются `resolver.py` в тексты `narrative.json` (карма — цифры/линии, персональный год — `{theme, text}`).
12. Создан `metadata.json` — статический справочник отображаемых имён (`planes.<key>.title`, `arch_names.<arch>`), вынесенный из `facts.py`; в `calculation_data` его нет (см. раздел 9).
13. `check_passport.py` при сравнении `build_passport` и `build_passport_from_calculation` даёт паритет по значимым полям (VALUE diff пуст на контрольных датах), exit code `0`.
14. Маршрут `/passport/<id>/chapter/<key>` в `app.py` переключён на `build_passport_from_calculation`; POST `/` (result.html) остаётся на `build_passport`; `build_passport` сохранён как фолбэк.

---

## 8. Что остаётся за рамками задачи № 1

- Замена `facts.py` / `build_facts()` — **следующая задача**.
- Переключение `app.py` на `calculation_data` — **следующая задача**.
- Адаптация `interpreter.py` / `passport.py` под `calculation_data` — **следующая задача**.
- Объединение `interpretations.json` и `school_interpretations.json` — **отдельная задача**.
- Изменение интерфейса, CSS, JS — **не входит**.

---

## 9. `metadata.json` — статический справочник метаданных

`metadata.json` **не входит** в `calculation_data` (главный принцип раздела 1) и **не
участвует в расчёте**. Это статический справочник отображаемых имён, ранее
захардкоженных в `facts.py`, вынесенный в отдельный файл для отображения и сборки
промпта.

Содержимое:

- `planes.<key>.title` — человекочитаемые названия плоскостей:
  - `mental` → `"Ментальная плоскость"`;
  - `emotional` → `"Эмоциональная плоскость"`;
  - `physical` → `"Физическая плоскость"`.
  - Источник (до выноса): `facts.py` L320–336.
- `arch_names.<arch>` — падежные формы архетипов для промпта/текста:
  - `action` → `"действия"`;
  - `connection` → `"связи"`;
  - `stability` → `"устойчивости"`;
  - `intensity` → `"накала"`.
  - Источник (до выноса): `facts.py` L30–35.

**`luoshu`.** Названия плоскостей Ло-Шу (`luoshu.name` / `luoshu.cells`) в
`metadata.json` **не дублируются**: они берутся из `narrative.json["luoshu"]["planes"]`
(`intellect`, `will`, `instinct`, `golden`, `silver`), чтобы не держать два источника
правды.

**Чтение:** `resolver.load_metadata()` — кэш, файл читается один раз при первом
обращении.

**Назначение:** `metadata.json` — **только для отображения и промпта**. Расчётные
значения, классификации и ссылки по-прежнему даёт `calculation_data`; `metadata.json` не
содержит ни значений матрицы, ни уровней, ни `interpretation_ref`.

---

## 10. Потребители `calculation_data`

| Потребитель | Роль |
|---|---|
| `check_calculation.py` | Валидация объекта против `EXPECTED` на контрольных датах (exit `0`). |
| `passport.py::build_passport_from_calculation` | Сборка паспорта из `calculation_data` (параллельно с `build_passport`). |
| `app.py`, маршрут `/passport/<id>/chapter/<key>` | Сборка AI-промпта главы через `build_passport_from_calculation`. |
| `app.py`, POST `/` (`result.html`) | Остаётся на `build_passport` (шаблон `chapter.data` не читает). |
| `resolver.py` | Резолв `interpretation_ref`, `karma.digits.*` / `karma.lines.*`, `temporal.years.*` в тексты JSON-словарей. |

`build_passport` **сохранён** как фолбэк и продолжает использоваться в POST `/`.

---

## Changelog

### v1.2 — зафиксировано состояние задачи № 1

- Поднята версия документа до 1.2; добавлено примечание о различии версии документа
  (1.2) и `schema_version` объекта (`"1.0"`).
- **Раздел 2 (структура):** в `indicators.karma` добавлена карта `karma_refs`
  (`{digits: {d: …}, lines: {cells: …}}`); в `indicators.temporal` добавлено
  `interpretation_ref = "temporal.years.<personal_year>"`.
- **Раздел 4 (пояснения):** добавлены пункты про `karma_refs` (вторичная карта,
  первичные `digits`/`lines` сохранены, текстов нет) и про возможность
  `indicators.temporal == null` (тогда ссылки нет).
- **Раздел 5 (`interpretation_ref`):** добавлены refs для кармы
  (`karma.digits.<digit>` → `narrative.json["karma"]["digits"][digit]`,
  `karma.lines.<cells>` → `narrative.json["karma"]["lines"][cells]`) и для
  персонального года (`temporal.years.<personal_year>` →
  `narrative.json["temporal"]["years"][str(personal_year)] = {theme, text}`);
  описаны методы `resolver.py`.
- **Раздел 7 (критерии задачи № 1):** добавлены пункты про `karma_refs` /
  `temporal.interpretation_ref`, `metadata.json`, паритет `check_passport.py`
  (exit `0`), переключение маршрута главы.
- **Новый раздел 9:** `metadata.json` — статический справочник метаданных
  (`planes.<key>.title`, `arch_names.<arch>`); `luoshu` тянется из `narrative.json`;
  не входит в `calculation_data`, не участвует в расчёте.
- **Новый раздел 10:** потребители `calculation_data` (`check_calculation.py`,
  `passport.build_passport_from_calculation`, маршрут главы в `app.py`, `resolver.py`).

### v1.1

- Описаны `indicators.lines[].captured_digits`, вложенность `empty ⊆ weak` в
  `indicators.conflicts`, необязательное поле `conflicts[].plane`.
- Зафиксировано, что `relationships.captures[].interpretation_ref` может повторяться
  (дедупликация по `ref` запрещена).

### v1.0

- Первоначальная структура объекта, формат `interpretation_ref`, правила
  классификации (`level`), критерии завершения задачи № 1.

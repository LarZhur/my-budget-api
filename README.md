# Мої витрати — API на FastAPI + сторінка Streamlit

Домашнє завдання 8, варіант 2: мій проєкт «Мої витрати» (ДЗ 5–7) тепер має власне API.
Дані лежать у базі SQLite `my_app.db`, API на FastAPI читає й змінює їх,
а сторінка Streamlit отримує дані **лише через API** (бібліотека `requests`).

Дані вигадані, без особистої інформації.

## Як усе пов'язано

```
Streamlit (сторінка)  --HTTP-запит-->  FastAPI (main.py)  --SQL-->  my_app.db
                      <--JSON---------                    <--------
```

## Файли

| Файл | Що в ньому |
|---|---|
| `main.py` | API: усі ендпоінти, з'єднання з базою через `Depends(get_db)`, логування |
| `schemas.py` | моделі Pydantic: які дані приймає й віддає API, правила перевірки |
| `streamlit_app.py` | сторінка: фільтри, показники, таблиця, графік, вкладка «Керування» |
| `make_db.py` | створює `my_app.db` з `data/expenses.csv` (з ДЗ 7) |
| `app/` | логіка з ДЗ 5–6: читання CSV, підрахунки, фільтри |
| `my_app.db` | база: таблиці `categories` і `expenses` |
| `api.log` | лог API (з'являється після першого запуску) |
| `screenshots/` | знімки /docs з виконаними запитами |

## Встановлення (Windows, VS Code, один раз)

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Запуск — два термінали

**Термінал 1 — API:**
```
.venv\Scripts\activate
fastapi dev main.py
```
Документація з кнопками Try it out: http://127.0.0.1:8000/docs

**Термінал 2 — сторінка** (у VS Code: Terminal → New Terminal, або «+» над терміналом):
```
.venv\Scripts\activate
streamlit run streamlit_app.py
```
Сторінка відкриється на http://localhost:8501.
Якщо API не запущене, сторінка покаже повідомлення «API недоступне».

Якщо бази `my_app.db` немає, API створить її саме під час запуску (з `data/expenses.csv`).

## Ендпоінти

| Метод | Адреса | Що робить | Коди |
|---|---|---|---|
| GET | `/api/expenses` | список витрат; фільтри `?category=кава`, `?required=true` | 200 |
| GET | `/api/expenses/{id}` | одна витрата | 200, 404 |
| POST | `/api/expenses` | додати витрату | 201, 404 (немає категорії), 422 |
| PATCH | `/api/expenses/{id}` | змінити лише передані поля | 200, 404, 422 |
| DELETE | `/api/expenses/{id}` | видалити витрату | 204, 404 |
| GET | `/api/categories` | усі категорії | 200 |
| GET | `/api/stats/by-category` | кількість і сума за категоріями | 200 |

### Приклади JSON

Додати витрату (POST `/api/expenses`):
```json
{"date": "2026-12-29", "category_id": 2, "amount": 85}
```
Відповідь 201:
```json
{"id": 11, "date": "2026-12-29", "category_id": 2, "category": "кава", "amount": 85.0, "required": false}
```

Змінити лише суму (PATCH `/api/expenses/11`):
```json
{"amount": 120}
```

Неправильні дані — відповідь 422 (сума має бути більшою за 0):
```json
{"date": "2026-12-29", "category_id": 2, "amount": 0}
```

## Правила перевірки (Pydantic)

- `date` — дата у форматі РРРР-ММ-ДД;
- `category_id` — ціле число ≥ 1, категорія має існувати в базі (інакше 404);
- `amount` — більше за 0 і не більше за 1 000 000.

## Лог `api.log`

- `INFO` — запуск і зупинка API, список, додавання, зміна, видалення;
- `WARNING` — «не знайдено» (404) і неправильні дані (422);
- `ERROR` з traceback — непередбачені помилки (500).

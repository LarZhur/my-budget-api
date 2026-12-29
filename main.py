"""API «Мої витрати» на FastAPI (домашнє завдання 8, варіант 2).

Запуск з папки проєкту (з увімкненим .venv):
    fastapi dev main.py
Документація з кнопками Try it out:  http://127.0.0.1:8000/docs
"""
import logging
import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

import make_db
from app.config import BASE_DIR
from schemas import Category, CategoryTotal, Expense, ExpenseCreate, ExpenseUpdate

DB_FILE = BASE_DIR / "my_app.db"
LOG_FILE = BASE_DIR / "api.log"

# ---------- Логування у файл api.log ----------
# Кожен рядок: дата і час, рівень (INFO / WARNING / ERROR), повідомлення.
log = logging.getLogger("my_budget_api")
log.setLevel(logging.INFO)
if not log.handlers:  # щоб під час перезапуску не додавати другий обробник
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(file_handler)


# ---------- Запуск і зупинка сервера ----------
@asynccontextmanager
async def lifespan(app):
    """Виконується один раз під час запуску сервера (до yield) і під час зупинки (після)."""
    if not DB_FILE.exists():
        log.warning("Бази %s немає — створюю її з data/expenses.csv", DB_FILE.name)
        make_db.main()
    log.info("API запущено, база: %s", DB_FILE.name)
    yield
    log.info("API зупинено")


app = FastAPI(title="Мої витрати — API", lifespan=lifespan)


# ---------- З'єднання з базою на кожен запит ----------
def get_db():
    """Відкриває з'єднання з базою для одного запиту і закриває його після відповіді.

    FastAPI викликає цю функцію сам, коли бачить Depends(get_db).
    """
    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row         # рядки можна читати за назвою стовпця: row["amount"]
    connection.execute("PRAGMA foreign_keys = ON")  # SQLite перевірятиме FOREIGN KEY
    try:
        yield connection
    finally:
        connection.close()


# Запит, який повертає витрати разом із назвою категорії (JOIN, як у ДЗ 7)
EXPENSES_SQL = """
SELECT e.id, e.date, e.category_id, c.name AS category, e.amount, c.required
FROM expenses AS e
JOIN categories AS c ON e.category_id = c.id
"""


def row_to_expense(row):
    """Перетворює рядок бази на словник для відповіді (required 0/1 → False/True)."""
    expense = dict(row)
    expense["required"] = bool(expense["required"])
    return expense


def find_expense(db, expense_id):
    """Шукає витрату за id. Якщо її немає — пише WARNING у лог і повертає 404."""
    row = db.execute(EXPENSES_SQL + " WHERE e.id = ?", (expense_id,)).fetchone()
    if row is None:
        log.warning("Витрату id=%s не знайдено", expense_id)
        raise HTTPException(status_code=404, detail=f"Витрату з id={expense_id} не знайдено")
    return row_to_expense(row)


def check_category(db, category_id):
    """Перевіряє, що категорія існує; інакше — 404."""
    row = db.execute("SELECT id FROM categories WHERE id = ?", (category_id,)).fetchone()
    if row is None:
        log.warning("Категорію id=%s не знайдено", category_id)
        raise HTTPException(status_code=404, detail=f"Категорію з id={category_id} не знайдено")


# ---------- Обробники помилок ----------
@app.exception_handler(RequestValidationError)
async def log_validation_error(request: Request, error: RequestValidationError):
    """Неправильні дані (422): пишемо в лог і віддаємо стандартну відповідь FastAPI."""
    log.warning("422 %s %s: %s", request.method, request.url.path, error.errors())
    return await request_validation_exception_handler(request, error)


@app.exception_handler(Exception)
async def log_unexpected_error(request: Request, error: Exception):
    """Непередбачена помилка (500): пишемо в лог разом із traceback."""
    log.exception("Помилка під час %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Внутрішня помилка сервера"})


# ---------- Ендпоінти ----------
@app.get("/api/categories", response_model=list[Category])
def list_categories(db: sqlite3.Connection = Depends(get_db)):
    """Усі категорії (потрібні сторінці для списку вибору)."""
    rows = db.execute("SELECT id, name, required FROM categories ORDER BY name").fetchall()
    return [{"id": row["id"], "name": row["name"], "required": bool(row["required"])} for row in rows]


@app.get("/api/expenses", response_model=list[Expense])
def list_expenses(
    category: str | None = None,
    required: bool | None = None,
    db: sqlite3.Connection = Depends(get_db),
):
    """Список витрат. Фільтри (необов'язкові): ?category=кава  ?required=true"""
    sql = EXPENSES_SQL + " WHERE 1 = 1"
    params = []
    if category is not None:
        sql += " AND c.name = ?"
        params.append(category)
    if required is not None:
        sql += " AND c.required = ?"
        params.append(int(required))
    sql += " ORDER BY e.date, e.id"
    rows = db.execute(sql, params).fetchall()
    log.info("Список витрат: %s шт. (category=%s, required=%s)", len(rows), category, required)
    return [row_to_expense(row) for row in rows]


@app.get("/api/expenses/{expense_id}", response_model=Expense)
def get_expense(expense_id: int, db: sqlite3.Connection = Depends(get_db)):
    """Одна витрата; 404, якщо такої немає."""
    return find_expense(db, expense_id)


@app.post("/api/expenses", response_model=Expense, status_code=201)
def create_expense(new_expense: ExpenseCreate, db: sqlite3.Connection = Depends(get_db)):
    """Додати витрату. Відповідь 201 Created і створена витрата з новим id."""
    check_category(db, new_expense.category_id)
    cursor = db.execute(
        "INSERT INTO expenses (date, category_id, amount) VALUES (?, ?, ?)",
        (new_expense.date.isoformat(), new_expense.category_id, new_expense.amount),
    )
    db.commit()
    log.info("Додано витрату id=%s: %s грн", cursor.lastrowid, new_expense.amount)
    return find_expense(db, cursor.lastrowid)


@app.patch("/api/expenses/{expense_id}", response_model=Expense)
def update_expense(expense_id: int, changes: ExpenseUpdate, db: sqlite3.Connection = Depends(get_db)):
    """Частково змінити витрату: передаємо лише ті поля, які змінюються."""
    current = find_expense(db, expense_id)
    data = changes.model_dump(exclude_unset=True, exclude_none=True)  # лише поля, що прийшли в запиті
    if "category_id" in data:
        check_category(db, data["category_id"])

    new_date = data["date"].isoformat() if "date" in data else current["date"]
    new_category_id = data.get("category_id", current["category_id"])
    new_amount = data.get("amount", current["amount"])

    db.execute(
        "UPDATE expenses SET date = ?, category_id = ?, amount = ? WHERE id = ?",
        (new_date, new_category_id, new_amount, expense_id),
    )
    db.commit()
    log.info("Змінено витрату id=%s: %s", expense_id, data)
    return find_expense(db, expense_id)


@app.delete("/api/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int, db: sqlite3.Connection = Depends(get_db)):
    """Видалити витрату. Відповідь 204 No Content (без тіла); 404, якщо такої немає."""
    find_expense(db, expense_id)
    db.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    db.commit()
    log.info("Видалено витрату id=%s", expense_id)
    return Response(status_code=204)


@app.get("/api/stats/by-category", response_model=list[CategoryTotal])
def stats_by_category(db: sqlite3.Connection = Depends(get_db)):
    """Статистика: кількість і сума витрат за кожною категорією (GROUP BY, як у ДЗ 7)."""
    rows = db.execute(
        """
        SELECT c.name AS category, COUNT(*) AS expenses_count, SUM(e.amount) AS total
        FROM expenses AS e
        JOIN categories AS c ON e.category_id = c.id
        GROUP BY c.name
        ORDER BY total DESC
        """
    ).fetchall()
    log.info("Статистика за категоріями: %s категорій", len(rows))
    return [dict(row) for row in rows]

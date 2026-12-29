"""Моделі Pydantic: які дані API приймає і які віддає.

FastAPI сам перевіряє вхідні дані за цими моделями.
Якщо дані неправильні (не той тип, сума 0, дата не за форматом) —
FastAPI відповідає кодом 422 і пояснює, яке поле не так.
"""
import datetime

from pydantic import BaseModel, Field


class ExpenseCreate(BaseModel):
    """Нова витрата (тіло запиту POST). Усі поля обов'язкові."""

    date: datetime.date                           # формат РРРР-ММ-ДД, наприклад 2026-12-29
    category_id: int = Field(ge=1)                # номер категорії з таблиці categories
    amount: float = Field(gt=0, le=1_000_000)     # сума, грн: більша за 0, не більша за мільйон


class ExpenseUpdate(BaseModel):
    """Зміна витрати (тіло запиту PATCH). Можна передати лише ті поля, які змінюємо."""

    date: datetime.date | None = None
    category_id: int | None = Field(default=None, ge=1)
    amount: float | None = Field(default=None, gt=0, le=1_000_000)


class Expense(BaseModel):
    """Витрата у відповіді API — вже з назвою категорії."""

    id: int
    date: str
    category_id: int
    category: str
    amount: float
    required: bool


class Category(BaseModel):
    """Категорія у відповіді API."""

    id: int
    name: str
    required: bool


class CategoryTotal(BaseModel):
    """Один рядок статистики: категорія, кількість витрат і сума."""

    category: str
    expenses_count: int
    total: float

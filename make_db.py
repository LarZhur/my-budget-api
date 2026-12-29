"""Створює базу my_app.db з data/expenses.csv (домашнє завдання 7).

Запуск з папки my_budget:  python make_db.py
Скрипт можна запускати скільки завгодно разів: він видаляє стару базу і створює її заново.
Рядки читає та сама функція load_expenses, що й програма, тому погані рядки
(id 11, 12, 13) у базу не потрапляють — так само, як і в звіт.
"""
import sqlite3

from app.config import BASE_DIR, DATA_FILE
from app.data_loader import load_expenses

DB_FILE = BASE_DIR / "my_app.db"

# Категорії, яких ще немає у витратах, — щоб LEFT JOIN мав що знайти «без пари»
EXTRA_CATEGORIES = [("спорт", True), ("книги", False)]

SCHEMA = """
CREATE TABLE categories (
    id       INTEGER PRIMARY KEY,
    name     TEXT    NOT NULL UNIQUE,
    required INTEGER NOT NULL CHECK (required IN (0, 1))
);

CREATE TABLE expenses (
    id          INTEGER PRIMARY KEY,
    date        TEXT    NOT NULL,
    category_id INTEGER NOT NULL,
    amount      REAL    NOT NULL CHECK (amount > 0),
    FOREIGN KEY (category_id) REFERENCES categories (id)
);
"""


def main():
    expenses, warnings = load_expenses(DATA_FILE)
    for warning in warnings:
        print(warning)

    # Перевіряємо: одна категорія — завжди однакова позначка «обов'язкова»
    required_by_category = {}
    for expense in expenses:
        name = expense["category"]
        if required_by_category.get(name, expense["required"]) != expense["required"]:
            raise ValueError(f"категорія '{name}' то обов'язкова, то ні — перевірте CSV")
        required_by_category[name] = expense["required"]
    for name, required in EXTRA_CATEGORIES:
        required_by_category.setdefault(name, required)

    DB_FILE.unlink(missing_ok=True)
    connection = sqlite3.connect(DB_FILE)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)

        category_ids = {}
        for name, required in required_by_category.items():
            cursor = connection.execute(
                "INSERT INTO categories (name, required) VALUES (?, ?)", (name, int(required))
            )
            category_ids[name] = cursor.lastrowid

        for expense in expenses:
            connection.execute(
                "INSERT INTO expenses (id, date, category_id, amount) VALUES (?, ?, ?, ?)",
                (expense["id"], expense["date"], category_ids[expense["category"]], expense["amount"]),
            )
        connection.commit()
    finally:
        connection.close()

    print(f"Створено {DB_FILE.name}: {len(category_ids)} категорій, {len(expenses)} витрат")


if __name__ == "__main__":
    main()

"""Сторінка «Мої витрати», яка бере й змінює дані ЛИШЕ через API.

Спочатку запустіть API:          fastapi dev main.py
Потім, у другому терміналі:      streamlit run streamlit_app.py
Сторінка нічого не знає про файл бази — вона лише надсилає запити до API.
"""
from datetime import date

import pandas as pd
import requests
import streamlit as st

from app.services import (
    average_amount,
    classify_amount,
    filter_expenses,
    share_required,
    total_amount,
    totals_by_category,
)

API_URL = "http://127.0.0.1:8000"
TIMEOUT = 5  # секунд чекаємо відповіді API


def api_request(method, path, **kwargs):
    """Надсилає запит до API. Якщо API не запущене — показує помилку і зупиняє сторінку."""
    try:
        return requests.request(method, API_URL + path, timeout=TIMEOUT, **kwargs)
    except requests.exceptions.ConnectionError:
        st.error(
            "API недоступне. Запустіть його в окремому терміналі командою "
            "`fastapi dev main.py` і оновіть сторінку."
        )
        st.stop()


def error_text(response):
    """Зрозумілий текст помилки з відповіді API (404, 422 тощо)."""
    if response.status_code == 422:
        return "Перевірте дані: сума має бути більшою за 0, дата — у форматі РРРР-ММ-ДД."
    try:
        return response.json().get("detail", response.text)
    except ValueError:
        return response.text


st.set_page_config(page_title="Мої витрати", page_icon="💰")
st.title("💰 Мої витрати")
st.info(
    "Дані зберігаються в базі й приходять з API. Фільтри — у бічній панелі; "
    "додати, змінити чи видалити витрату можна у вкладці «Керування». Дані вигадані."
)

# Повідомлення після дії (зберігаємо між перезапусками сторінки)
if "message" in st.session_state:
    st.success(st.session_state.pop("message"))

# ---------- Дані з API ----------
expenses = api_request("GET", "/api/expenses").json()
categories = api_request("GET", "/api/categories").json()
category_ids = {category["name"]: category["id"] for category in categories}

# ---------- Фільтри в бічній панелі ----------
st.sidebar.header("Фільтри")
all_categories = sorted({expense["category"] for expense in expenses})
chosen_categories = st.sidebar.multiselect("Категорії", all_categories, default=all_categories)
kind = st.sidebar.radio("Тип витрат", ["усі", "обов'язкові", "необов'язкові"])
selected = filter_expenses(expenses, chosen_categories, kind)

tab_table, tab_chart, tab_manage = st.tabs(["Таблиця", "Графік", "Керування"])

# ---------- Показники, таблиця, графік ----------
if not selected:
    with tab_table:
        st.warning("За вибраними фільтрами витрат немає. Змініть категорії або тип витрат.")
else:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Кількість витрат", len(selected))
    col2.metric("Загальна сума", f"{total_amount(selected):.0f} грн")
    col3.metric("Середня витрата", f"{average_amount(selected):.1f} грн")
    col4.metric("Обов'язкові", f"{share_required(selected):.1f} %")

    table = pd.DataFrame(selected).drop(columns=["category_id"])
    table["label"] = table["amount"].apply(classify_amount)
    table = table.rename(columns={
        "id": "№", "date": "Дата", "category": "Категорія",
        "amount": "Сума, грн", "required": "Обов'язкова", "label": "Мітка",
    })
    with tab_table:
        st.dataframe(table, hide_index=True, width="stretch")
    with tab_chart:
        by_category = pd.Series(totals_by_category(selected), name="Сума, грн").sort_values(ascending=False)
        st.subheader("Сума витрат за категоріями, грн")
        st.bar_chart(by_category)

# ---------- Керування: додати / змінити / видалити ----------
with tab_manage:
    st.subheader("➕ Додати витрату")
    with st.form("add_form", clear_on_submit=True):
        new_date = st.date_input("Дата", value=date.today())
        new_category = st.selectbox("Категорія", list(category_ids))
        new_amount = st.number_input("Сума, грн", min_value=0.0, step=10.0)
        if st.form_submit_button("Додати"):
            response = api_request("POST", "/api/expenses", json={
                "date": new_date.isoformat(),
                "category_id": category_ids[new_category],
                "amount": new_amount,
            })
            if response.status_code == 201:
                st.session_state["message"] = f"Витрату додано (№ {response.json()['id']})."
                st.rerun()
            else:
                st.error(error_text(response))

    if not expenses:
        st.caption("Витрат ще немає — змінювати й видаляти нічого.")
        st.stop()

    labels = {
        f"№ {e['id']} · {e['date']} · {e['category']} · {e['amount']:.0f} грн": e for e in expenses
    }

    st.subheader("✏️ Змінити витрату")
    chosen_label = st.selectbox("Яку витрату змінити", list(labels), key="edit_choice")
    chosen = labels[chosen_label]
    with st.form("edit_form"):
        edit_date = st.date_input("Дата", value=date.fromisoformat(chosen["date"]))
        names = list(category_ids)
        edit_category = st.selectbox("Категорія", names, index=names.index(chosen["category"]))
        edit_amount = st.number_input("Сума, грн", min_value=0.0, step=10.0, value=float(chosen["amount"]))
        if st.form_submit_button("Зберегти зміни"):
            response = api_request("PATCH", f"/api/expenses/{chosen['id']}", json={
                "date": edit_date.isoformat(),
                "category_id": category_ids[edit_category],
                "amount": edit_amount,
            })
            if response.status_code == 200:
                st.session_state["message"] = f"Витрату № {chosen['id']} змінено."
                st.rerun()
            else:
                st.error(error_text(response))

    st.subheader("🗑️ Видалити витрату")
    delete_label = st.selectbox("Яку витрату видалити", list(labels), key="delete_choice")
    confirm = st.checkbox("Так, я хочу видалити цю витрату")
    if st.button("Видалити", disabled=not confirm):
        expense_id = labels[delete_label]["id"]
        response = api_request("DELETE", f"/api/expenses/{expense_id}")
        if response.status_code == 204:
            st.session_state["message"] = f"Витрату № {expense_id} видалено."
            st.rerun()
        else:
            st.error(error_text(response))

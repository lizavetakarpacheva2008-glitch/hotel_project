"""
Модуль «Номерной фонд».
Функции для управления категориями и номерами гостиницы,
а также поиска свободных номеров на заданные даты.
"""

import sqlite3
from database import get_connection
from exceptions import ValidationException


# ---------------------------------------------------------------
# Функции для категорий
# ---------------------------------------------------------------

def get_all_categories():
    """
    Вернуть список всех категорий номеров.
    Каждая категория — словарь с полями: id, name, price_per_night, capacity.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, name, price_per_night, capacity FROM categories ORDER BY id"
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_category_by_id(category_id):
    """Вернуть категорию по id или None, если не найдена."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, name, price_per_night, capacity FROM categories WHERE id = ?",
        (category_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def add_category(name, price_per_night, capacity):
    """
    Добавить новую категорию номеров.
    Выбрасывает ValidationException при некорректных данных.
    Возвращает id созданной категории.
    """
    # Валидация
    if not name or not name.strip():
        raise ValidationException("Название категории не может быть пустым.")
    if price_per_night is None or price_per_night <= 0:
        raise ValidationException("Тариф за сутки должен быть больше нуля.")
    if capacity is None or capacity < 1:
        raise ValidationException("Вместимость должна быть не меньше 1.")

    name = name.strip()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO categories (name, price_per_night, capacity) VALUES (?, ?, ?)",
        (name, float(price_per_night), int(capacity)),
    )
    category_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return category_id


def update_category(category_id, name, price_per_night, capacity):
    """
    Обновить данные существующей категории.
    Выбрасывает ValidationException при некорректных данных.
    """
    # Проверим, существует ли категория
    existing = get_category_by_id(category_id)
    if not existing:
        raise ValidationException("Категория с таким id не найдена.")

    # Валидация
    if not name or not name.strip():
        raise ValidationException("Название категории не может быть пустым.")
    if price_per_night is None or price_per_night <= 0:
        raise ValidationException("Тариф за сутки должен быть больше нуля.")
    if capacity is None or capacity < 1:
        raise ValidationException("Вместимость должна быть не меньше 1.")

    name = name.strip()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """UPDATE categories
           SET name = ?, price_per_night = ?, capacity = ?
           WHERE id = ?""",
        (name, float(price_per_night), int(capacity), category_id),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------
# Функции для номеров
# ---------------------------------------------------------------

def get_all_rooms():
    """
    Вернуть список всех номеров с информацией о категории.
    Каждый номер — словарь с полями:
    id, number, category_name, price_per_night, floor, status.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT r.id, r.number, c.name AS category_name,
                  c.price_per_night, r.floor, r.status
           FROM rooms r
           JOIN categories c ON r.category_id = c.id
           ORDER BY r.number"""
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_room_by_id(room_id):
    """
    Вернуть номер по id с информацией о категории.
    Возвращает словарь или None.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT r.id, r.number, r.category_id, c.name AS category_name,
                  c.price_per_night, r.floor, r.status
           FROM rooms r
           JOIN categories c ON r.category_id = c.id
           WHERE r.id = ?""",
        (room_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        result = dict(row)
        # Уберём category_name, оставим category_id для форм
        del result["category_name"]
        return result
    return None


def add_room(number, category_id, floor, status="свободен"):
    """
    Добавить новый номер.
    Выбрасывает ValidationException при некорректных данных.
    Возвращает id созданного номера.
    """
    # Валидация
    if not number or not str(number).strip():
        raise ValidationException("Номер комнаты не может быть пустым.")
    if floor is None or floor < 1:
        raise ValidationException("Этаж должен быть не меньше 1.")
    if status not in ("свободен", "занят", "на уборке", "на ремонте"):
        raise ValidationException(
            "Некорректный статус. Допустимые значения: свободен, занят, на уборке, на ремонте."
        )

    # Проверим, существует ли категория
    if not get_category_by_id(category_id):
        raise ValidationException("Категория с таким id не найдена.")

    number = str(number).strip()
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """INSERT INTO rooms (number, category_id, floor, status)
               VALUES (?, ?, ?, ?)""",
            (number, int(category_id), int(floor), status),
        )
        room_id = cursor.lastrowid
        conn.commit()
    except sqlite3.IntegrityError:
        raise ValidationException("Номер с таким номером уже существует.")
    conn.close()
    return room_id


def update_room(room_id, number, category_id, floor, status):
    """
    Обновить данные существующего номера.
    Выбрасывает ValidationException при некорректных данных.
    """
    # Проверим, существует ли номер
    existing = get_room_by_id(room_id)
    if not existing:
        raise ValidationException("Номер с таким id не найден.")

    # Валидация
    if not number or not str(number).strip():
        raise ValidationException("Номер комнаты не может быть пустым.")
    if floor is None or floor < 1:
        raise ValidationException("Этаж должен быть не меньше 1.")
    if status not in ("свободен", "занят", "на уборке", "на ремонте"):
        raise ValidationException(
            "Некорректный статус. Допустимые значения: свободен, занят, на уборке, на ремонте."
        )
    if not get_category_by_id(category_id):
        raise ValidationException("Категория с таким id не найдена.")

    number = str(number).strip()
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """UPDATE rooms
               SET number = ?, category_id = ?, floor = ?, status = ?
               WHERE id = ?""",
            (number, int(category_id), int(floor), status, room_id),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise ValidationException("Номер с таким номером уже существует.")
    conn.close()


# ---------------------------------------------------------------
# Удаление номеров
# ---------------------------------------------------------------

def delete_room(room_id):
    """
    Удалить номер по id.

    Проверяет, нет ли активных броней на этот номер.
    Если есть — выбрасывает ValidationException.

    Параметры:
        room_id — id номера

    Возвращает:
        True — если номер удалён

    Исключения:
        ValidationException — номер не найден или есть активные брони
    """
    existing = get_room_by_id(room_id)
    if not existing:
        raise ValidationException("Номер с таким id не найден.")

    conn = get_connection()
    cursor = conn.cursor()

    # Проверяем активные брони на этот номер
    cursor.execute(
        """SELECT COUNT(*) as cnt FROM bookings
           WHERE room_id = ? AND status != 'отменена'""",
        (room_id,),
    )
    active_bookings = cursor.fetchone()["cnt"]

    if active_bookings > 0:
        conn.close()
        raise ValidationException(
            "На номере есть активные брони — сначала завершите их."
        )

    # Удаляем номер
    cursor.execute("DELETE FROM rooms WHERE id = ?", (room_id,))
    conn.commit()
    conn.close()
    return True


# ---------------------------------------------------------------
# Поиск свободных номеров
# ---------------------------------------------------------------

def find_free_rooms(date_in, date_out):
    """
    Вернуть список свободных номеров на указанный интервал дат.

    Номер считается свободным, если на указанные даты нет активной
    брони — то есть нет записи в таблице bookings, у которой период
    [date_in, date_out] пересекается с периодом существующей брони
    и статус этой брони не равен «отменена».

    Условия пересечения периодов:
        new_date_in <= existing_date_out AND new_date_out >= existing_date_in

    Параметры:
        date_in  — дата заезда (строка в формате YYYY-MM-DD)
        date_out — дата выезда (строка в формате YYYY-MM-DD)

    Возвращает:
        Список словарей с полями:
        id, number, category_name, price_per_night, floor, status
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT r.id, r.number, c.name AS category_name,
                  c.price_per_night, r.floor, r.status
            FROM rooms r
            JOIN categories c ON r.category_id = c.id
            WHERE r.id NOT IN (
                SELECT room_id
                FROM bookings
                WHERE status != 'отменена'
                  AND date_in < ?
                  AND date_out > ?
            )
            ORDER BY r.number""",
        (date_out, date_in),
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

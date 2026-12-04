"""
Модуль «Бронирование».
Функции для управления бронями номеров гостиницы с обработкой конфликтов.
Интегрируется с модулем «Номерной фонд» через find_free_rooms().
"""

import sqlite3
from datetime import datetime
from database import get_connection
from exceptions import ValidationException, BookingConflictException
from roomfund import find_free_rooms, get_room_by_id as _get_room_from_roomfund
from billing import calculate_invoice, save_invoice_to_booking
from bookings_logic import dates_overlap, calculate_nights, calculate_accommodation_total
from debug_logger import logger


# ---------------------------------------------------------------
# Справочные функции
# ---------------------------------------------------------------

def get_all_guests():
    """Вернуть список всех гостей."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, fio, phone, passport FROM guests ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_guest_by_id(guest_id):
    """Вернуть гостя по id или None."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, fio, phone, passport FROM guests WHERE id = ?",
        (guest_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


# ---------------------------------------------------------------
# Функции для бронирований
# ---------------------------------------------------------------

def get_all_bookings():
    """
    Вернуть список всех броней с информацией о госте и номере.
    Каждая бронь — словарь с полями:
    id, guest_fio, guest_phone, room_number, category_name,
    date_in, date_out, status, total_amount.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT b.id, g.fio AS guest_fio, g.phone AS guest_phone,
                  r.number AS room_number, c.name AS category_name,
                  b.date_in, b.date_out, b.status, b.total_amount
           FROM bookings b
           JOIN guests g ON b.guest_id = g.id
           JOIN rooms r ON b.room_id = r.id
           JOIN categories c ON r.category_id = c.id
           ORDER BY b.date_in DESC, b.id"""
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_booking(booking_id):
    """
    Вернуть бронь по id с полной информацией.
    Возвращает словарь или None.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT b.*, g.fio AS guest_fio, g.phone AS guest_phone,
                  r.number AS room_number, r.category_id,
                  c.name AS category_name, c.price_per_night
           FROM bookings b
           JOIN guests g ON b.guest_id = g.id
           JOIN rooms r ON b.room_id = r.id
           JOIN categories c ON r.category_id = c.id
           WHERE b.id = ?""",
        (booking_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        result = dict(row)
        # Уберём category_name, оставим category_id для форм
        del result["category_name"]
        return result
    return None


def _dates_overlap(date_in1, date_out1, date_in2, date_out2):
    """
    Проверить, пересекаются ли два интервала дат.

    Обёртка над bookings_logic.dates_overlap для обратной совместимости.
    """
    return dates_overlap(date_in1, date_out1, date_in2, date_out2)


def _check_booking_conflict(room_id, date_in, date_out, exclude_booking_id=None):
    """
    Проверить, есть ли конфликт бронирования для указанного номера и дат.

    Ищет в базе все не «отменённые» брони для данного номера,
    пересекающиеся с запрошенными датами.

    Параметры:
        room_id            — id номера
        date_in            — дата заезда (YYYY-MM-DD)
        date_out           — дата выезда (YYYY-MM-DD)
        exclude_booking_id — id брони, которую исключаем из проверки
                             (используется при редактировании)

    Возвращает:
        None — если конфликта нет
        str  — номер номера при конфликте
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = """SELECT id, date_in, date_out, status
                FROM bookings
                WHERE room_id = ?
                  AND status != 'отменена'
                  AND date_in < ?
                  AND date_out > ?"""
    params = [room_id, date_out, date_in]

    if exclude_booking_id:
        query += " AND id != ?"
        params.append(exclude_booking_id)

    cursor.execute(query, params)
    conflicts = cursor.fetchall()
    conn.close()

    if conflicts:
        conflict = conflicts[0]
        return str(conflict["id"])  # вернём id конфликтующей брони

    return None


def add_booking(guest_id, room_id, date_in, date_out, status="создана"):
    """
    Создать новое бронирование.

    Использует find_free_rooms() из roomfund.py для проверки
    доступности номера. Затем дополнительно проверяет конфликты
    через _check_booking_conflict().

    Параметры:
        guest_id   — id гостя
        room_id    — id номера
        date_in    — дата заезда (YYYY-MM-DD)
        date_out   — дата выезда (YYYY-MM-DD)
        status     — статус брони (по умолчанию «создана»)

    Возвращает:
        id созданной брони

    Исключения:
        ValidationException    — некорректные данные
        BookingConflictException — номер занят на выбранные даты
    """
    # --- Валидация ---
    if not guest_id or int(guest_id) < 1:
        raise ValidationException("Выберите гостя.")
    if not room_id or int(room_id) < 1:
        raise ValidationException("Выберите номер.")
    if not date_in or not date_out:
        raise ValidationException("Укажите даты заезда и выезда.")

    guest_id = int(guest_id)
    room_id = int(room_id)

    # Проверим существование гостя и номера
    if not get_guest_by_id(guest_id):
        raise ValidationException("Гость с таким id не найден.")
    if not _get_room_from_roomfund(room_id):
        raise ValidationException("Номер с таким id не найден.")

    # Проверка дат
    try:
        d_in = datetime.strptime(date_in, "%Y-%m-%d")
        d_out = datetime.strptime(date_out, "%Y-%m-%d")
    except ValueError:
        raise ValidationException("Даты должны быть в формате ГГГГ-ММ-ДД.")

    if d_out <= d_in:
        raise ValidationException("Дата выезда должна быть позже даты заезда.")

    # Проверка через find_free_rooms — номер должен быть в списке свободных
    free_rooms = find_free_rooms(date_in, date_out)
    free_ids = [r["id"] for r in free_rooms]

    if room_id not in free_ids:
        room = _get_room_from_roomfund(room_id)
        logger.warning("BookingConflictException: room_id=%d, date_in=%s, date_out=%s", room_id, date_in, date_out)
        raise BookingConflictException(
            "Номер " + room["number"] + " уже занят на выбранные даты. "
            "Выберите другой номер или другие даты."
        )

    # Дополнительная проверка конфликтов (дублирует find_free_rooms,
    # но даёт более точное сообщение)
    conflict_id = _check_booking_conflict(room_id, date_in, date_out)
    if conflict_id:
        room = _get_room_from_roomfund(room_id)
        raise BookingConflictException(
            "Номер " + room["number"] + " уже занят на выбранные даты. "
            "Выберите другой номер или другие даты."
        )

    # Расчёт стоимости
    room = _get_room_from_roomfund(room_id)
    nights = calculate_nights(date_in, date_out)
    price_per_night = room["price_per_night"]
    total_amount = calculate_accommodation_total(nights, price_per_night)

    # Сохранение
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO bookings (guest_id, room_id, date_in, date_out, status, total_amount)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (guest_id, room_id, date_in, date_out, status, total_amount),
    )
    booking_id = cursor.lastrowid

    # Обновим статус номера
    cursor.execute("UPDATE rooms SET status = 'занят' WHERE id = ?", (room_id,))

    conn.commit()
    conn.close()
    return booking_id


def update_booking(booking_id, guest_id, room_id, date_in, date_out, status):
    """
    Обновить существующую бронь.

    При смене номера или дат — проверяет конфликты.
    При смене статуса — обновляет статус номера.

    Параметры:
        booking_id — id брони
        guest_id   — id гостя
        room_id    — id номера
        date_in    — дата заезда
        date_out   — дата выезда
        status     — новый статус

    Возвращает:
        None

    Исключения:
        ValidationException    — некорректные данные
        BookingConflictException — номер занят
    """
    existing = get_booking(booking_id)
    if not existing:
        raise ValidationException("Бронь с таким id не найдена.")

    # Валидация
    if not guest_id or int(guest_id) < 1:
        raise ValidationException("Выберите гостя.")
    if not room_id or int(room_id) < 1:
        raise ValidationException("Выберите номер.")
    if not date_in or not date_out:
        raise ValidationException("Укажите даты заезда и выезда.")
    if status not in ("создана", "подтверждена", "заезд", "выезд", "отменена"):
        raise ValidationException("Некорректный статус брони.")

    guest_id = int(guest_id)
    room_id = int(room_id)

    if not get_guest_by_id(guest_id):
        raise ValidationException("Гость с таким id не найден.")
    if not _get_room_from_roomfund(room_id):
        raise ValidationException("Номер с таким id не найден.")

    try:
        d_in = datetime.strptime(date_in, "%Y-%m-%d")
        d_out = datetime.strptime(date_out, "%Y-%m-%d")
    except ValueError:
        raise ValidationException("Даты должны быть в формате ГГГГ-ММ-ДД.")

    if d_out <= d_in:
        raise ValidationException("Дата выезда должна быть позже даты заезда.")

    # Проверка конфликтов (исключаем текущую бронь)
    conflict_id = _check_booking_conflict(
        room_id, date_in, date_out, exclude_booking_id=booking_id
    )
    if conflict_id:
        room = _get_room_from_roomfund(room_id)
        logger.warning("BookingConflictException (update): room_id=%d, date_in=%s, date_out=%s", room_id, date_in, date_out)
        raise BookingConflictException(
            "Номер " + room["number"] + " уже занят на выбранные даты."
        )

    nights = calculate_nights(date_in, date_out)
    room = _get_room_from_roomfund(room_id)
    total_amount = calculate_accommodation_total(nights, room["price_per_night"])

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """UPDATE bookings
           SET guest_id = ?, room_id = ?, date_in = ?, date_out = ?, status = ?, total_amount = ?
           WHERE id = ?""",
        (guest_id, room_id, date_in, date_out, status, total_amount, booking_id),
    )

    # Обновим статусы номеров
    old_room_id = existing["room_id"]
    if old_room_id != room_id:
        cursor.execute("UPDATE rooms SET status = 'свободен' WHERE id = ?", (old_room_id,))
        cursor.execute("UPDATE rooms SET status = 'занят' WHERE id = ?", (room_id,))

    conn.commit()
    conn.close()


def cancel_booking(booking_id):
    """
    Отменить бронь.
    Автоматически переводит номер в статус «свободен».

    Параметры:
        booking_id — id брони

    Возвращает:
        True — если бронь отменена
    """
    existing = get_booking(booking_id)
    if not existing:
        raise ValidationException("Бронь с таким id не найдена.")

    if existing["status"] == "отменена":
        raise ValidationException("Бронь уже отменена.")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE bookings SET status = 'отменена' WHERE id = ?",
        (booking_id,),
    )
    cursor.execute(
        "UPDATE rooms SET status = 'свободен' WHERE id = ?",
        (existing["room_id"],),
    )
    conn.commit()
    conn.close()
    return True


def change_status(booking_id, new_status):
    """
    Изменить статус брони (подтвердить, заезд, выезд, отменить).

    Параметры:
        booking_id — id брони
        new_status   — новый статус

    Возвращает:
        True — если статус изменён
    """
    existing = get_booking(booking_id)
    if not existing:
        raise ValidationException("Бронь с таким id не найдена.")

    if new_status not in ("создана", "подтверждена", "заезд", "выезд", "отменена"):
        raise ValidationException("Некорректный статус брони.")

    # Защита: отмена запрещена для статусов «заезд» и «выезд»
    if new_status == "отменена" and existing["status"] in ("заезд", "выезд"):
        raise ValidationException(
            "Нельзя отменить бронь со статусом «" + existing["status"] + "». "
            "Сначала оформите выезд."
        )

    conn = get_connection()
    cursor = conn.cursor()

    # Если отменяем — освобождаем номер
    if new_status == "отменена":
        cursor.execute(
            "UPDATE bookings SET status = 'отменена' WHERE id = ?",
            (booking_id,),
        )
        cursor.execute(
            "UPDATE rooms SET status = 'свободен' WHERE id = ?",
            (existing["room_id"],),
        )
    elif new_status == "выезд":
        # Точка интеграции: рассчитываем счёт через модуль billing
        try:
            invoice = calculate_invoice(booking_id)
            save_invoice_to_booking(booking_id, invoice["grand_total"])
        except ValidationException:
            pass  # Если расчёт не удался — всё равно меняем статус

        cursor.execute(
            "UPDATE bookings SET status = 'выезд' WHERE id = ?",
            (booking_id,),
        )
        cursor.execute(
            "UPDATE rooms SET status = 'на уборке' WHERE id = ?",
            (existing["room_id"],),
        )
    elif new_status == "заезд":
        cursor.execute(
            "UPDATE bookings SET status = 'заезд' WHERE id = ?",
            (booking_id,),
        )
        cursor.execute(
            "UPDATE rooms SET status = 'занят' WHERE id = ?",
            (existing["room_id"],),
        )
    else:
        cursor.execute(
            "UPDATE bookings SET status = ? WHERE id = ?",
            (new_status, booking_id),
        )

    conn.commit()
    conn.close()
    return True


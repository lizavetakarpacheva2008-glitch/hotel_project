"""
Модуль «Расчёт проживания и услуги».
Функции для расчёта счёта брони и управления дополнительными услугами.
"""

import sqlite3
from datetime import datetime
from database import get_connection
from exceptions import ValidationException
from bookings_logic import calculate_nights, calculate_accommodation_total


# ---------------------------------------------------------------
# Функции для услуг по броням
# ---------------------------------------------------------------

def get_booking_services(booking_id):
    """
    Вернуть список услуг, оказанных по конкретной брони.

    Каждая услуга — словарь с полями:
    id, service_name, price, quantity, total, date.

    Параметры:
        booking_id — id брони

    Возвращает:
        Список словарей с услугами.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT bs.id, s.name AS service_name, s.price,
                  bs.quantity, bs.quantity * s.price AS total,
                  bs.date
           FROM booking_services bs
           JOIN services s ON bs.service_id = s.id
           WHERE bs.booking_id = ?
           ORDER BY bs.date""",
        (booking_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def add_service_to_booking(booking_id, service_id, quantity):
    """
    Добавить услугу к брони.

    Параметры:
        booking_id — id брони
        service_id — id услуги
        quantity   — количество (целое положительное число)

    Возвращает:
        id созданной записи booking_services

    Исключения:
        ValidationException — некорректные данные
    """
    # Валидация
    if not booking_id or int(booking_id) < 1:
        raise ValidationException("Укажите бронь.")
    if not service_id or int(service_id) < 1:
        raise ValidationException("Выберите услугу.")

    booking_id = int(booking_id)
    service_id = int(service_id)

    # Проверим существование брони
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM bookings WHERE id = ?", (booking_id,))
    if not cursor.fetchone():
        conn.close()
        raise ValidationException("Бронь с таким id не найдена.")

    # Проверим существование услуги
    cursor.execute("SELECT id, name FROM services WHERE id = ?", (service_id,))
    service_row = cursor.fetchone()
    if not service_row:
        conn.close()
        raise ValidationException("Услуга с таким id не найдена.")

    # Валидация количества
    try:
        quantity = int(quantity)
    except (ValueError, TypeError):
        conn.close()
        raise ValidationException("Количество должно быть целым числом.")

    if quantity < 1:
        conn.close()
        raise ValidationException("Количество услуги должно быть больше нуля.")

    # Сохранение
    today = datetime.now().strftime("%Y-%m-%d")
    cursor.execute(
        """INSERT INTO booking_services (booking_id, service_id, quantity, date)
           VALUES (?, ?, ?, ?)""",
        (booking_id, service_id, quantity, today),
    )
    service_booking_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return service_booking_id


# ---------------------------------------------------------------
# Расчёт счёта
# ---------------------------------------------------------------

def calculate_invoice(booking_id):
    """
    Рассчитать итоговый счёт брони.

    Итоговая сумма = (количество ночей × тариф категории номера)
                    + сумма всех оказанных услуг (услуга × количество).

    Параметры:
        booking_id — id брони

    Возвращает:
        Словарь с полями:
        booking_id, guest_fio, room_number, category_name,
        date_in, date_out, nights, price_per_night,
        accommodation_total, services_total, grand_total,
        services — список оказанных услуг.

    Исключения:
        ValidationException — бронь не найдена
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Получим данные брони
    cursor.execute(
        """SELECT b.id, b.date_in, b.date_out, b.status,
                  g.fio AS guest_fio,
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

    if not row:
        conn.close()
        raise ValidationException("Бронь с таким id не найдена.")

    data = dict(row)

    # Расчёт ночей
    try:
        nights = calculate_nights(data["date_in"], data["date_out"])
    except ValueError:
        conn.close()
        raise ValidationException("Кол-во ночей должно быть больше нуля.")

    # Стоимость проживания
    price_per_night = data["price_per_night"]
    accommodation_total = calculate_accommodation_total(nights, price_per_night)

    # Стоимость услуг
    services = get_booking_services(booking_id)
    services_total = sum(s["total"] for s in services)

    # Итоговая сумма
    grand_total = accommodation_total + services_total

    conn.close()

    return {
        "booking_id": data["id"],
        "guest_fio": data["guest_fio"],
        "room_number": data["room_number"],
        "category_name": data["category_name"],
        "date_in": data["date_in"],
        "date_out": data["date_out"],
        "nights": nights,
        "price_per_night": price_per_night,
        "accommodation_total": accommodation_total,
        "services_total": services_total,
        "grand_total": grand_total,
        "services": services,
    }


def save_invoice_to_booking(booking_id, grand_total):
    """
    Сохранить рассчитанную итоговую сумму в поле total_amount брони.

    Вызывается при смене статуса на «выезд».

    Параметры:
        booking_id   — id брони
        grand_total  — итоговая сумма
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE bookings SET total_amount = ? WHERE id = ?",
        (grand_total, booking_id),
    )
    conn.commit()
    conn.close()


def get_checkin_bookings():
    """
    Вернуть список броней со статусами «заезд» и «выезд»,
    которые ожидают расчёта.

    Возвращает:
        Список словарей с полями: id, guest_fio, room_number,
        date_in, date_out, status, total_amount.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """SELECT b.id, g.fio AS guest_fio, r.number AS room_number,
                  b.date_in, b.date_out, b.status, b.total_amount
           FROM bookings b
           JOIN guests g ON b.guest_id = g.id
           JOIN rooms r ON b.room_id = r.id
           WHERE b.status IN ('заезд', 'выезд')
           ORDER BY b.date_in DESC"""
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_all_services():
    """Вернуть список всех доступных услуг."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, price FROM services ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

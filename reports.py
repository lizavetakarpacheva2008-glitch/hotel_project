"""
Модуль «Отчётность».
Функции для формирования отчётов по работе гостиницы.
Читает данные напрямую из базы — третья точка интеграции
(бронирование и расчёт пишут данные, отчётность их читает).
"""

import sqlite3
from datetime import datetime, timedelta
from database import get_connection
from bookings_logic import calculate_occupancy_rate, calculate_occupancy_for_period, calculate_revenue


# ---------------------------------------------------------------
# Отчёт «Загрузка гостиницы»
# ---------------------------------------------------------------

def get_occupancy_report(date_from, date_to):
    """
    Рассчитать загрузку гостиницы за указанный период.

    Для каждого дня периода вычисляется процент занятых номеров:
        (кол-во занятых номеров / общее кол-во номеров) * 100

    Номер считается занятым, если на эту дату есть активная бронь
    (статус != 'отменена'), пересекающаяся с этой датой.

    Параметры:
        date_from — начальная дата периода (YYYY-MM-DD)
        date_to   — конечная дата периода (YYYY-MM-DD)

    Возвращает:
        Словарь с полями:
        date_from, date_to, total_days, total_rooms,
        daily — список словарей {date, occupied, free, percent},
        avg_occupancy — средняя загрузка за период в процентах.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Общее количество номеров
    cursor.execute("SELECT COUNT(*) as cnt FROM rooms")
    total_rooms = cursor.fetchone()["cnt"]

    if total_rooms == 0:
        conn.close()
        return {
            "date_from": date_from,
            "date_to": date_to,
            "total_days": 0,
            "total_rooms": 0,
            "daily": [],
            "avg_occupancy": 0.0,
        }

    # Генерируем список дат периода
    d_start = datetime.strptime(date_from, "%Y-%m-%d")
    d_end = datetime.strptime(date_to, "%Y-%m-%d")
    days = []
    current = d_start
    while current <= d_end:
        days.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)

    # Для каждого дня считаем занятые номера
    daily = []
    total_percent = 0.0

    for day in days:
        # Считаем номера, у которых есть активная бронь на эту дату
        cursor.execute(
            """SELECT COUNT(DISTINCT room_id) as cnt
               FROM bookings
               WHERE status != 'отменена'
                 AND date_in <= ?
                 AND date_out >= ?""",
            (day, day),
        )
        occupied = cursor.fetchone()["cnt"]
        free = total_rooms - occupied
        percent = calculate_occupancy_rate(occupied, total_rooms)
        total_percent += percent

        daily.append({
            "date": day,
            "occupied": occupied,
            "free": free,
            "percent": percent,
        })

    avg_occupancy = calculate_occupancy_for_period(daily) if daily else 0.0

    conn.close()

    return {
        "date_from": date_from,
        "date_to": date_to,
        "total_days": len(days),
        "total_rooms": total_rooms,
        "daily": daily,
        "avg_occupancy": avg_occupancy,
    }


# ---------------------------------------------------------------
# Отчёт «Выручка за период»
# ---------------------------------------------------------------

def get_revenue_report(date_from, date_to):
    """
    Рассчитать выручку за указанный период.

    Выручка = сумма total_amount по броням со статусом «выезд»,
    у которых дата выезда попадает в указанный период.

    Параметры:
        date_from — начальная дата периода (YYYY-MM-DD)
        date_to   — конечная дата периода (YYYY-MM-DD)

    Возвращает:
        Словарь с полями:
        date_from, date_to, total_revenue, booking_count,
        bookings — список броней с деталями.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """SELECT b.id, g.fio AS guest_fio, r.number AS room_number,
                  c.name AS category_name, b.date_in, b.date_out,
                  b.status, b.total_amount
           FROM bookings b
           JOIN guests g ON b.guest_id = g.id
           JOIN rooms r ON b.room_id = r.id
           JOIN categories c ON r.category_id = c.id
           WHERE b.status = 'выезд'
             AND b.date_out >= ?
             AND b.date_out <= ?
           ORDER BY b.date_out DESC""",
        (date_from, date_to),
    )
    rows = cursor.fetchall()
    conn.close()

    all_bookings = [dict(row) for row in rows]
    result = calculate_revenue(all_bookings, date_from, date_to)

    return {
        "date_from": date_from,
        "date_to": date_to,
        "total_revenue": result["total_revenue"],
        "booking_count": result["booking_count"],
        "bookings": result["bookings"],
    }


# ---------------------------------------------------------------
# Отчёт «Текущие бронирования»
# ---------------------------------------------------------------

def get_current_bookings():
    """
    Вернуть список активных броней.

    Активные = статусы: «создана», «подтверждена», «заезд».

    Возвращает:
        Список словарей с полями:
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
           WHERE b.status IN ('создана', 'подтверждена', 'заезд')
           ORDER BY b.date_in"""
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

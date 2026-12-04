"""
Модуль бизнес-логики гостиничной системы «Grand Peter».

Содержит чистые функции для расчётов и проверок,
не зависящие от базы данных. Маршруты и модули доступа
к данным вызывают эти функции для выполнения бизнес-правил.
"""

from datetime import datetime


# ---------------------------------------------------------------
# Проверка пересечения интервалов дат
# ---------------------------------------------------------------

def dates_overlap(date_in1, date_out1, date_in2, date_out2):
    """
    Проверить, пересекаются ли два интервала дат.

    Правило стыковки: если date_out1 == date_in2 (выезд утром,
    заезд вечером в один день) — интервалы НЕ пересекаются.

    Параметры:
        date_in1, date_out1  — первый интервал (строки YYYY-MM-DD)
        date_in2, date_out2  — второй интервал (строки YYYY-MM-DD)

    Возвращает:
        True — если интервалы пересекаются (конфликт)
        False — если нет пересечения (включая стыковку)
    """
    return date_in1 < date_out2 and date_out1 > date_in2


def has_conflict(new_date_in, new_date_out, existing_bookings):
    """
    Проверить, есть ли конфликт новой брони с существующими.

    Параметры:
        new_date_in        — дата заезда новой брони (YYYY-MM-DD)
        new_date_out       — дата выезда новой брони (YYYY-MM-DD)
        existing_bookings  — список словарей с полями
                             date_in, date_out (и опционально id)

    Возвращает:
        True — если хотя бы одна существующая бронь конфликтует
        False — если конфликтов нет
    """
    for booking in existing_bookings:
        if dates_overlap(
            new_date_in, new_date_out,
            booking["date_in"], booking["date_out"]
        ):
            return True
    return False


# ---------------------------------------------------------------
# Расчёт количества ночей
# ---------------------------------------------------------------

def calculate_nights(date_in, date_out):
    """
    Рассчитать количество ночей между датами.

    Параметры:
        date_in  — дата заезда (строка YYYY-MM-DD)
        date_out — дата выезда (строка YYYY-MM-DD)

    Возвращает:
        int — количество ночей

    Исключения:
        ValueError — некорректный формат дат или date_out <= date_in
    """
    try:
        d_in = datetime.strptime(date_in, "%Y-%m-%d")
        d_out = datetime.strptime(date_out, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Даты должны быть в формате ГГГГ-ММ-ДД.")

    nights = (d_out - d_in).days

    if nights <= 0:
        raise ValueError("Дата выезда должна быть позже даты заезда.")

    return nights


# ---------------------------------------------------------------
# Расчёт стоимости проживания
# ---------------------------------------------------------------

def calculate_accommodation_total(nights, price_per_night):
    """
    Рассчитать стоимость проживания.

    Параметры:
        nights          — количество ночей (int)
        price_per_night — тариф за сутки (int или float)

    Возвращает:
        float — итоговая стоимость проживания
    """
    return nights * price_per_night


def calculate_booking_total(date_in, date_out, price_per_night):
    """
    Рассчитать итоговую сумму за бронирование (проживание без услуг).

    Параметры:
        date_in         — дата заезда (YYYY-MM-DD)
        date_out        — дата выезда (YYYY-MM-DD)
        price_per_night — тариф за сутки

    Возвращает:
        Словарь с полями nights, price_per_night, total_amount.

    Исключения:
        ValueError — некорректные данные
    """
    nights = calculate_nights(date_in, date_out)
    total = calculate_accommodation_total(nights, price_per_night)
    return {
        "nights": nights,
        "price_per_night": price_per_night,
        "total_amount": total,
    }


# ---------------------------------------------------------------
# Расчёт загрузки гостиницы
# ---------------------------------------------------------------

def calculate_occupancy_rate(occupied_rooms, total_rooms):
    """
    Рассчитать процент загрузки гостиницы.

    Параметры:
        occupied_rooms — количество занятых номеров (int)
        total_rooms    — общее количество номеров (int)

    Возвращает:
        float — процент загрузки (округлён до 1 знака),
                0.0 если total_rooms == 0
    """
    if total_rooms == 0:
        return 0.0
    return round((occupied_rooms / total_rooms) * 100, 1)


def calculate_occupancy_for_period(daily_occupancy_data):
    """
    Рассчитать среднюю загрузку за период на основе данных по дням.

    Параметры:
        daily_occupancy_data — список словарей {date, occupied, free, percent}

    Возвращает:
        float — средняя загрузка за период
    """
    if not daily_occupancy_data:
        return 0.0
    total_percent = sum(d["percent"] for d in daily_occupancy_data)
    return round(total_percent / len(daily_occupancy_data), 1)


# ---------------------------------------------------------------
# Расчёт выручки
# ---------------------------------------------------------------

def calculate_revenue(bookings, date_from, date_to):
    """
    Рассчитать выручку за период.

    Учитываются только брони со статусом «выезд», у которых
    date_out попадает в указанный период [date_from, date_to].

    Параметры:
        bookings     — список словарей броней с полями
                       status, date_out, total_amount
        date_from    — начальная дата периода (YYYY-MM-DD)
        date_to      — конечная дата периода (YYYY-MM-DD)

    Возвращает:
        Словарь с полями total_revenue, booking_count, bookings.
    """
    revenue_bookings = []
    for b in bookings:
        if (b["status"] == "выезд"
                and date_from <= b["date_out"] <= date_to):
            revenue_bookings.append(b)

    total_revenue = sum(b["total_amount"] for b in revenue_bookings)

    return {
        "total_revenue": total_revenue,
        "booking_count": len(revenue_bookings),
        "bookings": revenue_bookings,
    }


# ---------------------------------------------------------------
# Проверка досрочного выезда
# ---------------------------------------------------------------

def is_early_checkout(date_out, today=None):
    """
    Проверить, является ли выезд досрочным.

    Параметры:
        date_out — дата выезда брони (строка YYYY-MM-DD)
        today    — текущая дата (строка YYYY-MM-DD), по умолчанию сегодня

    Возвращает:
        True — если today < date_out (выезд досрочный, требуется подтверждение)
        False — если today >= date_out (выезд в срок или с опозданием)
    """
    if today is None:
        from datetime import datetime
        today = datetime.now().strftime("%Y-%m-%d")
    return today < date_out

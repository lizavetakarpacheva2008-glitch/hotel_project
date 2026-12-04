"""
Юнит-тесты бизнес-логики «Grand Peter».

Проверяют функции из bookings_logic.py:
- dates_overlap / has_conflict
- calculate_nights
- calculate_accommodation_total / calculate_booking_total
- calculate_occupancy_rate / calculate_occupancy_for_period
- calculate_revenue
"""

import pytest
from bookings_logic import (
    dates_overlap,
    has_conflict,
    calculate_nights,
    calculate_accommodation_total,
    calculate_booking_total,
    calculate_occupancy_rate,
    calculate_occupancy_for_period,
    calculate_revenue,
    is_early_checkout,
)


# 1. Проверка пересечения интервалов дат

class TestDatesOverlap:
    """Тесты функции dates_overlap."""

    def test_new_inside_existing(self):
        """Новый интервал полностью внутри существующего — конфликт."""
        assert dates_overlap(
            "2026-01-10", "2026-01-20",
            "2026-01-01", "2026-01-31"
        ) is True

    def test_partial_overlap_left(self):
        """Частичное пересечение: новый начинается раньше и заканчивается внутри."""
        assert dates_overlap(
            "2026-01-10", "2026-01-20",
            "2026-01-15", "2026-01-31"
        ) is True

    def test_partial_overlap_right(self):
        """Частичное пересечение: новый начинается внутри и заканчивается позже."""
        assert dates_overlap(
            "2026-01-10", "2026-01-20",
            "2026-01-01", "2026-01-15"
        ) is True

    def test_full_match(self):
        """Полное совпадение интервалов — конфликт."""
        assert dates_overlap(
            "2026-01-10", "2026-01-20",
            "2026-01-10", "2026-01-20"
        ) is True

    def test_stayover_checkout_equals_checkin(self):
        """Стыковка: date_out новой == date_in существующей — НЕТ конфликта."""
        # Новый: 10-15, существующий: 15-20 (выезд утром, заезд вечером)
        assert dates_overlap(
            "2026-01-10", "2026-01-15",
            "2026-01-15", "2026-01-20"
        ) is False

    def test_stayover_reverse(self):
        """Стыковка в обратную: date_in новой == date_out существующей."""
        assert dates_overlap(
            "2026-01-15", "2026-01-20",
            "2026-01-10", "2026-01-15"
        ) is False

    def test_completely_separate_before(self):
        """Новый интервал полностью перед существующим — НЕТ конфликта."""
        assert dates_overlap(
            "2026-01-01", "2026-01-05",
            "2026-01-10", "2026-01-20"
        ) is False

    def test_completely_separate_after(self):
        """Новый интервал полностью после существующего — НЕТ конфликта."""
        assert dates_overlap(
            "2026-01-25", "2026-01-30",
            "2026-01-10", "2026-01-20"
        ) is False



# 2. Проверка has_conflict (список существующих броней)

class TestHasConflict:
    """Тесты функции has_conflict."""

    def test_empty_list(self):
        """Пустой список — нет конфликта."""
        assert has_conflict("2026-01-10", "2026-01-15", []) is False

    def test_conflict_found(self):
        """Одна существующая бронь пересекается — конфликт."""
        existing = [{"date_in": "2026-01-08", "date_out": "2026-01-12"}]
        assert has_conflict("2026-01-10", "2026-01-15", existing) is True

    def test_no_conflict_all_separate(self):
        """Несколько существующих броней, ни одна не пересекается."""
        existing = [
            {"date_in": "2026-01-01", "date_out": "2026-01-05"},
            {"date_in": "2026-01-20", "date_out": "2026-01-25"},
        ]
        assert has_conflict("2026-01-10", "2026-01-15", existing) is False

    def test_stayover_in_list(self):
        """Стыковка в списке броней — нет конфликта."""
        existing = [
            {"date_in": "2026-01-01", "date_out": "2026-01-10"},
        ]
        assert has_conflict("2026-01-10", "2026-01-15", existing) is False

    def test_conflict_with_one_of_many(self):
        """Из нескольких броней одна пересекается — конфликт."""
        existing = [
            {"date_in": "2026-01-01", "date_out": "2026-01-05"},
            {"date_in": "2026-01-08", "date_out": "2026-01-12"},
            {"date_in": "2026-01-20", "date_out": "2026-01-25"},
        ]
        assert has_conflict("2026-01-10", "2026-01-15", existing) is True


# 3. Расчёт количества ночей

class TestCalculateNights:
    """Тесты функции calculate_nights."""

    def test_regular_three_nights(self):
        """Обычный период: 3 ночи."""
        assert calculate_nights("2026-01-10", "2026-01-13") == 3

    def test_one_night(self):
        """Одна ночь."""
        assert calculate_nights("2026-01-10", "2026-01-11") == 1

    def test_same_day_rejected(self):
        """Заезд == выезд — ValueError (0 ночей)."""
        with pytest.raises(ValueError, match="позже"):
            calculate_nights("2026-01-10", "2026-01-10")

    def test_out_before_in_rejected(self):
        """Дата выезда раньше заезда — ValueError."""
        with pytest.raises(ValueError, match="позже"):
            calculate_nights("2026-01-15", "2026-01-10")

    def test_cross_month(self):
        """Период через границу месяца: 31.01 — 02.02 = 2 ночи."""
        assert calculate_nights("2026-01-31", "2026-02-02") == 2

    def test_cross_year(self):
        """Период через границу года: 30.12 — 02.01 = 3 ночи."""
        assert calculate_nights("2026-12-30", "2027-01-02") == 3

    def test_invalid_format(self):
        """Некорректный формат даты — ValueError."""
        with pytest.raises(ValueError):
            calculate_nights("10-01-2026", "15-01-2026")


# 4. Расчёт стоимости проживания

class TestCalculateAccommodation:
    """Тесты calculate_accommodation_total и calculate_booking_total."""

    def test_basic_4000_x_2(self):
        """Тариф 4000 x 2 ночи = 8000."""
        assert calculate_accommodation_total(2, 4000.0) == 8000.0

    def test_zero_nights(self):
        """Нуль ночей — ноль стоимости."""
        assert calculate_accommodation_total(0, 4000.0) == 0.0

    def test_booking_total_full(self):
        """Полный расчёт: 4000 x 3 = 12000."""
        result = calculate_booking_total("2026-01-10", "2026-01-13", 4000.0)
        assert result["nights"] == 3
        assert result["price_per_night"] == 4000.0
        assert result["total_amount"] == 12000.0

    def test_different_rates(self):
        """Разный тариф: 7000 x 4 = 28000."""
        result = calculate_booking_total("2026-03-01", "2026-03-05", 7000.0)
        assert result["nights"] == 4
        assert result["total_amount"] == 28000.0


# 5. Расчёт загрузки гостиницы

class TestCalculateOccupancy:
    """Тесты расчёта загрузки."""

    def test_full_occupancy(self):
        """Все номера заняты — 100%."""
        assert calculate_occupancy_rate(10, 10) == 100.0

    def test_half_occupancy(self):
        """Половина номеров занята — 50%."""
        assert calculate_occupancy_rate(5, 10) == 50.0

    def test_zero_rooms(self):
        """Нет номеров — 0%."""
        assert calculate_occupancy_rate(0, 0) == 0.0

    def test_partial_occupancy(self):
        """3 из 8 номеров — 37.5%."""
        assert calculate_occupancy_rate(3, 8) == 37.5

    def test_empty_period(self):
        """Пустой список дней — 0%."""
        assert calculate_occupancy_for_period([]) == 0.0

    def test_average_known_values(self):
        """Среднее по дням: [100, 50, 0] = 50.0."""
        data = [
            {"date": "2026-01-01", "occupied": 10, "free": 0, "percent": 100.0},
            {"date": "2026-01-02", "occupied": 5, "free": 5, "percent": 50.0},
            {"date": "2026-01-03", "occupied": 0, "free": 10, "percent": 0.0},
        ]
        assert calculate_occupancy_for_period(data) == 50.0

    def test_period_from_db(self, test_db):
        """
        Загрузка по тестовой БД: 8 номеров.
        Период 2026-01-10 — 2026-01-12.
        Бронь 1: room 201, 10-15 (создана) -> 3 дня занято.
        Занято: 1 номер (201) из 8 = 12.5% каждый день.
        """
        from datetime import datetime, timedelta

        conn = test_db
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) as cnt FROM rooms")
        total_rooms = cursor.fetchone()["cnt"]
        assert total_rooms == 8

        daily = []
        for day_num in range(3):
            day = (
                datetime(2026, 1, 10) + timedelta(days=day_num)
            ).strftime("%Y-%m-%d")
            cursor.execute(
                """SELECT COUNT(DISTINCT room_id) as cnt
                   FROM bookings
                   WHERE status != 'отменена'
                     AND date_in <= ?
                     AND date_out >= ?""",
                (day, day),
            )
            occupied = cursor.fetchone()["cnt"]
            percent = calculate_occupancy_rate(occupied, total_rooms)
            daily.append({
                "date": day,
                "occupied": occupied,
                "free": total_rooms - occupied,
                "percent": percent,
            })

        avg = calculate_occupancy_for_period(daily)
        assert avg == 12.5


# 6. Расчёт выручки

class TestCalculateRevenue:
    """Тесты функции calculate_revenue."""

    def test_only_checkout_status(self, sample_bookings):
        """Только статус 'выезд' считается."""
        result = calculate_revenue(sample_bookings, "2026-01-01", "2026-12-31")
        assert result["total_revenue"] == 40000.0  # 12000 + 28000
        assert result["booking_count"] == 2

    def test_excludes_created(self, sample_bookings):
        """Статус 'создана' не считается."""
        result = calculate_revenue(sample_bookings, "2026-01-01", "2026-12-31")
        for b in result["bookings"]:
            assert b["status"] != "создана"

    def test_excludes_confirmed(self, sample_bookings):
        """Статус 'подтверждена' не считается."""
        result = calculate_revenue(sample_bookings, "2026-01-01", "2026-12-31")
        for b in result["bookings"]:
            assert b["status"] != "подтверждена"

    def test_outside_period(self, sample_bookings):
        """Бронь за границей периода не считается."""
        result = calculate_revenue(sample_bookings, "2026-01-01", "2026-01-31")
        # booking_3 (date_out=2026-02-05) вне периода
        assert result["total_revenue"] == 12000.0  # только booking_2
        assert result["booking_count"] == 1

    def test_empty_bookings(self):
        """Пустой список — 0 выручки."""
        result = calculate_revenue([], "2026-01-01", "2026-12-31")
        assert result["total_revenue"] == 0
        assert result["booking_count"] == 0

    def test_no_checkouts_in_period(self, sample_bookings):
        """Период без броней со статусом 'выезд'."""
        result = calculate_revenue(sample_bookings, "2026-03-01", "2026-03-31")
        assert result["total_revenue"] == 0
        assert result["booking_count"] == 0


# 7. Проверка досрочного выезда

class TestEarlyCheckout:
    """Тесты функции is_early_checkout."""

    def test_early_checkout_allowed(self):
        """Досрочный выезд: today < date_out — требуется подтверждение."""
        assert is_early_checkout("2026-12-10", today="2026-12-04") is True

    def test_on_checkout_day(self):
        """Выезд в день выезда: today == date_out — без предупреждения."""
        assert is_early_checkout("2026-12-10", today="2026-12-10") is False

    def test_late_checkout(self):
        """Поздний выезд: today > date_out — без предупреждения."""
        assert is_early_checkout("2026-12-10", today="2026-12-15") is False

    def test_default_today(self):
        """Без указания today — используется текущая дата."""
        # Просто проверяем, что функция не выбрасывает исключение
        result = is_early_checkout("2026-12-10")
        assert isinstance(result, bool)


# 8. Интеграционные тесты: пересчёт счёта без смены статуса

class TestInvoiceUpdateNoStatusChange:
    """Тесты обновления суммы брони без смены статуса."""

    def test_invoice_calculation_correct(self):
        """
        Пересчёт счёта возвращает корректную сумму.
        Проверяем чистую логику расчёта без БД.
        """
        from bookings_logic import calculate_nights, calculate_accommodation_total

        # 5 ночей: 10-15 января
        nights = calculate_nights("2026-01-10", "2026-01-15")
        assert nights == 5

        # Тариф 4000 * 5 = 20000
        total = calculate_accommodation_total(nights, 4000.0)
        assert total == 20000.0

    def test_invoice_update_preserves_status(self, test_db):
        """
        После пересчёта счёта статус брони должен остаться прежним.
        Проверяем, что calculate_invoice не меняет статус.
        """
        from billing import calculate_invoice

        conn = test_db
        cursor = conn.cursor()

        # Получаем booking_id=1 (статус "создана")
        cursor.execute("SELECT id, status FROM bookings WHERE id = 1")
        row = cursor.fetchone()
        booking_id = row["id"]
        original_status = row["status"]

        # Пересчитываем счёт (не должен менять статус)
        invoice = calculate_invoice(booking_id)

        # Проверяем, что статус не изменился
        cursor.execute("SELECT status FROM bookings WHERE id = ?", (booking_id,))
        updated = cursor.fetchone()
        assert updated["status"] == original_status
        assert invoice["booking_id"] == booking_id

    def test_early_checkout_warning_logic(self, test_db):
        """
        Проверка логики досрочного выезда:
        - booking_1: date_out=2026-01-15, today=2026-12-04 -> НЕ досрочный (today > date_out)
        """
        from bookings_logic import is_early_checkout

        # Booking_1: date_out = "2026-01-15"
        # При today = "2026-12-04" (текущая дата) -> today > date_out -> НЕ досрочный
        assert is_early_checkout("2026-01-15", today="2026-12-04") is False

        # При today = "2026-01-10" -> today < date_out -> досрочный
        assert is_early_checkout("2026-01-15", today="2026-01-10") is True

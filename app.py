"""
Точка входа Flask-приложения «Grand Peter».
"""

from flask import Flask, render_template, request, redirect, url_for, flash
from database import init_db
from roomfund import (
    get_all_rooms,
    get_all_categories,
    get_room_by_id,
    add_room,
    update_room,
    delete_room,
    add_category,
    update_category,
    find_free_rooms,
)
from booking import (
    get_all_bookings,
    get_booking,
    add_booking,
    update_booking,
    cancel_booking,
    change_status,
    get_all_guests,
)
from billing import (
    calculate_invoice,
    add_service_to_booking,
    get_booking_services,
    save_invoice_to_booking,
    get_checkin_bookings,
    get_all_services,
)
from exceptions import ValidationException, BookingConflictException
from reports import get_occupancy_report, get_revenue_report, get_current_bookings
from datetime import datetime, timedelta
from debug_logger import logger

app = Flask(__name__)
app.secret_key = "hotel_secret_key_2026"


# Фильтр для форматирования чисел с разделителем тысяч
@app.template_filter("format_thousands")
def format_thousands(value):
    """Форматирует число с разделителем тысяч (пробелы)."""
    return "{:,}".format(int(value)).replace(",", "\u00a0")


# Фильтр для форматирования даты в ДД.ММ.ГГГГ
@app.template_filter("format_date")
def format_date(date_str):
    """Форматирует дату из ГГГГ-ММ-ДД в ДД.ММ.ГГГГ."""
    parts = date_str.split("-")
    if len(parts) == 3:
        return parts[2] + "." + parts[1] + "." + parts[0]
    return date_str


# Инициализация базы данных при запуске приложения
init_db()


logger.info("Приложение Grand Peter запущено")


@app.before_request
def log_request():
    """Логирование входящих запросов."""
    logger.info("Запрос: %s %s", request.method, request.path)


@app.route("/")
def index():
    """Главная страница с карточками модулей и инфо-панелью."""
    # Счётчики из базы данных
    all_rooms = get_all_rooms()
    total_rooms = len(all_rooms)

    all_bookings = get_all_bookings()
    active_bookings = [b for b in all_bookings if b["status"] in ("создана", "подтверждена", "заезд")]
    active_count = len(active_bookings)

    checkin_bookings = get_checkin_bookings()
    pending_billing = len(checkin_bookings)

    # Загрузка на сегодня
    today = datetime.now().strftime("%Y-%m-%d")
    try:
        occ_report = get_occupancy_report(today, today)
        today_occupancy = occ_report["avg_occupancy"]
    except Exception:
        today_occupancy = 0.0

    # Ближайший заезд (среди активных броней)
    upcoming_checkin = None
    for b in active_bookings:
        if b["status"] != "заезд" and b["date_in"] >= today:
            upcoming_checkin = b
            break

    return render_template(
        "index.html",
        total_rooms=total_rooms,
        active_bookings=active_count,
        pending_billing=pending_billing,
        today_occupancy=today_occupancy,
        upcoming_checkin=upcoming_checkin,
    )


@app.route("/roomfund")
def roomfund():
    """Перенаправление на список номеров."""
    return redirect(url_for("rooms"))


@app.route("/rooms")
def rooms():
    """Список всех номеров с фильтрацией."""
    status_filter = request.args.get("status", "")
    category_filter = request.args.get("category", "")

    all_rooms = get_all_rooms()
    all_categories = get_all_categories()

    # Применяем фильтры
    if status_filter:
        all_rooms = [r for r in all_rooms if r["status"] == status_filter]
    if category_filter:
        all_rooms = [r for r in all_rooms if r["category_name"] == category_filter]

    return render_template(
        "rooms.html",
        rooms=all_rooms,
        categories=all_categories,
        status_filter=status_filter,
        category_filter=category_filter,
    )


@app.route("/rooms/add", methods=["GET", "POST"])
def rooms_add():
    """Форма добавления номера."""
    categories = get_all_categories()
    error = None

    if request.method == "POST":
        try:
            number = request.form.get("number", "").strip()
            category_id = int(request.form.get("category_id", 0))
            floor = int(request.form.get("floor", 0))
            status = request.form.get("status", "свободен")
            add_room(number, category_id, floor, status)
            return redirect(url_for("rooms"))
        except ValidationException as e:
            error = str(e)

    return render_template("rooms_add.html", categories=categories, error=error)


@app.route("/rooms/edit/<int:room_id>", methods=["GET", "POST"])
def rooms_edit(room_id):
    """Форма редактирования номера."""
    room = get_room_by_id(room_id)
    if not room:
        return redirect(url_for("rooms"))

    categories = get_all_categories()
    error = None

    if request.method == "POST":
        try:
            number = request.form.get("number", "").strip()
            category_id = int(request.form.get("category_id", 0))
            floor = int(request.form.get("floor", 0))
            status = request.form.get("status", "свободен")
            update_room(room_id, number, category_id, floor, status)
            return redirect(url_for("rooms"))
        except ValidationException as e:
            error = str(e)

    return render_template(
        "rooms_edit.html", room=room, categories=categories, error=error
    )


@app.route("/rooms/delete/<int:room_id>", methods=["POST"])
def rooms_delete(room_id):
    """Удаление номера."""
    try:
        delete_room(room_id)
    except ValidationException as e:
        error = str(e)
    return redirect(url_for("rooms"))


# ---------------------------------------------------------------
# Категории
# ---------------------------------------------------------------

@app.route("/categories")
def categories():
    """Список категорий номеров."""
    all_categories = get_all_categories()
    return render_template("categories.html", categories=all_categories)


@app.route("/categories/add", methods=["GET", "POST"])
def categories_add():
    """Форма добавления категории."""
    error = None

    if request.method == "POST":
        try:
            name = request.form.get("name", "").strip()
            price_per_night = float(request.form.get("price_per_night", 0))
            capacity = int(request.form.get("capacity", 0))
            add_category(name, price_per_night, capacity)
            return redirect(url_for("categories"))
        except ValidationException as e:
            error = str(e)

    return render_template("categories_add.html", error=error)


@app.route("/categories/edit/<int:category_id>", methods=["GET", "POST"])
def categories_edit(category_id):
    """Форма редактирования категории."""
    category = get_category_by_id(category_id)
    if not category:
        return redirect(url_for("categories"))

    error = None

    if request.method == "POST":
        try:
            name = request.form.get("name", "").strip()
            price_per_night = float(request.form.get("price_per_night", 0))
            capacity = int(request.form.get("capacity", 0))
            update_category(category_id, name, price_per_night, capacity)
            return redirect(url_for("categories"))
        except ValidationException as e:
            error = str(e)

    return render_template(
        "categories_edit.html", category=category, error=error
    )


# ---------------------------------------------------------------
# Поиск свободных номеров
# ---------------------------------------------------------------

@app.route("/free-rooms")
def free_rooms():
    """Поиск свободных номеров на указанные даты."""
    date_in = request.args.get("date_in", "")
    date_out = request.args.get("date_out", "")
    found_rooms = []

    if date_in and date_out:
        try:
            found_rooms = find_free_rooms(date_in, date_out)
        except ValidationException as e:
            found_rooms = []

    return render_template(
        "free_rooms.html",
        found_rooms=found_rooms,
        date_in=date_in,
        date_out=date_out,
    )


@app.route("/booking")
def booking():
    """Перенаправление на список броней."""
    return redirect(url_for("bookings"))


@app.route("/bookings")
def bookings():
    """Список всех броней."""
    status_filter = request.args.get("status", "")
    all_bookings = get_all_bookings()

    if status_filter:
        all_bookings = [b for b in all_bookings if b["status"] == status_filter]

    # Сортировка по дате заезда по возрастанию
    all_bookings.sort(key=lambda b: b["date_in"])

    return render_template(
        "bookings.html",
        bookings=all_bookings,
        status_filter=status_filter,
    )


@app.route("/bookings/add", methods=["GET", "POST"])
def bookings_add():
    """Двухшаговая форма создания брони.
    Шаг 1: выбор дат и кнопка «Найти номер».
    Шаг 2: выбор номера из свободных и данные гостя.
    """
    guests = get_all_guests()
    error = None
    success = None
    free_rooms = []
    date_in = ""
    date_out = ""
    step = 1  # 1 = выбор дат, 2 = выбор номера и гостя

    if request.method == "POST":
        date_in = request.form.get("date_in", "")
        date_out = request.form.get("date_out", "")
        guest_id = request.form.get("guest_id", "")
        room_id = request.form.get("room_id", "")

        # Если есть room_id — финальное создание брони (Шаг 2 → завершение)
        if room_id and guest_id and date_in and date_out:
            try:
                booking_id = add_booking(guest_id, room_id, date_in, date_out, "создана")
                return redirect(url_for("bookings"))
            except ValidationException as e:
                error = str(e)
            except BookingConflictException as e:
                error = str(e)
        # Иначе — поиск свободных номеров (Шаг 1 → Шаг 2)
        elif date_in and date_out:
            # Валидация дат
            try:
                d_in = datetime.strptime(date_in, "%Y-%m-%d")
                d_out = datetime.strptime(date_out, "%Y-%m-%d")
                if d_out <= d_in:
                    error = "Дата выезда должна быть позже даты заезда."
                else:
                    free_rooms = find_free_rooms(date_in, date_out)
                    step = 2
            except ValueError:
                error = "Укажите даты в формате ГГГГ-ММ-ДД."

    return render_template(
        "bookings_add.html",
        guests=guests,
        free_rooms=free_rooms,
        date_in=date_in,
        date_out=date_out,
        error=error,
        success=success,
        step=step,
    )


@app.route("/bookings/edit/<int:booking_id>", methods=["GET", "POST"])
def bookings_edit(booking_id):
    """Форма редактирования брони."""
    booking = get_booking(booking_id)
    if not booking:
        return redirect(url_for("bookings"))

    guests = get_all_guests()
    rooms = get_all_rooms()
    error = None

    if request.method == "POST":
        try:
            guest_id = request.form.get("guest_id", "")
            room_id = request.form.get("room_id", "")
            date_in = request.form.get("date_in", "")
            date_out = request.form.get("date_out", "")
            status = request.form.get("status", "создана")
            update_booking(booking_id, guest_id, room_id, date_in, date_out, status)
            return redirect(url_for("bookings"))
        except ValidationException as e:
            error = str(e)
        except BookingConflictException as e:
            error = str(e)

    return render_template(
        "bookings_edit.html",
        booking=booking,
        guests=guests,
        rooms=rooms,
        error=error,
    )


@app.route("/bookings/cancel/<int:booking_id>")
def bookings_cancel(booking_id):
    """Отмена брони."""
    try:
        cancel_booking(booking_id)
    except ValidationException as e:
        error = str(e)
    return redirect(url_for("bookings"))


@app.route("/bookings/status/<int:booking_id>/<string:new_status>")
def bookings_change_status(booking_id, new_status):
    """Изменение статуса брони."""
    try:
        change_status(booking_id, new_status)
    except ValidationException as e:
        error = str(e)
    return redirect(url_for("bookings"))


@app.route("/billing")
def billing():
    """Список броней, ожидающих расчёт (заезд / выезд)."""
    checkin_bookings = get_checkin_bookings()
    # Сортировка: сначала «заезд», затем «выезд», обе группы по дате заезда
    checkin_bookings.sort(
        key=lambda b: (0 if b["status"] == "заезд" else 1, b["date_in"])
    )
    return render_template("billing.html", bookings=checkin_bookings)


@app.route("/billing/<int:booking_id>", methods=["GET", "POST"])
def billing_card(booking_id):
    """Карточка счёта брони: расчёт + добавление услуг."""
    invoice = None
    services = get_all_services()
    error = None
    success = None
    early_checkout_warning = False

    try:
        invoice = calculate_invoice(booking_id)
        # Проверяем, нужна ли защита от досрочного выезда
        today = datetime.now().strftime("%Y-%m-%d")
        if today < invoice["date_out"]:
            early_checkout_warning = True
    except ValidationException as e:
        error = str(e)

    if request.method == "POST":
        try:
            service_id = int(request.form.get("service_id", 0))
            quantity = int(request.form.get("quantity", 0))
            add_service_to_booking(booking_id, service_id, quantity)
            # Пересчитаем счёт
            invoice = calculate_invoice(booking_id)
            success = "Услуга добавлена. Счёт пересчитан."
        except ValidationException as e:
            error = str(e)

    return render_template(
        "billing_card.html",
        invoice=invoice,
        services=services,
        error=error,
        success=success,
        booking_id=booking_id,
        early_checkout_warning=early_checkout_warning,
    )


@app.route("/billing/calculate/<int:booking_id>")
def billing_calculate(booking_id):
    """
    Рассчитать счёт и сохранить итоговую сумму в бронь.
    Статус брони НЕ меняется.
    """
    try:
        invoice = calculate_invoice(booking_id)
        save_invoice_to_booking(booking_id, invoice["grand_total"])
        success = "Счёт пересчитан: " + str(invoice["grand_total"]) + " руб."
    except ValidationException as e:
        error = str(e)
    return redirect(url_for("billing_card", booking_id=booking_id))


@app.route("/billing/checkout/<int:booking_id>")
def billing_checkout(booking_id):
    """
    Оформить выезд: изменить статус брони на «выезд».
    Вызывается после подтверждения (confirm=1).
    """
    try:
        change_status(booking_id, "выезд")
        success = "Выезд оформлен."
    except ValidationException as e:
        error = str(e)
    return redirect(url_for("billing_card", booking_id=booking_id))


# ---------------------------------------------------------------
# Отчётность
# ---------------------------------------------------------------

@app.route("/reports")
def reports():
    """Главная страница отчётности — карточки и сводка."""
    today = datetime.now().strftime("%Y-%m-%d")
    today_month = today[:7]  # ГГГГ-ММ

    # Загрузка сегодня
    try:
        occ = get_occupancy_report(today, today)
        today_occupancy = occ["avg_occupancy"]
    except Exception:
        today_occupancy = 0.0

    # Выручка за текущий месяц
    try:
        rev = get_revenue_report(today_month + "-01", today_month + "-28")
        month_revenue = rev["total_revenue"]
    except Exception:
        month_revenue = 0.0

    # Активные брони (подтверждена + заезд)
    all_bookings = get_all_bookings()
    active_count = sum(
        1 for b in all_bookings if b["status"] in ("подтверждена", "заезд")
    )

    return render_template(
        "reports.html",
        today_occupancy=today_occupancy,
        month_revenue=month_revenue,
        active_count=active_count,
    )


@app.route("/reports/occupancy", methods=["GET"])
def reports_occupancy():
    """Отчёт «Загрузка гостиницы»."""
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    report = None
    error = None

    # Значения по умолчанию — первый и последний день текущего месяца
    if not date_from or not date_to:
        now = datetime.now()
        first_day = now.replace(day=1).strftime("%Y-%m-%d")
        last_day = now.replace(day=1) + timedelta(days=32)
        last_day = last_day.replace(day=1) - timedelta(days=1)
        last_day = last_day.strftime("%Y-%m-%d")
        date_from = first_day
        date_to = last_day

    # Валидация
    try:
        d_from = datetime.strptime(date_from, "%Y-%m-%d")
        d_to = datetime.strptime(date_to, "%Y-%m-%d")
    except ValueError:
        error = "Некорректный формат даты."
        d_from = None
        d_to = None

    if d_from and d_to:
        if d_to < d_from:
            error = "Дата окончания не может быть раньше даты начала."
        elif (d_to - d_from).days > 365:
            error = "Период не может быть длиннее 1 года."
        else:
            report = get_occupancy_report(date_from, date_to)

    return render_template(
        "occupancy.html",
        report=report,
        date_from=date_from,
        date_to=date_to,
        error=error,
    )


@app.route("/reports/revenue", methods=["GET"])
def reports_revenue():
    """Отчёт «Выручка за период»."""
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    report = None
    error = None

    # Значения по умолчанию — первый и последний день текущего месяца
    if not date_from or not date_to:
        now = datetime.now()
        first_day = now.replace(day=1).strftime("%Y-%m-%d")
        last_day = now.replace(day=1) + timedelta(days=32)
        last_day = last_day.replace(day=1) - timedelta(days=1)
        last_day = last_day.strftime("%Y-%m-%d")
        date_from = first_day
        date_to = last_day

    # Валидация
    try:
        d_from = datetime.strptime(date_from, "%Y-%m-%d")
        d_to = datetime.strptime(date_to, "%Y-%m-%d")
    except ValueError:
        error = "Некорректный формат даты."
        d_from = None
        d_to = None

    if d_from and d_to:
        if d_to < d_from:
            error = "Дата окончания не может быть раньше даты начала."
        elif (d_to - d_from).days > 365:
            error = "Период не может быть длиннее 1 года."
        else:
            report = get_revenue_report(date_from, date_to)

    return render_template(
        "revenue.html",
        report=report,
        date_from=date_from,
        date_to=date_to,
        error=error,
    )


@app.route("/reports/current")
def reports_current():
    """Отчёт «Текущие бронирования»."""
    current = get_current_bookings()
    # Сортировка по дате заезда по возрастанию
    current.sort(key=lambda b: b["date_in"])
    return render_template("current.html", bookings=current)


if __name__ == "__main__":
    app.run(debug=True)

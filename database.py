"""
Модуль «Создание базы данных».
Здесь будут функции для инициализации и начального наполнения SQLite.
"""

import sqlite3
import os
from datetime import datetime, timedelta

# Путь к файлу базы данных
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hotel.db")


def get_connection():
    """Создать и вернуть соединение с базой данных."""
    conn = sqlite3.connect(DB_PATH)
    # Включить поддержку внешних ключей
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """
    Создать таблицы и наполнить их тестовыми данными, если база ещё не существует.
    """
    # Если база уже существует — выходим
    if os.path.exists(DB_PATH):
        return

    conn = get_connection()
    cursor = conn.cursor()

    # ---------------------------------------------------------------
    # 1. Таблица категорий номеров
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price_per_night REAL NOT NULL,
            capacity INTEGER NOT NULL
        )
    """)

    # ---------------------------------------------------------------
    # 2. Таблица номеров
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            number TEXT NOT NULL UNIQUE,
            category_id INTEGER NOT NULL,
            floor INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'свободен',
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)

    # ---------------------------------------------------------------
    # 3. Таблица гостей
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE guests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fio TEXT NOT NULL,
            phone TEXT NOT NULL,
            passport TEXT NOT NULL
        )
    """)

    # ---------------------------------------------------------------
    # 4. Таблица бронирований
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guest_id INTEGER NOT NULL,
            room_id INTEGER NOT NULL,
            date_in TEXT NOT NULL,
            date_out TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'создана',
            total_amount REAL NOT NULL,
            FOREIGN KEY (guest_id) REFERENCES guests(id),
            FOREIGN KEY (room_id) REFERENCES rooms(id)
        )
    """)

    # ---------------------------------------------------------------
    # 5. Таблица услуг
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL
        )
    """)

    # ---------------------------------------------------------------
    # 6. Таблица услуг по броням
    # ---------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE booking_services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL,
            service_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            date TEXT NOT NULL,
            FOREIGN KEY (booking_id) REFERENCES bookings(id),
            FOREIGN KEY (service_id) REFERENCES services(id)
        )
    """)

    # ---------------------------------------------------------------
    # Наполнение тестовыми данными
    # ---------------------------------------------------------------

    # --- Категории ---
    categories = [
        ("Стандарт", 2500.0, 2),
        ("Комфорт", 4000.0, 2),
        ("Люкс", 7000.0, 2),
        ("Семейный", 5000.0, 4),
    ]
    cursor.executemany(
        "INSERT INTO categories (name, price_per_night, capacity) VALUES (?, ?, ?)",
        categories,
    )

    # --- Номера (12 штук, распределённые по категориям) ---
    # category_id: 1=Стандарт, 2=Комфорт, 3=Люкс, 4=Семейный
    # Этажи: 101-105 = этаж 1, 201-205 = этаж 2, 301-302 = этаж 3
    rooms = [
        ("101", 1, 1, "свободен"),
        ("102", 1, 1, "занят"),
        ("103", 1, 1, "свободен"),
        ("104", 1, 1, "на уборке"),
        ("105", 1, 1, "свободен"),
        ("201", 2, 2, "свободен"),
        ("202", 2, 2, "на ремонте"),
        ("203", 2, 2, "занят"),
        ("204", 2, 2, "свободен"),
        ("205", 2, 2, "свободен"),
        ("301", 3, 3, "свободен"),
        ("302", 3, 3, "на уборке"),
    ]
    cursor.executemany(
        "INSERT INTO rooms (number, category_id, floor, status) VALUES (?, ?, ?, ?)",
        rooms,
    )

    # --- Гости ---
    guests = [
        ("Иванов Иван Иванович", "+7(900)111-22-33", "4501 123456"),
        ("Петрова Анна Сергеевна", "+7(900)222-33-44", "4502 654321"),
        ("Сидоров Пётр Николаевич", "+7(900)333-44-55", "4503 111222"),
    ]
    cursor.executemany(
        "INSERT INTO guests (fio, phone, passport) VALUES (?, ?, ?)",
        guests,
    )

    # --- Услуги ---
    services = [
        ("Трансфер", 1500.0),
        ("Завтрак", 500.0),
        ("Стирка", 800.0),
        ("SPA", 3000.0),
        ("Поздний выезд", 2000.0),
    ]
    cursor.executemany(
        "INSERT INTO services (name, price) VALUES (?, ?)",
        services,
    )

    # --- Бронирования (даты близки к текущей — 2026-11-26) ---
    today = datetime(2026, 11, 26)
    bookings_data = [
        # guest_id, room_id, date_in, date_out, status, total_amount
        (1, 2,
         (today + timedelta(days=1)).strftime("%Y-%m-%d"),
         (today + timedelta(days=5)).strftime("%Y-%m-%d"),
         "подтверждена", 10000.0),
        (2, 4,
         (today - timedelta(days=1)).strftime("%Y-%m-%d"),
         (today + timedelta(days=2)).strftime("%Y-%m-%d"),
         "заезд", 12000.0),
        (3, 10,
         (today - timedelta(days=3)).strftime("%Y-%m-%d"),
         (today - timedelta(days=1)).strftime("%Y-%m-%d"),
         "выезд", 10000.0),
        (1, 7,
         (today + timedelta(days=10)).strftime("%Y-%m-%d"),
         (today + timedelta(days=14)).strftime("%Y-%m-%d"),
         "создана", 28000.0),
    ]
    cursor.executemany(
        """INSERT INTO bookings (guest_id, room_id, date_in, date_out, status, total_amount)
           VALUES (?, ?, ?, ?, ?, ?)""",
        bookings_data,
    )

    # --- Услуги по броням ---
    booking_services_data = [
        # booking_id, service_id, quantity, date
        (2, 2, 3, (today - timedelta(days=1)).strftime("%Y-%m-%d")),
        (2, 1, 1, (today).strftime("%Y-%m-%d")),
        (3, 3, 1, (today - timedelta(days=2)).strftime("%Y-%m-%d")),
    ]
    cursor.executemany(
        """INSERT INTO booking_services (booking_id, service_id, quantity, date)
           VALUES (?, ?, ?, ?)""",
        booking_services_data,
    )

    conn.commit()
    conn.close()

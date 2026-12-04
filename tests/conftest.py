"""
Фикстуры для юнит-тестов «Grand Peter».

Создаёт временную in-memory SQLite-базу с тестовыми данными,
не затрагивая основную hotel.db.
"""

import pytest
import sqlite3


@pytest.fixture
def test_db():
    """
    Создать in-memory SQLite-базу с полной схемой и тестовыми данными.
    Возвращает подключ и путь к файлу (':memory:').
    """
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row

    cursor = conn.cursor()

    # --- Категории ---
    cursor.execute("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price_per_night REAL NOT NULL,
            capacity INTEGER NOT NULL
        )
    """)
    cursor.executemany(
        "INSERT INTO categories (name, price_per_night, capacity) VALUES (?, ?, ?)",
        [
            ("Стандарт", 2500.0, 2),
            ("Комфорт", 4000.0, 2),
            ("Люкс", 7000.0, 2),
            ("Семейный", 5000.0, 4),
        ],
    )

    # --- Номера ---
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
    rooms_data = [
        ("101", 1, 1, "свободен"),
        ("102", 1, 1, "свободен"),
        ("103", 1, 1, "свободен"),
        ("201", 2, 2, "свободен"),
        ("202", 2, 2, "свободен"),
        ("203", 2, 2, "свободен"),
        ("301", 3, 3, "свободен"),
        ("302", 3, 3, "свободен"),
    ]
    cursor.executemany(
        "INSERT INTO rooms (number, category_id, floor, status) VALUES (?, ?, ?, ?)",
        rooms_data,
    )

    # --- Гости ---
    cursor.execute("""
        CREATE TABLE guests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fio TEXT NOT NULL,
            phone TEXT NOT NULL,
            passport TEXT NOT NULL
        )
    """)
    cursor.executemany(
        "INSERT INTO guests (fio, phone, passport) VALUES (?, ?, ?)",
        [
            ("Иванов Иван Иванович", "+79001112233", "4501123456"),
            ("Петрова Анна Сергеевна", "+79002223344", "4502654321"),
            ("Сидоров Пётр Николаевич", "+79003334455", "4503111222"),
        ],
    )

    # --- Услуги ---
    cursor.execute("""
        CREATE TABLE services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL
        )
    """)
    cursor.executemany(
        "INSERT INTO services (name, price) VALUES (?, ?)",
        [
            ("Трансфер", 1500.0),
            ("Завтрак", 500.0),
            ("Стирка", 800.0),
        ],
    )

    # --- Бронирования ---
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

    # Тестовые брони для сценариев:
    #   booking_1: room 201 (Комфорт, 4000/сут), 2026-01-10..2026-01-15, "создана"
    #   booking_2: room 201, 2026-01-15..2026-01-18, "выезд" (стыковка!)
    #   booking_3: room 301 (Люкс, 7000/сут), 2026-02-01..2026-02-05, "выезд"
    #   booking_4: room 101 (Стандарт, 2500/сут), 2026-03-01..2026-03-03, "подтверждена"
    bookings_data = [
        (1, 4, "2026-01-10", "2026-01-15", "создана", 20000.0),
        (2, 4, "2026-01-15", "2026-01-18", "выезд", 12000.0),
        (3, 7, "2026-02-01", "2026-02-05", "выезд", 28000.0),
        (1, 1, "2026-03-01", "2026-03-03", "подтверждена", 5000.0),
    ]
    cursor.executemany(
        """INSERT INTO bookings (guest_id, room_id, date_in, date_out, status, total_amount)
           VALUES (?, ?, ?, ?, ?, ?)""",
        bookings_data,
    )

    # --- Услуги по броням ---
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
    cursor.executemany(
        """INSERT INTO booking_services (booking_id, service_id, quantity, date)
           VALUES (?, ?, ?, ?)""",
        [
            (2, 1, 2, "2026-01-16"),
            (3, 2, 4, "2026-02-02"),
        ],
    )

    conn.commit()
    return conn


@pytest.fixture
def sample_bookings():
    """Список словарей броней для тестов логики (без БД)."""
    return [
        {
            "id": 1,
            "date_in": "2026-01-10",
            "date_out": "2026-01-15",
            "status": "создана",
            "total_amount": 20000.0,
        },
        {
            "id": 2,
            "date_in": "2026-01-15",
            "date_out": "2026-01-18",
            "status": "выезд",
            "total_amount": 12000.0,
        },
        {
            "id": 3,
            "date_in": "2026-02-01",
            "date_out": "2026-02-05",
            "status": "выезд",
            "total_amount": 28000.0,
        },
        {
            "id": 4,
            "date_in": "2026-03-01",
            "date_out": "2026-03-03",
            "status": "подтверждена",
            "total_amount": 5000.0,
        },
    ]

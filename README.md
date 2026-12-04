# Grand Peter

Веб-приложение на Python 3 + Flask с базой данных SQLite.

## Установка

1. Убедитесь, что установлен Python 3.8+
2. Установите Flask:
   ```
   pip install flask
   ```

## Запуск

```
python app.py
```

Откройте в браузере: http://127.0.0.1:5000

При первом запуске автоматически создаётся файл `hotel.db` с тестовыми данными.

## Структура файлов

```
hotel_project/
├── app.py              Точка входа Flask, маршруты
├── database.py         Создание БД и начальное наполнение
├── exceptions.py       Классы исключений
├── roomfund.py         Модуль «Номерной фонд»
├── booking.py          Модуль «Бронирование»
├── billing.py          Модуль «Расчёт и услуги»
├── reports.py          Модуль «Отчётность»
├── hotel.db            База данных SQLite (создаётся автоматически)
├── templates/          HTML-шаблоны
│   ├── base.html       Базовый шаблон (шапка + навигация)
│   ├── index.html      Главная страница
│   ├── rooms.html      Список номеров
│   ├── rooms_add.html  Добавление номера
│   ├── rooms_edit.html Редактирование номера
│   ├── categories.html Список категорий
│   ├── categories_add.html Добавление категории
│   ├── categories_edit.html Редактирование категории
│   ├── free_rooms.html Поиск свободных номеров
│   ├── bookings.html   Список броней
│   ├── bookings_add.html Создание брони
│   ├── bookings_edit.html Редактирование брони
│   ├── billing.html    Список для расчёта
│   ├── billing_card.html Карточка счёта
│   ├── reports.html    Меню отчётов
│   ├── occupancy.html  Отчёт «Загрузка»
│   ├── revenue.html    Отчёт «Выручка»
│   ├── current.html    Отчёт «Текущие брони»
│   └── stub.html       Заглушка
└── static/
    └── style.css       Стили
```

## Таблицы базы данных

| Таблица | Назначение |
|---|---|
| `categories` | Категории номеров (название, тариф, вместимость) |
| `rooms` | Номера (номер, категория, этаж, статус) |
| `guests` | Гости (ФИО, телефон, паспорт) |
| `bookings` | Брони (гость, номер, даты, статус, сумма) |
| `services` | Дополнительные услуги (название, цена) |
| `booking_services` | Услуги по броням (бронь, услуга, количество, дата) |

## Точки интеграции между модулями

### 1. booking.py → roomfund.py
**Функция:** `find_free_rooms(date_in, date_out)`

Вызывается из `booking.py` в функции `add_booking()` для проверки доступности номера на выбранные даты. Модуль бронирования получает список свободных номеров из модуля номерного фонда.

### 2. booking.py → billing.py
**Функция:** `calculate_invoice(booking_id)` и `save_invoice_to_booking(booking_id, total)`

Вызываются из `booking.py` в функции `change_status()` при смене статуса на «выезд». Модуль бронирования передаёт ID брони модулю расчёта, который вычисляет итоговую сумму (проживание + услуги) и сохраняет её в поле `total_amount`.

### 3. reports.py → database.py (прямой запрос)
**Функции:** `get_occupancy_report()`, `get_revenue_report()`, `get_current_bookings()`

Модуль отчётности читает данные напрямую из базы через `get_connection()` из `database.py`. Это третья точка интеграции — отчётность потребляет данные, записанные модулями бронирования и расчёта.

## Маршруты

| Маршрут | Описание |
|---|---|
| `/` | Главная страница |
| `/rooms` | Список номеров с фильтрами |
| `/rooms/add` | Добавление номера |
| `/rooms/edit/<id>` | Редактирование номера |
| `/categories` | Список категорий |
| `/categories/add` | Добавление категории |
| `/categories/edit/<id>` | Редактирование категории |
| `/free-rooms` | Поиск свободных номеров по датам |
| `/bookings` | Список броней |
| `/bookings/add` | Создание брони |
| `/bookings/edit/<id>` | Редактирование брони |
| `/bookings/status/<id>/<status>` | Смена статуса |
| `/bookings/cancel/<id>` | Отмена брони |
| `/billing` | Брони, ожидающие расчёт |
| `/billing/<id>` | Карточка счёта |
| `/reports` | Меню отчётов |
| `/reports/occupancy` | Загрузка гостиницы |
| `/reports/revenue` | Выручка за период |
| `/reports/current` | Текущие бронирования |

## Исключения

| Исключение | Когда возникает |
|---|---|
| `BookingConflictException` | При попытке создать бронь на уже занятый номер |
| `ValidationException` | При некорректных данных формы (пустые поля, отрицательные числа и т.д.) |

## Итоговый список функций

### exceptions.py
| Функция / Класс | Описание |
|---|---|
| `BookingConflictException` | Исключение — конфликт броней по датам |
| `ValidationException` | Исключение — некорректные данные формы |

### database.py
| Функция | Описание |
|---|---|
| `get_connection()` | Создать соединение с SQLite, включить foreign keys |
| `init_db()` | Создать таблицы и заполнить тестовыми данными при первом запуске |

### roomfund.py
| Функция | Описание |
|---|---|
| `get_all_categories()` | Список всех категорий номеров |
| `get_category_by_id(id)` | Категория по id |
| `add_category(name, price, capacity)` | Добавить категорию |
| `update_category(id, name, price, capacity)` | Редактировать категорию |
| `get_all_rooms()` | Список всех номеров с категорией |
| `get_room_by_id(id)` | Номер по id |
| `add_room(number, cat_id, floor, status)` | Добавить номер |
| `update_room(id, number, cat_id, floor, status)` | Редактировать номер |
| `find_free_rooms(date_in, date_out)` | Найти свободные номера на даты |

### booking.py
| Функция | Описание |
|---|---|
| `get_all_guests()` | Список всех гостей |
| `get_guest_by_id(id)` | Гость по id |
| `get_all_bookings()` | Список всех броней с ФИО и номером |
| `get_booking(id)` | Бронь по id |
| `add_booking(guest_id, room_id, date_in, date_out, status)` | Создать бронь с проверкой конфликтов |
| `update_booking(id, guest_id, room_id, date_in, date_out, status)` | Редактировать бронь |
| `cancel_booking(id)` | Отменить бронь, освободить номер |
| `change_status(id, new_status)` | Изменить статус (подтвердить/заезд/выезд/отменить) |

### billing.py
| Функция | Описание |
|---|---|
| `get_booking_services(booking_id)` | Список услуг по брони |
| `add_service_to_booking(booking_id, service_id, quantity)` | Добавить услугу к брони |
| `calculate_invoice(booking_id)` | Рассчитать счёт: ночи×тариф + услуги |
| `save_invoice_to_booking(booking_id, total)` | Сохранить итог в total_amount |
| `get_checkin_bookings()` | Брони со статусами «заезд»/«выезд» |
| `get_all_services()` | Список всех доступных услуг |

### reports.py
| Функция | Описание |
|---|---|
| `get_occupancy_report(date_from, date_to)` | Загрузка гостиницы за период в % |
| `get_revenue_report(date_from, date_to)` | Выручка по броням со статусом «выезд» |
| `get_current_bookings()` | Список активных броней |

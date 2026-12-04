"""
Исключения для системы «Grand Peter».
"""


class BookingConflictException(Exception):
    """Исключение возникает при конфликте бронирований по датам."""
    pass


class ValidationException(Exception):
    """Исключение возникает при некорректных данных формы."""
    pass

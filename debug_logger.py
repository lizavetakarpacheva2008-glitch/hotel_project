"""
Модуль настройки журналирования для проекта «Grand Peter».
"""

import logging
import os

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "debug.log")

logger = logging.getLogger("grand_peter")
logger.setLevel(logging.DEBUG)

handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
handler.setLevel(logging.DEBUG)

formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
handler.setFormatter(formatter)

logger.addHandler(handler)

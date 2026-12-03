import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker


# Знаходимо кореневу папку проєкту
BASE_DIR = Path(__file__).resolve().parent.parent


# Завантажуємо налаштування з .env
load_dotenv(BASE_DIR / ".env")


# Отримуємо налаштування бази даних
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME")


# Перевіряємо, чи всі необхідні дані присутні
if not DB_USER or not DB_PASSWORD or not DB_NAME:
    raise RuntimeError(
        "Не знайдено необхідні налаштування PostgreSQL у файлі .env"
    )


# Формуємо адресу підключення
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME
)


# Створюємо підключення до PostgreSQL
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


# Фабрика для створення сесій бази даних
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)


# Базовий клас для майбутніх моделей
class Base(DeclarativeBase):
    pass


def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()
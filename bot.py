
import os
import random
import threading
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import telebot
from telebot import types
from flask import Flask


# =====================================
# НАСТРОЙКИ БОТА
# =====================================

BOT_TOKEN = os.environ.get("BOT_TOKEN")

if not BOT_TOKEN:
    raise ValueError("Не найден BOT_TOKEN!")

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

DB_NAME = "muumis.db"


# =====================================
# БАЗА ДАННЫХ SQLITE
# =====================================

def get_connection():
    connection = sqlite3.connect(DB_NAME, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def init_database():
    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                timezone TEXT DEFAULT 'Europe/Moscow'
            )
        """)

        # Миграция старой базы данных:
        # добавляем created_at, если столбца ещё нет.

        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        ]

        if "created_at" not in columns:
            connection.execute("""
                ALTER TABLE users
                ADD COLUMN created_at TEXT
            """)


def register_user(user_id):
    with get_connection() as connection:
        connection.execute("""
            INSERT OR IGNORE INTO users
            (user_id, timezone, created_at)
            VALUES (?, 'Europe/Moscow', ?)
        """, (
            user_id,
            datetime.now().astimezone().isoformat()
        ))


def get_user_timezone(user_id):
    with get_connection() as connection:
        user = connection.execute("""
            SELECT timezone
            FROM users
            WHERE user_id = ?
        """, (user_id,)).fetchone()

    if user and user["timezone"]:
        return user["timezone"]

    return "Europe/Moscow"

def debug_user(user_id):
    with get_connection() as connection:
        user = connection.execute(
            "SELECT * FROM users WHERE user_id = ?",
            (user_id,)
        ).fetchone()

    print(
        "DATABASE CHECK:",
        dict(user) if user else "USER NOT FOUND"
    )


def save_user_timezone(user_id, timezone):
    register_user(user_id)

    with get_connection() as connection:
        connection.execute("""
            UPDATE users
            SET timezone = ?
            WHERE user_id = ?
        """, (timezone, user_id))


def get_users_count():
    with get_connection() as connection:
        result = connection.execute(
            "SELECT COUNT(*) AS total FROM users"
        ).fetchone()

    return result["total"]


init_database()


# =====================================
# ЧАСОВЫЕ ПОЯСА
# =====================================

TIMEZONES = {
    "🇷🇺 Москва": "Europe/Moscow",
    "🇳🇱 Амстердам": "Europe/Amsterdam",
    "🇬🇧 Лондон": "Europe/London",
    "🇺🇸 Нью-Йорк": "America/New_York",
    "🇯🇵 Токио": "Asia/Tokyo",
    "🇦🇪 Дубай": "Asia/Dubai"
}


# =====================================
# ГЛАВНОЕ МЕНЮ
# =====================================

def main_menu():
    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True
    )

    keyboard.row(
        "💡 Случайная идея",
        "🕒 Время"
    )

    keyboard.row("🌍 Выбрать город")

    keyboard.row(
        "ℹ️ О боте",
        "❓ Помощь"
    )

    return keyboard


# =====================================
# ВЫБОР ГОРОДА
# =====================================

def show_timezone_menu(message):
    keyboard = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        one_time_keyboard=True
    )

    for city in TIMEZONES:
        keyboard.add(city)

    bot.send_message(
        message.chat.id,
        "🌍 Выбери свой город:",
        reply_markup=keyboard
    )


@bot.message_handler(commands=["timezone"])
def timezone_message(message):
    show_timezone_menu(message)


@bot.message_handler(
    func=lambda message: message.text == "🌍 Выбрать город"
)
def timezone_button(message):
    show_timezone_menu(message)


@bot.message_handler(
    func=lambda message: message.text in TIMEZONES
)
def select_timezone(message):
    user_id = message.from_user.id

    timezone = TIMEZONES[message.text]

    save_user_timezone(user_id, timezone)

    bot.send_message(
        message.chat.id,
        f"✅ Ты выбрал: {message.text}\n\n"
        "Твой выбор сохранён в базе данных!\n"
        "Теперь /time покажет местное время.",
        reply_markup=main_menu()
    )


# =====================================
# ПРОВЕРКА РАБОТЫ СЕРВЕРА
# =====================================

@app.route("/")
def home():
    return "Muumis Bot is alive!"


# =====================================
# КОМАНДА START
# =====================================

@bot.message_handler(commands=["start"])
def time_message(message):
    print("TIME COMMAND RECEIVED!")

    user_id = message.from_user.id

    print("USER ID:", user_id)

    debug_user(user_id)

    register_user(user_id)

    timezone = get_user_timezone(user_id)
    
    bot.send_message(
        message.chat.id,
        f"Привет, {user_name}! 👋\n\n"
        "Добро пожаловать в Muumis Helper!\n\n"
        "Я помогу тебе находить полезные идеи "
        "и узнавать время в разных городах.\n\n"
        "Выбирай действие в меню ниже 👇",
        reply_markup=main_menu()
    )


# =====================================
# КОМАНДА HELP
# =====================================

@bot.message_handler(commands=["help"])
def help_message(message):
    bot.reply_to(
        message,
        "📚 Вот что я умею:\n\n"
        "/start — открыть меню\n"
        "/help — помощь\n"
        "/about — информация обо мне\n"
        "/time — узнать время\n"
        "/timezone — выбрать город\n"
        "/idea — получить случайную идею"
    )


# =====================================
# КОМАНДА ABOUT
# =====================================

@bot.message_handler(commands=["about"])
def about_message(message):
    bot.reply_to(
        message,
        "🤖 Я Muumis Helper!\n\n"
        "Я создан на Python с помощью "
        "библиотеки pyTelegramBotAPI.\n\n"
        "Мои настройки хранятся в SQLite.\n\n"
        "Я постоянно развиваюсь!"
    )


# =====================================
# КОМАНДА TIME
# =====================================

@bot.message_handler(commands=["time"])
def time_message(message):
    user_id = message.from_user.id

    debug_user(user_id)

    register_user(user_id)

    timezone = get_user_timezone(user_id)

    debug_user(user_id)

    try:
        current_time = datetime.now(ZoneInfo(timezone))
    except (ZoneInfoNotFoundError, ValueError):
        timezone = "Europe/Moscow"
        current_time = datetime.now(ZoneInfo(timezone))

    city = next(
        (
            name for name, zone in TIMEZONES.items()
            if zone == timezone
        ),
        "🇷🇺 Москва"
    )

    bot.reply_to(
        message,
        f"🕒 Время: {city}\n\n"
        f"📅 {current_time.strftime('%d.%m.%Y')}\n"
        f"⏰ {current_time.strftime('%H:%M:%S')}"
    )


# =====================================
# СЛУЧАЙНЫЕ ИДЕИ
# =====================================

def get_random_idea():
    ideas = [
        "📚 Прочитай хотя бы 10 страниц книги.",
        "🚶 Выйди на небольшую прогулку.",
        "💻 Изучи новую команду Python.",
        "🧹 Наведи порядок на рабочем столе.",
        "🎨 Попробуй сделать что-нибудь творческое.",
        "📝 Запиши три цели на завтра.",
        "🌟 Узнай что-нибудь новое сегодня!"
    ]

    return random.choice(ideas)


@bot.message_handler(commands=["idea"])
def idea_message(message):
    bot.reply_to(
        message,
        get_random_idea()
    )


# =====================================
# КНОПКИ МЕНЮ
# =====================================

@bot.message_handler(
    func=lambda message: message.text == "💡 Случайная идея"
)
def idea_button(message):
    idea_message(message)


@bot.message_handler(
    func=lambda message: message.text == "🕒 Время"
)
def time_button(message):
    time_message(message)


@bot.message_handler(
    func=lambda message: message.text == "ℹ️ О боте"
)
def about_button(message):
    about_message(message)


@bot.message_handler(
    func=lambda message: message.text == "❓ Помощь"
)
def help_button(message):
    help_message(message)


# =====================================
# НЕИЗВЕСТНЫЕ СООБЩЕНИЯ
# =====================================

@bot.message_handler(content_types=["text"])
def other_messages(message):
    bot.reply_to(
        message,
        "Я пока не знаю, что ответить 🤔\n"
        "Попробуй нажать кнопку меню или написать /help."
    )


# =====================================
# ЗАПУСК СЕРВЕРА
# =====================================

def run_server():
    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=port
    )


# =====================================
# ЗАПУСК БОТА
# =====================================

if __name__ == "__main__":

    threading.Thread(
        target=run_server,
        daemon=True
    ).start()

    print("Muumis Bot запущен!")
    print(f"Пользователей в базе: {get_users_count()}")

    bot.infinity_polling()

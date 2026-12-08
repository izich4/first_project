import sqlite3

DB_NAME = "database.db"


# Инициализация базы данных и создание таблиц
def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS deadlines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                task TEXT NOT NULL,
                due_date TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chat_usage (
                user_id INTEGER NOT NULL,
                usage_date TEXT NOT NULL,
                request_count INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, usage_date)
            )
        """)
        conn.commit()


# Добавление нового дедлайна в базу
def add_deadline(user_id, subject, task, due_date):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO deadlines (user_id, subject, task, due_date) VALUES (?, ?, ?, ?)",
            (user_id, subject, task, due_date)
        )
        conn.commit()


# Получение списка всех дедлайнов конкретного пользователя
def get_user_deadlines(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, subject, task, due_date FROM deadlines WHERE user_id = ? ORDER BY due_date",
            (user_id,)
        )
        return cursor.fetchall()


# Удаление выполненного дедлайна из базы
def delete_deadline(deadline_id, user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM deadlines WHERE id = ? AND user_id = ?",
            (deadline_id, user_id)
        )
        conn.commit()


# Получение числа запросов в чате с ИИ за указанную дату (ГГГГ-ММ-ДД)
def get_daily_chat_count(user_id, usage_date):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT request_count FROM chat_usage WHERE user_id = ? AND usage_date = ?",
            (user_id, usage_date)
        )
        row = cursor.fetchone()
        return row[0] if row else 0


# Увеличение счетчика запросов в чате с ИИ на 1
def increment_daily_chat_count(user_id, usage_date):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO chat_usage (user_id, usage_date, request_count)
            VALUES (?, ?, 1)
            ON CONFLICT(user_id, usage_date)
            DO UPDATE SET request_count = request_count + 1
        """, (user_id, usage_date))
        conn.commit()


# Подсчет общего числа активных дедлайнов пользователя
def count_user_deadlines(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM deadlines WHERE user_id = ?",
            (user_id,)
        )
        return cursor.fetchone()[0]


# Полная очистка всех дедлайнов пользователя
def clear_user_deadlines(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM deadlines WHERE user_id = ?",
            (user_id,)
        )
        conn.commit()
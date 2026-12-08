import sqlite3

DB_NAME = "database.db"


def init_db() -> None:
    """Создает таблицы deadlines и chat_usage, если они еще не существуют."""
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


def add_deadline(user_id: int, subject: str, task: str, due_date: str) -> None:
    """Добавляет новый учебный дедлайн пользователя в базу данных."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO deadlines (user_id, subject, task, due_date) VALUES (?, ?, ?, ?)",
            (user_id, subject, task, due_date)
        )
        conn.commit()


def get_user_deadlines(user_id: int) -> list:
    """Возвращает список всех дедлайнов пользователя."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, subject, task, due_date FROM deadlines WHERE user_id = ? ORDER BY due_date",
            (user_id,)
        )
        return cursor.fetchall()


def delete_deadline(deadline_id: int, user_id: int) -> None:
    """Удаляет конкретный дедлайн пользователя по его ID."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM deadlines WHERE id = ? AND user_id = ?",
            (deadline_id, user_id)
        )
        conn.commit()


def get_daily_chat_count(user_id: int, usage_date: str) -> int:
    """Возвращает число запросов пользователя в ИИ-чате за указанную дату."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT request_count FROM chat_usage WHERE user_id = ? AND usage_date = ?",
            (user_id, usage_date)
        )
        row = cursor.fetchone()
        return row[0] if row else 0


def increment_daily_chat_count(user_id: int, usage_date: str) -> None:
    """Увеличивает дневной счетчик запросов пользователя в ИИ-чате на 1."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO chat_usage (user_id, usage_date, request_count)
            VALUES (?, ?, 1)
            ON CONFLICT(user_id, usage_date)
            DO UPDATE SET request_count = request_count + 1
        """, (user_id, usage_date))
        conn.commit()


def count_user_deadlines(user_id: int) -> int:
    """Подсчитывает общее количество активных дедлайнов пользователя."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM deadlines WHERE user_id = ?",
            (user_id,)
        )
        return cursor.fetchone()[0]


def clear_user_deadlines(user_id: int) -> None:
    """Удаляет все дедлайны указанного пользователя."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM deadlines WHERE user_id = ?",
            (user_id,)
        )
        conn.commit()
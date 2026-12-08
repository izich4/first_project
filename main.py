from datetime import date
from keyboards import get_main_menu, get_chat_menu, get_clear_confirm_markup
from utils import get_today_str, parse_date, get_deadline_status
from database import count_user_deadlines, clear_user_deadlines
import telebot
from telebot import types

import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("bot.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

from config import BOT_TOKEN
from database import (
    init_db,
    add_deadline,
    get_user_deadlines,
    delete_deadline,
    get_daily_chat_count,
    increment_daily_chat_count,
)
from ai_helper import review_code, solve_task_from_photo, ask_ai_chat

bot = telebot.TeleBot(BOT_TOKEN)

ALLOWED_EXTENSIONS = (".py", ".cpp", ".c", ".txt")
MAX_FILE_SIZE_BYTES = 100 * 1024
DAILY_CHAT_LIMIT = 5

# Пользователи, находящиеся сейчас в режиме обычного чата с ИИ
chat_mode_users = set()


# Безопасная отправка длинных ответов (лимит Telegram — 4096 символов)
def send_long_message(chat_id, text, chunk_size=4000, reply_markup=None):
    chunks = [text[i:i + chunk_size] for i in range(0, len(text), chunk_size)]
    for idx, chunk in enumerate(chunks):
        markup = reply_markup if idx == len(chunks) - 1 else None
        bot.send_message(chat_id, chunk, reply_markup=markup)


# Проверка команды отмены ввода
def check_cancel(message):
    if message.text and message.text.strip() == "/cancel":
        bot.send_message(
            message.chat.id,
            "❌ Добавление дедлайна отменено.",
            reply_markup=get_main_menu()
        )
        return True
    return False


# Сортировка, формирование текста списка и Inline-кнопок удаления
def format_deadlines_list(user_id):
    deadlines = get_user_deadlines(user_id)
    if not deadlines:
        return None, None

    sorted_deadlines = sorted(
        deadlines,
        key=lambda item: parse_date(item[3]) or date.max
    )

    inline_markup = types.InlineKeyboardMarkup(row_width=1)
    response = "📋 Твои учебные дедлайны:\n\n"

    for idx, item in enumerate(sorted_deadlines, start=1):
        task_id, subject, task, due_date = item
        status = get_deadline_status(due_date)
        response += f"{idx}. 📚 {subject} — {task}\n   📅 До {due_date} ({status})\n\n"

        btn = types.InlineKeyboardButton(
            text=f"✅ Выполнить №{idx}: {subject}",
            callback_data=f"done_{task_id}"
        )
        inline_markup.add(btn)

    return response, inline_markup


# Обработчик команды /start
@bot.message_handler(commands=["start"])
def send_welcome(message):
    chat_mode_users.discard(message.from_user.id)
    user_name = message.from_user.first_name
    welcome_text = (
        f"Привет, {user_name}! 👋\n\n"
        "Я StudyPulse — интеллектуальный помощник студента в Telegram.\n"
        "Я помогаю следить за учебными дедлайнами, проверять код лабораторных, "
        "разбирать задачи по фото и отвечать на вопросы в мини-чате с ИИ.\n\n"
        "Выбери действие на кнопках внизу экрана или нажми «ℹ️ Помощь»."
    )
    bot.send_message(
        message.chat.id,
        welcome_text,
        reply_markup=get_main_menu()
    )


# Обработчик команды /help и кнопки «ℹ️ Помощь»
@bot.message_handler(commands=["help"])
@bot.message_handler(func=lambda message: message.text == "ℹ️ Помощь")
def send_help(message):
    chat_mode_users.discard(message.from_user.id)
    help_text = (
        "ℹ️ Справка по боту StudyPulse:\n\n"
        "• «➕ Добавить дедлайн» — пошаговое добавление задачи (предмет, описание, дата ДД.ММ.ГГГГ). "
        "Для отмены отправь /cancel.\n"
        "• «📋 Мои дедлайны» — список задач по срочности (🔴/🟡/🟢) с закрытием в один клик.\n"
        "• «💻 Код-ревью» — отправь файл с кодом (.py, .cpp, .c, .txt до 100 КБ) для проверки ошибок "
        "и получения 3–5 вопросов к защите.\n"
        "• «📸 Разбор по фото» — отправь фото задачи для пошагового алгоритма решения без списывания.\n"
        f"• «💬 Чат с ИИ» — свободное общение с нейросетью (лимит: {DAILY_CHAT_LIMIT} запросов в день).\n"
        "• /start — вернуться в главное меню."
    )
    bot.send_message(message.chat.id, help_text, reply_markup=get_main_menu())

# Быстрая проверка дневного лимита ИИ-чата
@bot.message_handler(commands=["limit"])
def check_chat_limit(message):
    used = get_daily_chat_count(message.from_user.id, get_today_str())
    remaining = max(0, DAILY_CHAT_LIMIT - used)
    bot.send_message(
        message.chat.id,
        f"💬 Осталось запросов в чате с ИИ на сегодня: {remaining} из {DAILY_CHAT_LIMIT}.",
        reply_markup=get_main_menu()
    )

# Статистика по дедлайнам и дневному лимиту чата
@bot.message_handler(commands=["stats"])
def send_stats(message):
    user_id = message.from_user.id
    deadlines = get_user_deadlines(user_id)
    total = count_user_deadlines(user_id)
    today = date.today()

    overdue = 0
    urgent = 0
    for _, _, _, due_date_str in deadlines:
        parsed = parse_date(due_date_str)
        if parsed is None:
            continue
        days_left = (parsed - today).days
        if days_left < 0:
            overdue += 1
        elif days_left <= 2:
            urgent += 1

    used_chat = get_daily_chat_count(user_id, get_today_str())
    remaining_chat = max(0, DAILY_CHAT_LIMIT - used_chat)

    stats_text = (
        "📊 Твоя статистика в StudyPulse:\n\n"
        f"📋 Всего активных дедлайнов: {total}\n"
        f"🔴 Срочных (до 2 дней): {urgent}\n"
        f"⚫ Просроченных: {overdue}\n"
        f"💬 Осталось запросов в ИИ-чате сегодня: {remaining_chat} из {DAILY_CHAT_LIMIT}"
    )
    bot.send_message(message.chat.id, stats_text, reply_markup=get_main_menu())

# Очистка всех дедлайнов с подтверждением
@bot.message_handler(commands=["clear"])
def request_clear_deadlines(message):
    user_id = message.from_user.id
    if count_user_deadlines(user_id) == 0:
        bot.send_message(message.chat.id, "📂 Список дедлайнов и так пуст.", reply_markup=get_main_menu())
        return

    bot.send_message(
        message.chat.id,
        "⚠️ Ты уверен, что хочешь удалить ВСЕ свои дедлайны?",
        reply_markup=get_clear_confirm_markup()
    )


@bot.callback_query_handler(func=lambda call: call.data in ("confirm_clear", "cancel_clear"))
def handle_clear_callback(call):
    if call.data == "confirm_clear":
        clear_user_deadlines(call.from_user.id)
        bot.answer_callback_query(call.id, "🗑 Список очищен")
        bot.edit_message_text(
            "🗑 Все учебные дедлайны удалены.",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id
        )
    else:
        bot.answer_callback_query(call.id, "Отменено")
        bot.edit_message_text(
            "❌ Очистка списка отменена.",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id
        )

# Шаг 1: Начало диалога и запрос названия предмета
@bot.message_handler(func=lambda message: message.text == "➕ Добавить дедлайн")
def start_add_deadline(message):
    chat_mode_users.discard(message.from_user.id)
    msg = bot.send_message(
        message.chat.id,
        "📚 Шаг 1 из 3. Введи название предмета (или /cancel для отмены):",
        reply_markup=types.ReplyKeyboardRemove()
    )
    bot.register_next_step_handler(msg, process_subject_step)


# Шаг 2: Получение предмета и запрос описания задачи
def process_subject_step(message):
    if not message.text:
        msg = bot.send_message(
            message.chat.id,
            "⚠️ Пожалуйста, введи название предмета текстом (или /cancel для отмены):"
        )
        bot.register_next_step_handler(msg, process_subject_step)
        return

    if check_cancel(message):
        return

    subject = message.text.strip()
    msg = bot.send_message(
        message.chat.id,
        f"📝 Шаг 2 из 3. Что именно нужно сдать по предмету «{subject}»?\n"
        "(например: Лабораторная работа №3)"
    )
    bot.register_next_step_handler(msg, process_task_step, subject)


# Шаг 3: Получение описания задачи и запрос даты сдачи
def process_task_step(message, subject):
    if not message.text:
        msg = bot.send_message(
            message.chat.id,
            "⚠️ Пожалуйста, опиши задачу текстом (или /cancel для отмены):"
        )
        bot.register_next_step_handler(msg, process_task_step, subject)
        return

    if check_cancel(message):
        return

    task = message.text.strip()
    msg = bot.send_message(
        message.chat.id,
        "📅 Шаг 3 из 3. Введи дату сдачи в формате ДД.ММ.ГГГГ\n"
        "(например: 25.12.2026):"
    )
    bot.register_next_step_handler(msg, process_date_step, subject, task)


# Финал диалога: проверка даты и сохранение дедлайна в SQLite
def process_date_step(message, subject, task):
    if not message.text:
        msg = bot.send_message(
            message.chat.id,
            "⚠️ Пожалуйста, отправь дату текстом в формате ДД.ММ.ГГГГ (или /cancel для отмены):"
        )
        bot.register_next_step_handler(msg, process_date_step, subject, task)
        return

    if check_cancel(message):
        return

    due_date = message.text.strip()
    if parse_date(due_date) is None:
        msg = bot.send_message(
            message.chat.id,
            "⚠️ Неверный формат даты! Введи дату строго в виде ДД.ММ.ГГГГ (например: 25.12.2026):"
        )
        bot.register_next_step_handler(msg, process_date_step, subject, task)
        return

    add_deadline(message.from_user.id, subject, task, due_date)

    success_text = (
        "✅ Дедлайн успешно сохранен в базу данных!\n\n"
        f"📚 Предмет: {subject}\n"
        f"📝 Задача: {task}\n"
        f"📅 Сдать до: {due_date}"
    )
    bot.send_message(message.chat.id, success_text, reply_markup=get_main_menu())


# Вывод всех задач пользователя с кнопками выполнения
@bot.message_handler(func=lambda message: message.text == "📋 Мои дедлайны")
def list_deadlines(message):
    chat_mode_users.discard(message.from_user.id)
    text, inline_markup = format_deadlines_list(message.from_user.id)
    if not text:
        bot.send_message(
            message.chat.id,
            "📂 Список дедлайнов пуст. Нажми «➕ Добавить дедлайн», чтобы создать первую запись!",
            reply_markup=get_main_menu()
        )
        return

    bot.send_message(message.chat.id, text, reply_markup=inline_markup)


# Инструкция по кнопке «💻 Код-ревью»
@bot.message_handler(func=lambda message: message.text == "💻 Код-ревью")
def code_review_info(message):
    chat_mode_users.discard(message.from_user.id)
    text = (
        "💻 Режим предзащитного код-ревью\n\n"
        "Просто отправь мне файл с исходным кодом (документом, без сжатия).\n"
        "Поддерживаемые форматы: .py, .cpp, .c, .txt (до 100 КБ).\n\n"
        "Я проверю код на ошибки, оценю читаемость и подготовлю 3–5 вопросов к устной защите."
    )
    bot.send_message(message.chat.id, text, reply_markup=get_main_menu())


# Инструкция по кнопке «📸 Разбор по фото»
@bot.message_handler(func=lambda message: message.text == "📸 Разбор по фото")
def photo_solver_info(message):
    chat_mode_users.discard(message.from_user.id)
    text = (
        "📸 Режим пошагового разбора задач по фото\n\n"
        "Отправь фотографию условия задачи (обычным фото в чат). "
        "При желании добавь подпись, в чем именно возникла сложность.\n\n"
        "Я распознаю условие и составлю пошаговый алгоритм решения без выдачи готового ответа."
    )
    bot.send_message(message.chat.id, text, reply_markup=get_main_menu())


# Вход в режим мини-чата с ИИ
@bot.message_handler(func=lambda message: message.text == "💬 Чат с ИИ")
def start_ai_chat(message):
    user_id = message.from_user.id
    used = get_daily_chat_count(user_id, get_today_str())
    remaining = DAILY_CHAT_LIMIT - used

    if remaining <= 0:
        bot.send_message(
            message.chat.id,
            f"⏳ Дневной лимит общения в чате с ИИ ({DAILY_CHAT_LIMIT} запросов) на сегодня исчерпан.\n"
            "Лимит обновится завтра!",
            reply_markup=get_main_menu()
        )
        return

    chat_mode_users.add(user_id)
    bot.send_message(
        message.chat.id,
        f"💬 Режим чата с ИИ включен!\n"
        f"📊 Осталось запросов на сегодня: {remaining} из {DAILY_CHAT_LIMIT}.\n\n"
        "Напиши любой вопрос текстом. Чтобы вернуться в главное меню, нажми «🚪 Выйти из чата».",
        reply_markup=get_chat_menu()
    )


# Выход из режима чата с ИИ
@bot.message_handler(func=lambda message: message.text == "🚪 Выйти из чата")
def exit_ai_chat(message):
    chat_mode_users.discard(message.from_user.id)
    bot.send_message(
        message.chat.id,
        "👌 Ты вышел из чата с ИИ. Возвращаю главное меню.",
        reply_markup=get_main_menu()
    )


# Обработка нажатия Inline-кнопки «✅ Выполнить»
@bot.callback_query_handler(func=lambda call: call.data.startswith("done_"))
def handle_done_callback(call):
    deadline_id = int(call.data.split("_")[1])
    delete_deadline(deadline_id, call.from_user.id)
    bot.answer_callback_query(call.id, "✅ Задача отмечена выполненной!")

    text, inline_markup = format_deadlines_list(call.from_user.id)
    if text:
        bot.edit_message_text(
            text,
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=inline_markup
        )
    else:
        bot.edit_message_text(
            "🎉 Отлично! Все учебные дедлайны закрыты.",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id
        )


# Обработка файлов с исходным кодом для ИИ код-ревью
@bot.message_handler(content_types=["document"])
def handle_code_document(message):
    doc = message.document
    file_name = doc.file_name or ""

    if not file_name.lower().endswith(ALLOWED_EXTENSIONS):
        bot.send_message(
            message.chat.id,
            "⚠️ Неподдерживаемый формат файла. Отправь код в формате .py, .cpp, .c или .txt."
        )
        return

    if doc.file_size and doc.file_size > MAX_FILE_SIZE_BYTES:
        bot.send_message(
            message.chat.id,
            "⚠️ Файл слишком большой (максимум 100 КБ). Отправь один файл лабораторной работы."
        )
        return

    status_msg = bot.send_message(
        message.chat.id,
        f"⏳ Анализирую файл «{file_name}»... Это займет несколько секунд."
    )

    try:
        file_info = bot.get_file(doc.file_id)
        downloaded_bytes = bot.download_file(file_info.file_path)
        code_text = downloaded_bytes.decode("utf-8")
    except UnicodeDecodeError:
        bot.edit_message_text(
            "⚠️ Не удалось прочитать файл как текст UTF-8. Проверь кодировку файла.",
            message.chat.id,
            status_msg.message_id
        )
        return
    except Exception as error:
        bot.edit_message_text(
            f"⚠️ Ошибка загрузки файла из Telegram: {error}",
            message.chat.id,
            status_msg.message_id
        )
        return

    review_result = review_code(code_text, file_name)
    try:
        bot.delete_message(message.chat.id, status_msg.message_id)
    except Exception:
        pass

    send_long_message(message.chat.id, f"📝 Код-ревью файла «{file_name}»:\n\n{review_result}")


# Обработка фотографий задач для пошагового разбора
@bot.message_handler(content_types=["photo"])
def handle_task_photo(message):
    status_msg = bot.send_message(
        message.chat.id,
        "⏳ Разбираю задачу на фото... Это займет несколько секунд."
    )

    try:
        photo = message.photo[-1]
        file_info = bot.get_file(photo.file_id)
        image_bytes = bot.download_file(file_info.file_path)
    except Exception as error:
        bot.edit_message_text(
            f"⚠️ Ошибка загрузки фото из Telegram: {error}",
            message.chat.id,
            status_msg.message_id
        )
        return

    caption = message.caption or ""
    result = solve_task_from_photo(image_bytes, caption)

    try:
        bot.delete_message(message.chat.id, status_msg.message_id)
    except Exception:
        pass

    send_long_message(message.chat.id, f"📸 Пошаговый разбор задачи:\n\n{result}")


# Обработчик текстовых сообщений (мини-чат с ИИ или подсказка главного меню)
@bot.message_handler(content_types=["text"])
def handle_text(message):
    user_id = message.from_user.id

    if user_id not in chat_mode_users:
        bot.send_message(
            message.chat.id,
            "Пожалуйста, используй кнопки меню внизу экрана, отправь файл с кодом или фото задачи 🙂",
            reply_markup=get_main_menu()
        )
        return

    if message.text.strip() == "/cancel":
        chat_mode_users.discard(user_id)
        bot.send_message(
            message.chat.id,
            "👌 Чат с ИИ закрыт. Возвращаю главное меню.",
            reply_markup=get_main_menu()
        )
        return

    today_str = get_today_str()
    used = get_daily_chat_count(user_id, today_str)
    if used >= DAILY_CHAT_LIMIT:
        chat_mode_users.discard(user_id)
        bot.send_message(
            message.chat.id,
            f"⏳ Дневной лимит ({DAILY_CHAT_LIMIT} запросов) исчерпан. Новые запросы появятся завтра!",
            reply_markup=get_main_menu()
        )
        return

    status_msg = bot.send_message(message.chat.id, "⏳ Думаю над ответом...")
    success, answer = ask_ai_chat(message.text)

    try:
        bot.delete_message(message.chat.id, status_msg.message_id)
    except Exception:
        pass

    if not success:
        bot.send_message(message.chat.id, answer, reply_markup=get_chat_menu())
        return

    increment_daily_chat_count(user_id, today_str)
    remaining = DAILY_CHAT_LIMIT - (used + 1)

    if remaining > 0:
        footer = f"\n\n📊 Осталось запросов в чате на сегодня: {remaining} из {DAILY_CHAT_LIMIT}"
        send_long_message(message.chat.id, answer + footer, reply_markup=get_chat_menu())
    else:
        chat_mode_users.discard(user_id)
        footer = (
            f"\n\n📊 Лимит на сегодня исчерпан (0 из {DAILY_CHAT_LIMIT}). "
            "Чат с ИИ закрыт до завтра — возвращаю главное меню."
        )
        send_long_message(message.chat.id, answer + footer, reply_markup=get_main_menu())


if __name__ == "__main__":
    init_db()
    logging.info("StudyPulse Bot успешно запущен и ждет сообщений...")
    bot.infinity_polling()
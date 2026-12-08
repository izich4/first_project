from datetime import datetime, date
import telebot
from telebot import types
from ai_helper import review_code, solve_task_from_photo

from config import BOT_TOKEN
from database import init_db, add_deadline, get_user_deadlines, delete_deadline
from ai_helper import review_code

bot = telebot.TeleBot(BOT_TOKEN)

ALLOWED_EXTENSIONS = (".py", ".cpp", ".c", ".txt")
MAX_FILE_SIZE_BYTES = 100 * 1024


# Главное кнопочное меню
def get_main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn_add = types.KeyboardButton("➕ Добавить дедлайн")
    btn_list = types.KeyboardButton("📋 Мои дедлайны")
    btn_review = types.KeyboardButton("💻 Код-ревью")
    btn_help = types.KeyboardButton("ℹ️ Помощь")
    btn_take_photo = types.KeyboardButton("📸 Разбор по фото")
    markup.add(btn_add, btn_list)
    markup.add(btn_review, btn_help)
    markup.add(btn_take_photo)
    return markup


# Безопасная отправка длинных ответов (лимит Telegram — 4096 символов)
def send_long_message(chat_id, text, chunk_size=4000):
    for start in range(0, len(text), chunk_size):
        bot.send_message(chat_id, text[start:start + chunk_size])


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


# Преобразование строки ДД.ММ.ГГГГ в объект даты (или None при ошибке)
def parse_date(date_str):
    try:
        return datetime.strptime(date_str, "%d.%m.%Y").date()
    except ValueError:
        return None


# Расчет оставшихся дней и индикатора срочности
def get_deadline_status(due_date_str):
    due_date = parse_date(due_date_str)
    if due_date is None:
        return "⚠️ Некорректная дата"

    today = datetime.now().date()
    days_left = (due_date - today).days

    if days_left < 0:
        return f"⚫ Просрочено на {abs(days_left)} дн."
    elif days_left == 0:
        return "🔴 Сдать СЕГОДНЯ!"
    elif days_left <= 2:
        return f"🔴 Осталось {days_left} дн."
    elif days_left <= 7:
        return f"🟡 Осталось {days_left} дн."
    else:
        return f"🟢 Осталось {days_left} дн."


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
    user_name = message.from_user.first_name
    welcome_text = (
        f"Привет, {user_name}! 👋\n\n"
        "Я StudyPulse — интеллектуальный помощник студента в Telegram.\n"
        "Я помогаю отслеживать учебные дедлайны и проходить предзащитное код-ревью лабораторных работ.\n\n"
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
    help_text = (
        "ℹ️ Справка по боту StudyPulse:\n\n"
        "• «➕ Добавить дедлайн» — пошаговое добавление задачи (предмет, описание, дата в формате ДД.ММ.ГГГГ). "
        "Для отмены ввода отправь /cancel.\n"
        "• «📋 Мои дедлайны» — список задач по срочности (🔴/🟡/🟢) с закрытием в один клик через кнопки под сообщением.\n"
        "• «💻 Код-ревью» — отправь файл лабораторной работы (.py, .cpp, .c, .txt до 100 КБ), "
        "и бот проверит код на ошибки, оценит читаемость и подготовит 3–5 вопросов к устной защите.\n"
        "• /start — вернуть главное меню, если оно скрылось."
    )
    bot.send_message(message.chat.id, help_text, reply_markup=get_main_menu())


# Шаг 1: Начало диалога и запрос названия предмета
@bot.message_handler(func=lambda message: message.text == "➕ Добавить дедлайн")
def start_add_deadline(message):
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
    text, inline_markup = format_deadlines_list(message.from_user.id)
    if not text:
        bot.send_message(
            message.chat.id,
            "📂 Список дедлайнов пуст. Нажми «➕ Добавить дедлайн», чтобы создать первую запись!"
        )
        return

    bot.send_message(message.chat.id, text, reply_markup=inline_markup)


# Инструкция по кнопке «💻 Код-ревью»
@bot.message_handler(func=lambda message: message.text == "💻 Код-ревью")
def code_review_info(message):
    text = (
        "💻 Режим предзащитного код-ревью\n\n"
        "Просто отправь мне файл с исходным кодом (документом, без сжатия).\n"
        "Поддерживаемые форматы: .py, .cpp, .c, .txt (до 100 КБ).\n\n"
        "Я проверю код на ошибки, оценю читаемость и подготовлю 3–5 вопросов к устной защите."
    )
    bot.send_message(message.chat.id, text)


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

# Инструкция по кнопке «📸 Разбор по фото»
@bot.message_handler(func=lambda message: message.text == "📸 Разбор по фото")
def photo_solver_info(message):
    text = (
        "📸 Режим пошагового разбора задач по фото\n\n"
        "Отправь фотографию условия задачи (обычным фото в чат). "
        "При желании добавь подпись, в чем именно возникла сложность.\n\n"
        "Я распознаю условие и составлю пошаговый алгоритм решения без выдачи готового ответа."
    )
    bot.send_message(message.chat.id, text)


# Обработка входящих фотографий задач
@bot.message_handler(content_types=["photo"])
def handle_task_photo(message):
    status_msg = bot.send_message(
        message.chat.id,
        "⏳ Разбираю задачу на фото... Это займет несколько секунд."
    )

    try:
        # Берем фото максимального качества (последний элемент списка)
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

# Обработчик любого другого текста
@bot.message_handler(content_types=["text"])
def handle_unknown_text(message):
    bot.send_message(
        message.chat.id,
        "Пожалуйста, используй кнопки меню внизу экрана или отправь файл с кодом (.py, .cpp, .c, .txt) 🙂",
        reply_markup=get_main_menu()
    )


if __name__ == "__main__":
    init_db()
    print("StudyPulse Bot успешно запущен и ждет сообщений...")
    bot.infinity_polling()
from telebot import types


def get_main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn_add = types.KeyboardButton("➕ Добавить дедлайн")
    btn_list = types.KeyboardButton("📋 Мои дедлайны")
    btn_review = types.KeyboardButton("💻 Код-ревью")
    btn_photo = types.KeyboardButton("📸 Разбор по фото")
    btn_chat = types.KeyboardButton("💬 Чат с ИИ")
    btn_help = types.KeyboardButton("ℹ️ Помощь")
    markup.add(btn_add, btn_list)
    markup.add(btn_review, btn_photo)
    markup.add(btn_chat, btn_help)
    return markup


def get_chat_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(types.KeyboardButton("🚪 Выйти из чата"))
    return markup


def get_clear_confirm_markup():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_yes = types.InlineKeyboardButton("🗑 Да, удалить все", callback_data="confirm_clear")
    btn_no = types.InlineKeyboardButton("❌ Отмена", callback_data="cancel_clear")
    markup.add(btn_yes, btn_no)
    return markup
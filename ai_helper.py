from google import genai
from google.genai import types
from config import GEMINI_API_KEY, GEMINI_MODEL

client = genai.Client(api_key=GEMINI_API_KEY)


def review_code(code_text: str, filename: str) -> str:
    """Выполняет предзащитное код-ревью файла и формирует 3–5 вопросов к защите."""
    prompt = (
        f"Ты — опытный преподаватель программирования. Студент 1 курса прислал файл «{filename}» "
        "для предзащитного код-ревью.\n"
        "Сделай краткий и структурированный разбор на русском языке по трем пунктам:\n"
        "1. Ошибки и баги (синтаксические и логические, если они есть).\n"
        "2. Читаемость и стиль кода (имена переменных, структура, советы по улучшению).\n"
        "3. Вопросы к защите: напиши 3–5 вопросов, которые преподаватель может задать по этому коду.\n\n"
        "Не переписывай всю лабораторную работу за студента — только указывай на ошибки и давай подсказки.\n\n"
        f"Код файла:\n```\n{code_text}\n```"
    )
    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )
        return response.text or "⚠️ Модель вернула пустой ответ. Попробуй отправить файл еще раз."
    except Exception as error:
        return f"⚠️ Не удалось выполнить код-ревью: {error}"


def solve_task_from_photo(image_bytes: bytes, user_caption: str = "") -> str:
    """Формирует пошаговый алгоритм решения задачи по фото без выдачи готового ответа."""
    extra_note = f"\nУточнение от студента: {user_caption}" if user_caption else ""
    prompt = (
        "Ты — терпеливый ИИ-наставник для студентов технических специальностей.\n"
        "Изучи фотографию учебной задачи и помоги студенту разобраться в ходе решения на русском языке:\n"
        "1. Кратко перескажи условие задачи с фото (чтобы подтвердить, что текст и формулы поняты верно).\n"
        "2. Укажи, какие темы, формулы или алгоритмы понадобятся.\n"
        "3. Распиши понятный пошаговый план решения (Шаг 1, Шаг 2, Шаг 3...).\n\n"
        "ВАЖНО: не выдавай готовый финальный ответ или полностью написанную программу — "
        "твоя задача помочь студенту самостоятельно прийти к результату."
        f"{extra_note}"
    )
    try:
        image_part = types.Part.from_bytes(
            data=image_bytes,
            mime_type="image/jpeg"
        )
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[image_part, prompt]
        )
        return response.text or "⚠️ Не удалось разобрать задачу на фото. Попробуй сделать более четкий снимок."
    except Exception as error:
        return f"⚠️ Ошибка при разборе задачи по фото: {error}"


def ask_ai_chat(user_message: str) -> tuple[bool, str]:
    """Отправляет текстовый вопрос пользователя в ИИ-чат и возвращает (успех, ответ)."""
    prompt = (
        "Ты — дружелюбный ИИ-помощник студента в Telegram-боте StudyPulse. "
        "Отвечай на русском языке понятно, структурированно и по делу.\n\n"
        f"Сообщение пользователя: {user_message}"
    )
    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )
        if response.text:
            return True, response.text
        return False, "⚠️ Модель вернула пустой ответ. Попробуй переформулировать вопрос."
    except Exception as error:
        return False, f"⚠️ Ошибка обращения к ИИ: {error}"
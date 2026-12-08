from google import genai
from config import GEMINI_API_KEY, GEMINI_MODEL

client = genai.Client(api_key=GEMINI_API_KEY)


def review_code(code_text, filename):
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
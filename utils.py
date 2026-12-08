from datetime import datetime


def get_today_str():
    return datetime.now().strftime("%Y-%m-%d")


def parse_date(date_str):
    try:
        return datetime.strptime(date_str, "%d.%m.%Y").date()
    except ValueError:
        return None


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
"""Пользовательские исключения бота-ассистента."""


class HomeworkBotError(Exception):
    """Базовый класс для исключений бота."""


class EndpointUnavailableError(HomeworkBotError):
    """Эндпоинт API Практикум.Домашка недоступен или вернул ошибку."""

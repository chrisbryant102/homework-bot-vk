import logging
import os
import random
import sys
import time
from http import HTTPStatus

import requests
import vk_api
from dotenv import load_dotenv

load_dotenv()


PRACTICUM_TOKEN = os.getenv('PRACTICUM_TOKEN')
VK_TOKEN = os.getenv('VK_TOKEN')
VK_USER_ID = os.getenv('VK_USER_ID')

RETRY_PERIOD = 600
ENDPOINT = 'https://practicum.yandex.ru/api/user_api/homework_statuses/'
HEADERS = {'Authorization': f'OAuth {PRACTICUM_TOKEN}'}

TOKEN_NAMES = ('PRACTICUM_TOKEN', 'VK_TOKEN', 'VK_USER_ID')

HOMEWORK_VERDICTS = {
    'approved': 'Работа проверена: ревьюеру всё понравилось. Ура!',
    'reviewing': 'Работа взята на проверку ревьюером.',
    'rejected': 'Работа проверена: у ревьюера есть замечания.'
}

MISSING_TOKENS = 'Отсутствуют обязательные переменные окружения: {tokens}'
SEND_SUCCESS = 'Бот отправил сообщение "{message}"'
SEND_FAILURE = 'Сбой при отправке сообщения "{message}" в VK: {error}'
CONNECTION_ERROR = (
    'Эндпоинт недоступен. Ошибка подключения: {error}. '
    'url={url}, headers={headers}, params={params}'
)
BAD_STATUS = (
    'Эндпоинт недоступен. Код ответа API: {status_code}. '
    'url={url}, headers={headers}, params={params}'
)
API_ERROR = (
    'API сообщил об ошибке: {key}={value}. '
    'url={url}, headers={headers}, params={params}'
)
INVALID_RESPONSE_TYPE = (
    'Ответ API имеет некорректный тип: получен {type}, ожидался словарь.'
)
MISSING_HOMEWORKS_KEY = 'В ответе API отсутствует ожидаемый ключ `homeworks`.'
INVALID_HOMEWORKS_TYPE = (
    'Данные под ключом `homeworks` имеют некорректный тип: '
    'получен {type}, ожидался список.'
)
MISSING_HOMEWORK_NAME = (
    'В информации о домашней работе отсутствует ключ `homework_name`.'
)
MISSING_STATUS = 'В информации о домашней работе отсутствует ключ `status`.'
UNEXPECTED_STATUS = (
    'Неожиданный статус домашней работы в ответе API: `{status}`.'
)
STATUS_CHANGED = (
    'Изменился статус проверки работы "{homework_name}". {verdict}'
)
NO_NEW_STATUSES = 'Новых статусов домашних работ нет.'
PROGRAM_FAILURE = 'Сбой в работе программы: {error}'

logger = logging.getLogger(__name__)


def check_tokens():
    """Проверяет доступность обязательных переменных окружения."""
    missing_tokens = [name for name in TOKEN_NAMES if not globals()[name]]
    if missing_tokens:
        message = MISSING_TOKENS.format(tokens=missing_tokens)
        logger.critical(message)
        raise EnvironmentError(message)


def send_message(vk, message):
    """Отправляет сообщение в VK-чат, заданный VK_USER_ID.

    Возвращает True при успешной отправке и False при сбое.
    """
    try:
        vk.messages.send(
            user_id=VK_USER_ID,
            message=message,
            random_id=random.randint(1, 1_000_000_000)
        )
        logger.debug(SEND_SUCCESS.format(message=message))
        return True
    except Exception as error:
        logger.exception(SEND_FAILURE.format(message=message, error=error))
        return False


def get_api_answer(timestamp):
    """Делает запрос к эндпоинту API и возвращает ответ в виде словаря."""
    request_kwargs = dict(
        url=ENDPOINT, headers=HEADERS, params={'from_date': timestamp}
    )
    try:
        response = requests.get(**request_kwargs)
    except requests.RequestException as error:
        raise ConnectionError(
            CONNECTION_ERROR.format(error=error, **request_kwargs)
        )
    if response.status_code != HTTPStatus.OK:
        raise ConnectionError(
            BAD_STATUS.format(
                status_code=response.status_code, **request_kwargs
            )
        )
    data = response.json()
    for key in ('code', 'error'):
        if key in data:
            raise ConnectionError(
                API_ERROR.format(key=key, value=data[key], **request_kwargs)
            )
    return data


def check_response(response):
    """Проверяет ответ API на соответствие документации."""
    if not isinstance(response, dict):
        raise TypeError(INVALID_RESPONSE_TYPE.format(type=type(response)))
    if 'homeworks' not in response:
        raise KeyError(MISSING_HOMEWORKS_KEY)
    homeworks = response['homeworks']
    if not isinstance(homeworks, list):
        raise TypeError(INVALID_HOMEWORKS_TYPE.format(type=type(homeworks)))
    return homeworks


def parse_status(homework):
    """Извлекает статус конкретной домашней работы."""
    if 'homework_name' not in homework:
        raise KeyError(MISSING_HOMEWORK_NAME)
    if 'status' not in homework:
        raise KeyError(MISSING_STATUS)
    status = homework['status']
    if status not in HOMEWORK_VERDICTS:
        raise ValueError(UNEXPECTED_STATUS.format(status=status))
    return STATUS_CHANGED.format(
        homework_name=homework['homework_name'],
        verdict=HOMEWORK_VERDICTS[status]
    )


def main():
    """Основная логика работы бота."""
    check_tokens()

    vk = vk_api.VkApi(token=VK_TOKEN).get_api()
    timestamp = int(time.time())
    last_error_message = ''

    while True:
        try:
            response = get_api_answer(timestamp)
            homeworks = check_response(response)
            if homeworks:
                if send_message(vk, parse_status(homeworks[0])):
                    timestamp = response.get('current_date', timestamp)
            else:
                logger.debug(NO_NEW_STATUSES)
        except Exception as error:
            message = PROGRAM_FAILURE.format(error=error)
            logger.error(message)
            if message != last_error_message and send_message(vk, message):
                last_error_message = message
        time.sleep(RETRY_PERIOD)


if __name__ == '__main__':
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=(
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(f'{__file__}.log'),
        )
    )
    main()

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

MISSING_TOKENS_MESSAGE = (
    'Отсутствуют обязательные переменные окружения: {tokens}'
)
SEND_MESSAGE_SUCCESS_MESSAGE = 'Бот отправил сообщение "{message}"'
SEND_MESSAGE_FAILURE_MESSAGE = (
    'Сбой при отправке сообщения "{message}" в VK: {error}'
)
REQUEST_PARAMS_MESSAGE = 'url={url}, headers={headers}, params={params}'
REQUEST_CONNECTION_ERROR_MESSAGE = (
    'Эндпоинт недоступен. Ошибка подключения: {error}. '
    + REQUEST_PARAMS_MESSAGE
)
REQUEST_BAD_STATUS_MESSAGE = (
    'Эндпоинт недоступен. Код ответа API: {status_code}. '
    + REQUEST_PARAMS_MESSAGE
)
API_ERROR_MESSAGE = (
    'API сообщил об ошибке: {key}={value}. ' + REQUEST_PARAMS_MESSAGE
)
INVALID_RESPONSE_TYPE_MESSAGE = (
    'Ответ API имеет некорректный тип: получен {type}, ожидался словарь.'
)
MISSING_HOMEWORKS_KEY_MESSAGE = (
    'В ответе API отсутствует ожидаемый ключ `homeworks`.'
)
INVALID_HOMEWORKS_TYPE_MESSAGE = (
    'Данные под ключом `homeworks` имеют некорректный тип: '
    'получен {type}, ожидался список.'
)
MISSING_HOMEWORK_NAME_MESSAGE = (
    'В информации о домашней работе отсутствует ключ `homework_name`.'
)
MISSING_STATUS_MESSAGE = (
    'В информации о домашней работе отсутствует ключ `status`.'
)
UNEXPECTED_STATUS_MESSAGE = (
    'Неожиданный статус домашней работы в ответе API: `{status}`.'
)
STATUS_CHANGED_MESSAGE = (
    'Изменился статус проверки работы "{homework_name}". {verdict}'
)
NO_NEW_STATUSES_MESSAGE = 'Новых статусов домашних работ нет.'
PROGRAM_FAILURE_MESSAGE = 'Сбой в работе программы: {error}'

LOG_FILE = __file__ + '.log'

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=(
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE),
    )
)
logger = logging.getLogger(__name__)


def check_tokens():
    """Проверяет доступность обязательных переменных окружения."""
    missing_tokens = [name for name in TOKEN_NAMES if not globals()[name]]
    if missing_tokens:
        message = MISSING_TOKENS_MESSAGE.format(tokens=missing_tokens)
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
        logger.debug(SEND_MESSAGE_SUCCESS_MESSAGE.format(message=message))
        return True
    except Exception as error:
        logger.exception(
            SEND_MESSAGE_FAILURE_MESSAGE.format(message=message, error=error)
        )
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
            REQUEST_CONNECTION_ERROR_MESSAGE.format(
                error=error, **request_kwargs
            )
        )
    if response.status_code != HTTPStatus.OK:
        raise requests.HTTPError(
            REQUEST_BAD_STATUS_MESSAGE.format(
                status_code=response.status_code, **request_kwargs
            )
        )
    data = response.json()
    for key in ('code', 'error'):
        if key in data:
            raise ValueError(
                API_ERROR_MESSAGE.format(
                    key=key, value=data[key], **request_kwargs
                )
            )
    return data


def check_response(response):
    """Проверяет ответ API на соответствие документации."""
    if not isinstance(response, dict):
        raise TypeError(
            INVALID_RESPONSE_TYPE_MESSAGE.format(type=type(response))
        )
    if 'homeworks' not in response:
        raise KeyError(MISSING_HOMEWORKS_KEY_MESSAGE)
    homeworks = response['homeworks']
    if not isinstance(homeworks, list):
        raise TypeError(
            INVALID_HOMEWORKS_TYPE_MESSAGE.format(type=type(homeworks))
        )
    return homeworks


def parse_status(homework):
    """Извлекает статус конкретной домашней работы."""
    if 'homework_name' not in homework:
        raise KeyError(MISSING_HOMEWORK_NAME_MESSAGE)
    if 'status' not in homework:
        raise KeyError(MISSING_STATUS_MESSAGE)
    status = homework['status']
    if status not in HOMEWORK_VERDICTS:
        raise ValueError(UNEXPECTED_STATUS_MESSAGE.format(status=status))
    return STATUS_CHANGED_MESSAGE.format(
        homework_name=homework['homework_name'],
        verdict=HOMEWORK_VERDICTS[status]
    )


def main():
    """Основная логика работы бота."""
    try:
        check_tokens()
    except EnvironmentError:
        return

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
                logger.debug(NO_NEW_STATUSES_MESSAGE)
                timestamp = response.get('current_date', timestamp)
        except Exception as error:
            message = PROGRAM_FAILURE_MESSAGE.format(error=error)
            logger.error(message)
            if message != last_error_message and send_message(vk, message):
                last_error_message = message
        time.sleep(RETRY_PERIOD)


if __name__ == '__main__':
    main()

import logging
import os
import random
import sys
import time
from http import HTTPStatus

import requests
import vk_api
from dotenv import load_dotenv

import exceptions

load_dotenv()


PRACTICUM_TOKEN = os.getenv('PRACTICUM_TOKEN')
VK_TOKEN = os.getenv('VK_TOKEN')
VK_USER_ID = os.getenv('VK_USER_ID')

RETRY_PERIOD = 600
ENDPOINT = 'https://practicum.yandex.ru/api/user_api/homework_statuses/'
HEADERS = {'Authorization': f'OAuth {PRACTICUM_TOKEN}'}


HOMEWORK_VERDICTS = {
    'approved': 'Работа проверена: ревьюеру всё понравилось. Ура!',
    'reviewing': 'Работа взята на проверку ревьюером.',
    'rejected': 'Работа проверена: у ревьюера есть замечания.'
}

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(
    logging.Formatter('%(asctime)s [%(levelname)s] %(message)s')
)
logger.addHandler(handler)


def check_tokens():
    """Проверяет доступность обязательных переменных окружения."""
    tokens = (
        ('PRACTICUM_TOKEN', PRACTICUM_TOKEN),
        ('VK_TOKEN', VK_TOKEN),
        ('VK_USER_ID', VK_USER_ID),
    )
    missing_tokens = [name for name, value in tokens if not value]
    for name in missing_tokens:
        logger.critical(
            f"Отсутствует обязательная переменная окружения: '{name}'"
        )
    return not missing_tokens


def send_message(vk, message):
    """Отправляет сообщение в VK-чат, заданный VK_USER_ID."""
    try:
        vk.messages.send(
            user_id=VK_USER_ID,
            message=message,
            random_id=random.randint(1, 1_000_000_000)
        )
    except Exception as error:
        logger.error(f'Сбой при отправке сообщения в VK: {error}')
    else:
        logger.debug(f'Бот отправил сообщение "{message}"')


def get_api_answer(timestamp):
    """Делает запрос к эндпоинту API и возвращает ответ в виде словаря."""
    params = {'from_date': timestamp}
    try:
        response = requests.get(ENDPOINT, headers=HEADERS, params=params)
    except requests.RequestException as error:
        raise exceptions.EndpointUnavailableError(
            f'Эндпоинт {ENDPOINT} недоступен. Ошибка подключения: {error}'
        )
    if response.status_code != HTTPStatus.OK:
        raise exceptions.EndpointUnavailableError(
            f'Эндпоинт {ENDPOINT} недоступен. '
            f'Код ответа API: {response.status_code}'
        )
    return response.json()


def check_response(response):
    """Проверяет ответ API на соответствие документации."""
    if not isinstance(response, dict):
        raise TypeError(
            'Ответ API имеет некорректный тип: получен '
            f'{type(response)}, ожидался словарь.'
        )
    if 'homeworks' not in response:
        raise KeyError(
            'В ответе API отсутствует ожидаемый ключ `homeworks`.'
        )
    if 'current_date' not in response:
        raise KeyError(
            'В ответе API отсутствует ожидаемый ключ `current_date`.'
        )
    homeworks = response['homeworks']
    if not isinstance(homeworks, list):
        raise TypeError(
            'Данные под ключом `homeworks` имеют некорректный тип: '
            f'получен {type(homeworks)}, ожидался список.'
        )
    return homeworks


def parse_status(homework):
    """Извлекает статус конкретной домашней работы."""
    if 'homework_name' not in homework:
        raise KeyError(
            'В информации о домашней работе отсутствует ключ '
            '`homework_name`.'
        )
    homework_name = homework['homework_name']
    if 'status' not in homework:
        raise KeyError(
            'В информации о домашней работе отсутствует ключ `status`.'
        )
    status = homework['status']
    if status not in HOMEWORK_VERDICTS:
        raise ValueError(
            f'Неожиданный статус домашней работы в ответе API: `{status}`.'
        )
    verdict = HOMEWORK_VERDICTS[status]

    return f'Изменился статус проверки работы "{homework_name}". {verdict}'


def main():
    """Основная логика работы бота."""
    if not check_tokens():
        sys.exit('Программа принудительно остановлена.')

    vk_session = vk_api.VkApi(token=VK_TOKEN)
    vk = vk_session.get_api()
    timestamp = int(time.time())
    last_error_message = ''

    while True:
        try:
            response = get_api_answer(timestamp)
            homeworks = check_response(response)
            if homeworks:
                send_message(vk, parse_status(homeworks[0]))
            else:
                logger.debug('Новых статусов домашних работ нет.')
            timestamp = response.get('current_date', timestamp)
        except Exception as error:
            message = f'Сбой в работе программы: {error}'
            logger.error(message)
            if message != last_error_message:
                send_message(vk, message)
                last_error_message = message
        time.sleep(RETRY_PERIOD)


if __name__ == '__main__':
    main()

# VK-бот для уведомлений о проверке работ

Бот запрашивает статусы работ в Яндекс Практикуме и отправляет уведомления в личные сообщения ВКонтакте.

## Возможности

- Автоматический опрос API каждые 10 минут.
- Отправка уведомлений во ВКонтакте при изменении статуса работы.
- Проверка корректности ответов API.
- Обработка исключений и сетевых ошибок.
- Логирование событий.
- Защита от повторной отправки одинаковых сообщений об ошибках.

## Поддерживаемые статусы

| Статус | Описание |
|--------|----------|
| `reviewing` | Работа взята на проверку |
| `approved` | Работа принята |
| `rejected` | Получены замечания ревьюера |

## Технологии

- Python
- Requests
- VK API
- python-dotenv
- logging
- pytest
- Flake8

## Установка и запуск

### 1. Клонирование репозитория

```bash
git clone https://github.com/chrisbryant102/homework-bot-vk.git
cd homework-bot-vk
```

### 2. Создание виртуального окружения

```bash
python -m venv .venv
```

Windows (Git Bash):

```bash
source .venv/Scripts/activate
```

Linux / macOS:

```bash
source .venv/bin/activate
```

### 3. Установка зависимостей

```bash
python -m pip install -r requirements.txt
```

### 4. Настройка переменных окружения

Создайте файл `.env` в корневой директории проекта.

```dotenv
PRACTICUM_TOKEN=
VK_TOKEN=
VK_USER_ID=
```

| Переменная | Назначение |
|------------|------------|
| `PRACTICUM_TOKEN` | Токен API Яндекс Практикума |
| `VK_TOKEN` | Токен доступа VK API |
| `VK_USER_ID` | Идентификатор получателя уведомлений |

### 5. Запуск бота

```bash
python homework.py
```

## Тестирование

Запуск автоматизированных тестов:

```bash
python -m pytest
```

Проверка качества кода:

```bash
python -m flake8 homework.py exceptions.py
```

## Автор

**Ильдус Рысаев**

- [GitHub](https://github.com/chrisbryant102)
- [Telegram](https://t.me/ildus_r)

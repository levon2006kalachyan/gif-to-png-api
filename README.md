# GIF to PNG API

Курсовая работа по разработке веб-приложения с HTTP API для асинхронного преобразования изображений из формата GIF в PNG.

**Вариант №3.**

Проект реализован на Python и включает консольный конвертер изображений, HTTP API, асинхронную обработку задач, реляционную базу данных SQLite и автоматизированное тестирование.

## Технологии

- Python 3.11
- Pillow — обработка изображений
- `http.server` — HTTP-сервер
- XML — формат запросов и ответов API
- HTTP Basic Authentication — авторизация
- `threading` и `subprocess` — асинхронное выполнение задач
- SQLite — реляционная база данных
- SQLAlchemy — объектно-реляционное отображение (ORM)
- pytest — автоматизированное тестирование
- Hypothesis — генерация тестовых сценариев и Model-Based Testing
- coverage.py — анализ покрытия кода тестами

## Этап 1. Консольная утилита

Разработана консольная программа для преобразования GIF-изображений в PNG.

### Возможности

- Чтение путей к файлам через стандартный ввод.
- Преобразование GIF в PNG с помощью Pillow.
- Сохранение PNG-файлов на диск.
- Обработка ошибок входных данных.
- Поддержка прозрачности изображений.
- Преобразование первого кадра анимированного GIF.

### Запуск конвертера

```powershell
python -m src.converter
```

Программа последовательно запрашивает путь к исходному GIF-файлу и путь для сохранения PNG.

### Генерация примеров

```powershell
python examples/generate_examples.py
```

## Этап 2. HTTP API

Реализован HTTP API на основе `BaseHTTPRequestHandler` и `ThreadingHTTPServer`.

API поддерживает:

- HTTP-методы GET, POST и PATCH.
- Передачу параметров через строку запроса и путь.
- XML-тела запросов для изменения записей.
- XML-ответы сервера.
- Авторизацию HTTP Basic Authentication.
- Создание и изменение сессий.
- Создание и изменение инструкций преобразования.
- Асинхронную обработку задач через `threading` и `subprocess`.
- Получение информации о результатах преобразования.
- Формирование отчётов.

### Маршруты HTTP API

| Метод | Маршрут | Назначение |
|---|---|---|
| POST | `/api/session-add` | Создание сессии |
| GET | `/api/session-scan` | Получение списка сессий |
| GET | `/api/session-single` | Получение сессии по ID |
| PATCH | `/api/session-edit/:id` | Изменение сессии |
| POST | `/api/instruction-add` | Создание инструкции |
| GET | `/api/instruction-scan/:session` | Список инструкций сессии |
| GET | `/api/instruction-single` | Получение инструкции по ID |
| PATCH | `/api/instruction-edit/:id` | Изменение инструкции |
| GET | `/api/completion-scan/:instruction` | Список результатов инструкции |
| GET | `/api/completion-single` | Получение результата по ID |
| GET | `/api/report-scan` | Формирование отчёта |

Дополнительно реализован маршрут `GET /api/health` для проверки работоспособности сервера.

### Асинхронное преобразование

При создании инструкции сервер регистрирует задачу и запускает фоновый поток обработки.

Фоновый обработчик вызывает консольный конвертер через `subprocess`.

Задача может находиться в одном из следующих состояний:

- `pending` — ожидает выполнения;
- `running` — выполняется;
- `completed` — успешно завершена;
- `failed` — завершилась с ошибкой.

Информация о выполнении сохраняется в таблице Completion.

### API-клиент

В проекте реализован Python-клиент `APIClient`, позволяющий обращаться к HTTP API программно.

## Этап 3. SQLite и SQLAlchemy

Реализован постоянный слой хранения данных на основе реляционной СУБД SQLite.

Для работы с базой данных используется ORM SQLAlchemy.

### Структура базы данных

В базе данных предусмотрены три связанные таблицы.

**Session**

Хранит информацию о пользовательских сессиях:

- `id`
- `timestamp`
- `locale`
- `user_agent`

**Instruction**

Хранит инструкции преобразования:

- `id`
- `timestamp`
- `argument`
- `session`
- `tags`

**Completion**

Хранит результаты выполнения инструкций:

- `id`
- `timestamp`
- `result`
- `stage`
- `failure`
- `instruction`
- `cache_hit`
- `duration`

Связи между таблицами реализованы с использованием внешних ключей.

### Возможности SQLite-хранилища

- Создание записей.
- Получение отдельных записей.
- Поиск и получение списков записей.
- Изменение существующих записей.
- Сохранение данных между перезапусками приложения.
- Поддержка связей между таблицами.
- Формирование отчётов с использованием SQL-запросов.

HTTP API использует `SQLiteStorage` в качестве постоянного хранилища данных.

### Формирование отчёта

Маршрут `/api/report-scan` формирует отчёт по инструкциям за последние шесть минут.

В отчёт включаются:

- продолжительность выполнения (`duration`);
- результат преобразования (`result`);
- теги инструкции (`tags`).

Для формирования отчёта используются данные связанных таблиц Instruction и Completion.

## Установка проекта

Клонирование репозитория:

```powershell
git clone https://github.com/levon2006kalachyan/gif-to-png-api.git
cd gif-to-png-api
```

Создание виртуального окружения:

```powershell
python -m venv .venv
```

Активация виртуального окружения в PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Установка зависимостей:

```powershell
python -m pip install -r requirements.txt
```

## Запуск HTTP-сервера

```powershell
python -m src.api.server --username admin --password admin123
```

По умолчанию сервер запускается по адресу:

`http://127.0.0.1:8765`

При необходимости можно указать адрес и порт через параметры `--host` и `--port`.

Для запуска без реального преобразования файлов предусмотрен тестовый режим:

```powershell
python -m src.api.server --username admin --password admin123 --test-mode
```

Указанные учётные данные приведены только для локального примера запуска.

### Пример HTTP-запроса

Создание новой сессии:

```powershell
curl.exe -i -u admin:admin123 -X POST "http://127.0.0.1:8765/api/session-add?locale=ru&user_agent=VSCode"
```

Получение списка сессий:

```powershell
curl.exe -i -u admin:admin123 "http://127.0.0.1:8765/api/session-scan"
```

Получение сессии по идентификатору:

```powershell
curl.exe -i -u admin:admin123 "http://127.0.0.1:8765/api/session-single?id=1"
```

## Автоматизированное тестирование

В проекте используются pytest, Hypothesis и coverage.py.

Реализованы:

- Модульные тесты конвертера GIF → PNG.
- Тесты операций хранилища в памяти.
- Тесты SQLite-хранилища.
- Тесты HTTP API.
- Проверки авторизации и обработки ошибок.
- Тесты фонового обработчика преобразований.
- Model-Based Testing HTTP API с использованием Hypothesis.
- Stateful-тестирование HTTP API с SQLite.

### Запуск всех тестов

```powershell
python -m pytest -q
```

### Stateful-тестирование HTTP API с SQLite

```powershell
python -m pytest tests/test_api_sqlite_stateful.py -v
```

### Проверка покрытия кода

```powershell
python -m coverage erase
python -m coverage run --branch -m pytest
python -m coverage report -m
```

Генерация HTML-отчёта:

```powershell
python -m coverage html
start htmlcov/index.html
```

### Результаты тестирования

На момент завершения третьего этапа:

- **52 теста успешно пройдены.**
- **92% — общее покрытие кода тестами**, включая анализ ветвлений.
- Реализовано тестирование HTTP API с SQLite на основе Hypothesis.
- Проверена стабильность тестов при трёх последовательных запусках.

Показатели покрытия могут изменяться при добавлении новых тестов и изменении исходного кода.

## Результат

В рамках курсовой работы выполнены все три этапа:

1. Разработана консольная утилита преобразования GIF в PNG.
2. Реализован HTTP API с авторизацией, асинхронной обработкой задач и автоматизированным тестированием.
3. Подключена реляционная база данных SQLite через SQLAlchemy и проведено Model-Based Testing HTTP API.

Исходный код проекта и тесты размещены в GitHub-репозитории.

## Stage 1: Asynchronous computations

The HTTP API saves instructions in SQLite.
A separate background process performs conversions.

1. Selects unfinished instructions with timestamp > checked.
2. Sets triggered to the current time.
3. Processes instructions sequentially using the CLI.
4. Saves results as Completion records.
5. Updates checked to triggered.
6. Waits N minutes when no tasks are available.

### Server startup

```powershell
python -m src.api.server --host 127.0.0.1 --port 8765 --username admin --password admin123 --interval 0.1 --db practice3.db
```

The --interval argument specifies N in minutes.
The execution journal is stored in journal.log.

Demonstration: [Stage 1 report](docs/stage1-demonstration.md).


## Stage 2: Asynchronous SSE client

The API provides an SSE endpoint:

    GET /api/instruction-events/{id}

Content-Type: text/event-stream

The server streams pending, completed and failed statuses.
Heartbeat comments keep the connection active.

APIClient.execute_async creates an instruction,
waits for SSE events and returns the Completion record.

```python
import asyncio
from src.api.client import APIClient

async def main():
    client = APIClient()
    session = client.post_session_add()
    session_id = int(session['data']['id'])
    result = await client.execute_async(
        session_id,
        'examples/red_square.gif',
        'stage-2',
    )
    print(result)

asyncio.run(main())
```

Demonstration: [Stage 2 report](docs/stage2-demonstration.md).

## Stage 3: Integration testing

The project includes integration tests for the asynchronous
HTTP API using APIClient.execute_async.

Testing results:

- 140 passed tests.
- 100% statement coverage.
- 100% branch coverage.
- 906 covered statements.
- 232 covered branches.

Run tests and generate coverage reports:

    python -m coverage erase
    python -m coverage run -m pytest -q
    python -m coverage combine
    python -m coverage report -m
    python -m coverage html

The HTML coverage report is located at htmlcov/index.html.

Detailed results: [Stage 3 testing report](docs/stage3-testing.md).

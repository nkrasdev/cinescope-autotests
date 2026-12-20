# Cinescope Autotests

[![CI](https://github.com/nkrasdev/cinescope-autotests/actions/workflows/ci.yml/badge.svg)](https://github.com/nkrasdev/cinescope-autotests/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.13%2B-blue?logo=python)](https://www.python.org/)
[![Ruff](https://img.shields.io/badge/lint-ruff-000000?logo=ruff)](https://github.com/astral-sh/ruff)
[![ty](https://img.shields.io/badge/type%20checked-ty-blue)](https://docs.astral.sh/ty/)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://pre-commit.com/)

Автотесты API и UI для сервиса Cinescope.

Для проверки фреймворка без стенда запустите `make ci-local`. Для проверки самого сервиса настройте `.env` и запустите `make test-api` или `make test-ui`.

## Содержание

- [Технологии](#технологии)
- [Требования](#требования)
- [Быстрый старт](#быстрый-старт)
- [Запуск тестов](#запуск-тестов)
- [Проверки качества](#проверки-качества)
- [Allure и отчёты](#allure-и-отчёты)
- [CI Pipeline](#ci-pipeline)
- [Структура проекта](#структура-проекта)
- [Соглашения](#соглашения)
- [Известные дефекты стенда](#известные-дефекты-стенда)

## Технологии

- `pytest` — test runner
- `pytest-playwright` — UI тесты
- `requests` — HTTP-клиент
- `pydantic` / `pydantic-settings` — валидация и конфигурация
- `ruff` — линтинг и форматирование
- `ty` — статическая типизация
- `bandit` — security checks
- `pytest-cov` / `pytest-xdist` — coverage и параллельный запуск
- `pre-commit` — локальные хуки качества

## Требования

- Python `3.13+`
- `uv`
- Node.js (только для локального просмотра Allure отчёта)

## Быстрый старт

### 1. Установка зависимостей

```bash
make install
# или
uv sync --dev
```

### 2. Настройка окружения

```bash
cp .env.example .env
```

Минимальные переменные в `.env`:

- `BASE_URL`
- `BASE_UI_URL`
- `BASE_AUTH_URL`
- `BASE_PAYMENT_URL`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`

### 3. Установка pre-commit хуков

```bash
make pre-commit-install
```

### 4. (Опционально) установка браузера для UI

```bash
make install-playwright
```

## Запуск тестов

API, UI, smoke и полный набор запускаются параллельно через `pytest-xdist`. Сценарии, которые изменяют общее
состояние identity, каталога или платежей, автоматически закрепляются за соответствующей `xdist_group`.

Каждый тест получает маркер слоя автоматически: `ui` (проставлен в UI-классах), `api` (всё в `tests/api`)
и `unit` (остальное — офлайн-тесты самого фреймворка, им не нужен стенд).

### Unit (без стенда)

```bash
make unit-tests
```

### API

```bash
make test-api
```

### UI

```bash
make test-ui
```

### Все тесты

```bash
make test-all
```

### Smoke

```bash
make test-smoke
```

### Явный параллельный запуск API

```bash
make test-parallel
```

### Покрытие

```bash
make test-cov
make test-cov-ui
```

## Проверки качества

```bash
make lint           # ruff check
make format         # ruff format
make format-check   # ruff format --check
make type-check     # ty check
make security       # bandit
make check-all      # lint + format-check + type-check + security
make check-fixtures # план фикстур и подписи Allure без запросов к стенду
```

Запуск всех pre-commit хуков вручную:

```bash
make pre-commit-run
# или
uv run pre-commit run --all-files
```

Локальный прогон, приближенный к CI:

```bash
make ci-local
```

## Allure и отчёты

При каждом запуске pytest очищает `allure-results/` и записывает туда результаты текущего прогона.
Чтобы сохранить результаты API и UI вместе, используйте `make test-all`. Для отдельных прогонов можно задать
разные каталоги с помощью `--alluredir`.

### Как подписать сценарий

В разделе Suites тесты сгруппированы по слою (API, UI, Unit). Для сценариев API и UI название группы внутри слоя
берётся из `@allure.feature`. Название сценария, описание и важность задаёт `@allure_test_details`.

```python
@allure_test_details(
    story="Данные фильма",
    title="API отклоняет создание фильма без поля {missing_field}",
    description="API возвращает 400 и называет пропущенное поле.",
)
@pytest.mark.parametrize("missing_field", ["name", "description", "price", "location", "genreId"])
```

- В `story` укажите общую тему для связанных сценариев.
- В `title` назовите ожидаемое поведение. Для каждого варианта добавьте различающий параметр, например
  `{missing_field}`. В отчёт попадёт «API отклоняет создание фильма без поля price».
- В `description` уточните условие или результат одним абзацем. Действия опишите в `allure.step`,
  например «Запросить профиль» или «Сверить ID фильма».
- По умолчанию тест получает `NORMAL`. Указывайте `severity` явно, когда нужен другой уровень.

`make check-fixtures` проверяет заголовки с подставленными параметрами, описания и метки до запуска тестов.
Команда сообщает о повторяющихся названиях в пределах одного слоя и браузера.

### Логи и вложения

Контроллер пишет в `logs/tests.log`, каждый воркер xdist пишет в свой файл `logs/tests-gw<N>.log`.
В HTTP-логах и вложениях клиента скрыты пароли, токены, email в полях и путях запросов, заголовки
`Authorization` и `Cookie`. Не передавайте пароли в параметрах pytest. Перед публикацией проверяйте скриншоты и трейсы.

UI-прогоны (`make test-ui`, CI) сохраняют артефакты упавших тестов: скриншот в `logs/screenshots/` и в Allure,
Playwright-трейс и скриншот в `test-results/`. Трейс открывается командой
`uv run playwright show-trace test-results/<тест>/trace.zip`.

Локальный просмотр:

```bash
allure serve allure-results
# или
npx allure serve allure-results
```

Coverage-отчёты:

- `htmlcov/index.html`
- `coverage.xml`

## CI Pipeline

GitHub Actions (`.github/workflows/ci.yml`) запускает:

1. `Quality gate` запускает Ruff, `ty`, Bandit, проверку фикстур и подписей Allure, затем unit-тесты
2. `API tests`: параллельные API-тесты с coverage после успешного quality gate
3. `UI tests`: параллельные Playwright-тесты после успешного quality gate

Особенности:

- окружение устанавливается из `uv.lock`, кэш `uv` переиспользуется между запусками
- API/UI тесты не запускаются для PR из форков и Dependabot, где GitHub не передаёт secrets
- отсутствие обязательных secrets во внутренних запусках завершает job с понятной ошибкой
- устаревший запуск для той же ветки или PR автоматически отменяется
- coverage, Allure, логи и Playwright-артефакты сохраняются на 7 дней, в том числе после падения тестов

## Структура проекта

```text
.
├── tests/
│   ├── api/                # API тесты
│   ├── ui/                 # UI тесты, UI-фикстуры (conftest.py)
│   │   └── pages/          # Page Object Model
│   ├── clients/            # API-клиенты
│   ├── constants/          # эндпоинты, тестовая карта, таймауты
│   ├── models/             # Pydantic модели
│   ├── request/            # HTTP/request layer (ретраи, логирование, Allure)
│   ├── utils/              # фабрики данных, очистка ресурсов, ассерты, маскирование
│   └── conftest.py         # общие фикстуры и pytest hooks
├── .github/workflows/ci.yml
├── pyproject.toml
├── Makefile
└── README.md
```

## Соглашения

- **Данные.** Тест создаёт свои данные сам (пользователь, фильм, жанр) и удаляет их через фабрики; на общем
  стенде нельзя опираться на чужие записи. Имена содержат случайный суффикс — названия фильмов и жанров уникальны.
- **Ошибки API.** Проверяется статус-код (`assert_error_response`). Текст ошибки сверяется только там, где его
  формирует валидация запроса: сообщения сервиса фильмов отличаются между репликами стенда.
- **Логин в фикстурах** повторяется при ответе 5xx: сервис авторизации изредка отвечает 500 на одновременные входы.
  Тесты самого логина вызывают `auth_api.login` напрямую, без повторов.
- HTTP-клиент повторяет запросы GET, HEAD, OPTIONS, PUT и DELETE при сетевых ошибках и ответах 502–504.
  POST и PATCH он отправляет один раз. После сбоя шлюза сервер уже мог принять платёж или создать запись.
- **UI.** Страницы открываются через `BasePage.open`, который ждёт гидрации React: клик по серверной разметке до
  гидрации отправляет форму нативным GET-запросом с полями в URL. Локаторы — по `data-qa-id` и ролям.
- **`xfail(strict=True)`** ставится только на подтверждённый дефект продукта, причина описывает фактическое
  поведение. Когда дефект исправят, тест упадёт как XPASS — это сигнал убрать маркер.
- **Тестовая карта.** Платёжный сервис стенда одобряет единственную карту (`tests/constants/payment_data.py`,
  срок `12/25`); любая другая дата отклоняется как `INVALID_CARD`.

## Известные дефекты стенда

Для известных дефектов есть тесты с `xfail(strict=True)`.

| Область | Дефект |
| --- | --- |
| API auth | Вход пользователя с `verified=false` разрешён |
| API users | `GET /user/{id}` для несуществующего пользователя отвечает 200 с пустым телом |
| API users | `DELETE /user/{id}` удаляет запись, но возвращает пустой ответ 200. По Swagger в ответе должен быть профиль |
| API users | `PATCH /user/{id}` с корректными полями для неизвестного ID возвращает 400 вместо 404 |
| API users | `GET /user/me` и `GET /user` отдают хэш пароля |
| API movies | `GET /movies/{id}` с нечисловым ID отвечает 500 |
| API reviews | Оценка вне диапазона 1–5 принимается; `hide` отвечает 200, но отзыв остаётся виден гостю |
| UI auth | После 401 на входе и 409 на регистрации форма не показывает ошибку и остаётся заблокированной |
| UI auth | Под полем ФИО выводится ошибка поля email |
| UI главная | «Последние фильмы» берутся из кэша: список устарел и содержит удалённые фильмы |
| UI каталог | Ссылки пагинации сбрасывают фильтры и сортировку |
| UI фильм | Страница несуществующего фильма падает с «Application error» |
| UI оплата | Нельзя выбрать год одобряемой карты; для пустых полей показываются «Required» / «Expected number, received nan» |

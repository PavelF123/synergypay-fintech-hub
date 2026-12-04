# SynergyPay FinTech Hub

Full-stack веб\-приложение для процессинга платёжных транзакций, ведения мультивалютных счетов (`RUB`, `USD`, `EUR`) и автоматизированного антифрод-мониторинга (скоринг операций с учётом требований 115-ФЗ).

Проект разработан в рамках производственной (эксплуатационной) практики на факультете информационных технологий АНО ВО «Московский университет «Синергия» (направление `02.03.03 Математическое обеспечение и администрирование информационных систем`, профиль `Разработка программного обеспечения (Full-stack разработка)`).

## Технологический стек

- **Backend:** Python 3.11+, FastAPI, Pydantic v2, Uvicorn  
- **Database:** SQLite (режим `WAL`, транзакции `BEGIN IMMEDIATE`, точная денежная арифметика `Decimal` в минорных единицах)  
- **Frontend:** HTML5, CSS3, Vanilla ES6+ JavaScript, встроенная спецификация OpenAPI (`/docs`)  
- **Testing & DevOps:** Pytest, FastAPI TestClient, Docker, Docker Compose

## Ключевые возможности

1. **Управление счетами:** открытие счетов в `RUB`, `USD`, `EUR` с контролем остатка и защитой от овердрафта. При первом запуске автоматически создаются демонстрационные счета.  
2. **Процессинг переводов:** ACID-транзакции с расчётом комиссии (`0.5%`), автоматической кросс-валютной конвертацией и ключами идемпотентности (`Idempotency-Key`) для исключения повторных списаний.  
3. **Антифрод-модуль (AML / 115-ФЗ):** оценка рисков в реальном времени (`risk_score`), перевод подозрительных или пороговых операций (`>= 600 000 RUB`) в статус `PENDING_REVIEW` / `REJECTED`.  
4. **Аудит и наблюдаемость:** сквозной идентификатор трассировки `X-Request-ID`, замер времени ответа `X-Process-Time-Ms` и журнал безопасности (`audit_logs`).

## Структура проекта

```
synergypay-fintech-hub/
├── app/
│   ├── __init__.py
│   ├── database.py          # Подключение к SQLite (WAL), инициализация схемы и демо-данных
│   ├── main.py              # Точка входа FastAPI, middleware трассировки и маршруты API
│   ├── schemas.py           # Pydantic-модели валидации запросов и ответов
│   └── services.py          # Бизнес-логика счетов, переводов, конвертации и антифрода
├── static/
│   └── index.html           # Одностраничный веб-интерфейс (SPA)
├── tests/
│   └── test_fintech_api.py  # Модульные и интеграционные тесты
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Быстрый запуск локально

### Windows (PowerShell / CMD)

```powershell
# 1. Создание виртуального окружения
py -m venv .venv

# 2. Установка зависимостей
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Запуск веб-сервера
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

&nbsp;

### Linux / macOS

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Запуск через Docker Compose

```sh
docker compose up --build
```

После запуска откройте в браузере:

- **Веб-интерфейс:** `http://127.0.0.1:8000`  
- **Документация Swagger UI:** `http://127.0.0.1:8000/docs`

## Основные эндпоинты API

- `GET /api/health` — проверка состояния сервиса  
- `GET /api/accounts` — список открытых счетов  
- `POST /api/accounts` — открытие нового счёта (`RUB`, `USD`, `EUR`)  
- `POST /api/deposits` — пополнение счёта  
- `POST /api/transfers` — выполнение межсчётного перевода с антифрод-проверкой  
- `GET /api/transactions` — реестр транзакций и скоринговых оценок  
- `GET /api/analytics` — сводная ликвидность по валютам и статистика операций  
- `GET /api/audit-logs` — журнал аудита безопасности

## Запуск автотестов

### Windows (PowerShell / CMD)

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

&nbsp;

### Linux / macOS

```sh
pytest -v
```

&nbsp;
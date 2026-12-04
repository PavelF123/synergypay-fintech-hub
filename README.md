# SynergyPay FinTech Hub

Full-stack веб-приложение для процессинга платёжных транзакций, ведения мультивалютных счетов (`RUB`, `USD`, `EUR`) и автоматизированного антифрод-мониторинга (скоринг операций согласно требованиям 115-ФЗ).

Проект разработан в рамках производственной (эксплуатационной) практики на факультете информационных технологий АНО ВО «Московский университет «Синергия» (направление `02.03.03 Математическое обеспечение и администрирование информационных систем`, профиль `Разработка программного обеспечения (Full-stack разработка)`).

## Технологический стек
- **Backend:** Python 3.11+, FastAPI, Pydantic v2, Uvicorn
- **Database:** SQLite (режим `WAL`, транзакции `BEGIN IMMEDIATE`, точная денежная арифметика `Decimal` в минорных единицах)
- **Frontend:** HTML5, CSS3, Vanilla ES6+ JavaScript, встроенная документация OpenAPI (`/docs`)
- **Testing & DevOps:** Pytest, FastAPI TestClient, Docker, Docker Compose

## Структура проекта
```text
synergypay-fintech-hub/
├── app/
│   ├── __init__.py
│   ├── database.py          # Инициализация SQLite (WAL), транзакции BEGIN IMMEDIATE, seed-данные
│   ├── main.py              # Точка входа FastAPI, middleware трассировки и маршруты API
│   ├── schemas.py           # Pydantic-схемы валидации запросов и ответов
│   └── services.py          # Бизнес-логика переводов, конвертации валют, антифрод-скоринга и аудита
├── static/
│   └── index.html           # Одностраничный веб-интерфейс панели управления
├── tests/
│   └── test_fintech_api.py  # Модульные и интеграционные автотесты
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Ключевые возможности
1. **Управление счетами:** открытие счетов в `RUB`, `USD`, `EUR` с контролем баланса и защитой от овердрафта. При первом старте автоматически создаются 4 демонстрационных счёта.
2. **Процессинг переводов:** ACID-транзакции с расчётом комиссии (`0.5%`), автоматической кросс-валютной конвертацией и ключами идемпотентности (`Idempotency-Key`) для исключения повторных списаний.
3. **Антифрод-модуль (AML / 115-ФЗ):** оценка рисков в реальном времени (`risk_score`), перевод пороговых или подозрительных операций (`>= 600 000 RUB`) в статус `PENDING_REVIEW` / `REJECTED`.
4. **Аудит и наблюдаемость:** сквозной идентификатор трассировки `X-Request-ID`, замер времени ответа `X-Process-Time-Ms` и журнал событий `audit_logs`.

## Локальный запуск

### 1. Клонирование репозитория
```bash
git clone https://github.com/PavelF123/synergypay-fintech-hub.git
cd synergypay-fintech-hub
```

### 2. Запуск через Python (Windows PowerShell / CMD)
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 3. Запуск через Python (Linux / macOS)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 4. Запуск через Docker Compose
```bash
docker compose up --build
```

После запуска приложение доступно по адресам:
- **Веб-интерфейс:** `http://127.0.0.1:8000`
- **Документация Swagger UI:** `http://127.0.0.1:8000/docs`

## Основные эндпоинты REST API
- `GET /api/health` — проверка состояния сервиса
- `GET /api/accounts` — список открытых счетов и текущих балансов
- `POST /api/accounts` — открытие нового расчётного счёта (`RUB`, `USD`, `EUR`)
- `POST /api/deposits` — пополнение счёта
- `POST /api/transfers` — межсчётный перевод с комиссией `0.5%`, автоконвертацией и антифрод-проверкой
- `GET /api/transactions` — реестр транзакций с результатами скоринга
- `GET /api/analytics` — сводная ликвидность по валютам и статистика операций
- `GET /api/audit-logs` — журнал аудита событий безопасности

## Запуск автотестов

### Windows (PowerShell / CMD)
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Linux / macOS
```bash
pytest -v
```

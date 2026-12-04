import time
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.schemas import AccountCreate, AccountOut, TransferCreate, DepositCreate, TransactionOut
from app import services


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="SynergyPay FinTech Hub",
    description="Full-stack система процессинга платёжных транзакций, мультивалютных счетов и антифрод-мониторинга",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def add_observability_headers(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
    return response


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse("static/index.html")


@app.get("/api/health", tags=["System"])
def health_check():
    return {"status": "ok", "service": "SynergyPay FinTech Hub", "version": "1.0.0"}


@app.get("/api/accounts", response_model=list[AccountOut], tags=["Accounts"])
def get_accounts():
    return services.list_accounts()


@app.post("/api/accounts", response_model=AccountOut, status_code=201, tags=["Accounts"])
def open_account(payload: AccountCreate):
    return services.create_account(payload)


@app.post("/api/deposits", response_model=TransactionOut, status_code=201, tags=["Transactions"])
def deposit(payload: DepositCreate):
    return services.deposit_funds(payload)


@app.post("/api/transfers", response_model=TransactionOut, status_code=201, tags=["Transactions"])
def transfer(payload: TransferCreate):
    return services.execute_transfer(payload)


@app.get("/api/transactions", response_model=list[TransactionOut], tags=["Transactions"])
def get_transactions(limit: int = 50):
    return services.list_transactions(limit=limit)


@app.get("/api/analytics", tags=["Analytics"])
def analytics():
    return services.get_analytics_summary()


@app.get("/api/audit-logs", tags=["Security & Audit"])
def audit_logs(limit: int = 30):
    return services.list_audit_logs(limit=limit)

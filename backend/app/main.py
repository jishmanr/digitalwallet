import logging
import threading

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import AUTO_SEED, CORS_ORIGINS
from .routers import admin, auth, customer, merchant

log = logging.getLogger("wallet")
app = FastAPI(
    title="Digital Wallet & Settlement Simulator API",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)

# Lazy one-time DB init: works on a long-running server and on serverless cold starts alike.
_init_lock = threading.Lock()
_initialised = False


@app.middleware("http")
async def ensure_db(request: Request, call_next):
    global _initialised
    if (
        AUTO_SEED
        and not _initialised
        and request.url.path.startswith("/api/")
        and request.method != "OPTIONS"
    ):
        with _init_lock:
            if not _initialised:
                from .seed import init_db

                init_db()
                _initialised = True
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    msgs = []
    for e in exc.errors():
        field = ".".join(str(p) for p in e.get("loc", []) if p not in ("body", "query", "header"))
        msg = str(e.get("msg", "Invalid value")).removeprefix("Value error, ")
        msgs.append(f"{field}: {msg}" if field and field != "amount" else msg)
    return JSONResponse(status_code=422, content={"detail": "; ".join(msgs) or "Invalid request"})


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("Unhandled error", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/health")
def health():
    return {"status": "ok"}


for r in (auth.router, customer.router, merchant.router, admin.router):
    app.include_router(r)

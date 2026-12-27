import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import db
from .ai.router import is_configured
from .config import get_config
from .routes import auth, conversations, experimenter, reading_list, recommendations
from .settings_store import get_secret

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
# These log full request URLs, which can hold a key or a reader's book titles.
for _name in ("httpx", "httpx2", "google_genai"):
    logging.getLogger(_name).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.migrate()
    if get_config().storage_is_temporary:
        logging.getLogger("resonate").error(
            "No Railway volume is attached. Accounts and conversations will be LOST at the next"
            " deploy. Attach a volume with the mount path /data."
        )
    db.fail_interrupted_jobs()
    yield


_docs = None if get_config().is_production else "/api/docs"
app = FastAPI(
    title="Resonate API",
    lifespan=lifespan,
    docs_url=_docs,
    redoc_url=None,
    openapi_url="/api/openapi.json" if _docs else None,
)


@app.middleware("http")
async def protect(request: Request, call_next):
    # Only JSON may change data: browsers cannot send that cross-site without
    # permission, which together with SameSite cookies blocks forged requests.
    if request.method in ("POST", "PUT", "PATCH") and not request.headers.get(
        "content-type", ""
    ).startswith("application/json"):
        return JSONResponse({"detail": "Please send JSON."}, status_code=415)
    response = await call_next(request)
    # Vercel's CDN sits in front of this API. Nothing here may be cached there.
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["CDN-Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, error: RequestValidationError):
    """One readable sentence instead of FastAPI's list of objects."""
    first = error.errors()[0]
    field = str(first["loc"][-1]).replace("_", " ")
    message = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{field.capitalize()}: {message}"}, status_code=422)


@app.get("/api/health", tags=["status"])
def health():
    with db.read() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/status", tags=["status"])
def status():
    return {
        "demo": get_config().demo_mode,
        "ai_ready": is_configured(),
        "signup_open": bool(get_secret("signup")),
    }


for module in (auth, conversations, recommendations, reading_list, experimenter):
    app.include_router(module.router)

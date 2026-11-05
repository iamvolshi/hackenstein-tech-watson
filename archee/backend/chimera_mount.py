"""CHIMERA sub-app mount for ARCHEngine.

Mounts CHIMERA Studio at /chimera with adjusted static/template paths.
Configures identity middleware and filesystem persistence.
"""
import os
import sys
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

# Use local copy of CHIMERA in backend/chimera_app
CHIMERA_ROOT = Path(__file__).parent / "chimera_app"
if str(CHIMERA_ROOT) not in sys.path:
    sys.path.insert(0, str(CHIMERA_ROOT))

from app.config import DATA_DIR, STATIC_DIR
from app.identity.dev_provider import DevIdentityProvider
from app.identity.middleware import IdentityMiddleware
from app.interview.engine import InterviewEngine
from app.repositories.cartridge_repository import CartridgeRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.storage import FilesystemStorage
from app.routes import api, web
from app.services.authoring_workflow import AuthoringWorkflow
from app.services.cartridge_service import CartridgeService
from app.templating import env as chimera_env

BASE_PATH = "/chimera"

# --- Bootstrap persistence layer ---
_storage = FilesystemStorage(DATA_DIR)
_engine = InterviewEngine()
_session_repo = SessionRepository(_storage, _engine)
_cartridge_repo = CartridgeRepository(_storage)
_cartridge_svc = CartridgeService(repo=_cartridge_repo)
_workflow = AuthoringWorkflow(
    interview_engine=_engine,
    cartridge_service=_cartridge_svc,
    session_repo=_session_repo,
)

# --- App setup ---
chimera_subapp = FastAPI(title="CHIMERA Studio", version="1.0.0")
chimera_subapp.state.workflow = _workflow

# --- Identity middleware ---
_identity_secret = os.environ.get("CHIMERA_IDENTITY_SECRET")
_provider = DevIdentityProvider(secret=_identity_secret)
chimera_subapp.add_middleware(IdentityMiddleware, provider=_provider)

chimera_subapp.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static",
)

chimera_subapp.include_router(web.router)
chimera_subapp.include_router(api.router)


def _is_api_path(path: str) -> bool:
    return "/api/" in path


@chimera_subapp.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if _is_api_path(request.url.path):
        detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
        return JSONResponse(status_code=exc.status_code, content=detail)
    template = chimera_env.get_template("studio/error.html")
    html = template.render(
        request=request,
        status_code=exc.status_code,
        message=str(exc.detail),
        current_route=request.url.path,
        base_path=BASE_PATH,
    )
    return HTMLResponse(html, status_code=exc.status_code)


@chimera_subapp.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    import traceback
    traceback.print_exc()
    if _is_api_path(request.url.path):
        return JSONResponse(
            status_code=500,
            content={"error": "INTERNAL_ERROR", "message": "An unexpected error occurred."},
        )
    template = chimera_env.get_template("studio/error.html")
    html = template.render(
        request=request,
        status_code=500,
        message="An unexpected system error occurred. Please try again.",
        current_route=request.url.path,
        base_path=BASE_PATH,
    )
    return HTMLResponse(html, status_code=500)


# Override url_for to include base path for static assets
def chimera_url_for(_name: str, *, path: str) -> str:
    return f"{BASE_PATH}/static/{path}"

chimera_env.globals["url_for"] = chimera_url_for

# Add base_path to all template contexts via middleware
@chimera_subapp.middleware("http")
async def add_base_path(request: Request, call_next):
    request.state.base_path = BASE_PATH
    response = await call_next(request)
    return response

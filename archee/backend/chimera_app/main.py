from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import STATIC_DIR
from app.routes import api, web
from app.templating import env

app = FastAPI(title="CHIMERA Studio", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(web.router)
app.include_router(api.router)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api/"):
        return exc
    template = env.get_template("studio/error.html")
    html = template.render(
        request=request,
        status_code=exc.status_code,
        message=str(exc.detail),
        current_route=request.url.path,
    )
    return HTMLResponse(html, status_code=exc.status_code)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    if request.url.path.startswith("/api/"):
        raise exc
    template = env.get_template("studio/error.html")
    html = template.render(
        request=request,
        status_code=500,
        message="An unexpected system error occurred. Please try again.",
        current_route=request.url.path,
    )
    return HTMLResponse(html, status_code=500)

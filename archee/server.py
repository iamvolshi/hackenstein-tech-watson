from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from backend.arche.ARCHEngine import ARCHEngine
from backend.arche.public_routes import (
    get_public_boot,
    post_public_select_persona,
    post_public_chat,
    post_public_empty_input,
)
from backend.chimera_mount import chimera_subapp

app = FastAPI(title="ARCHEngine", version="0.1.0")
engine = ARCHEngine()
engine.boot()

app.mount("/chimera", chimera_subapp)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok", "engine": "ARCHEngine", "booted": engine.booted}

@app.get("/public/boot")
def public_boot():
    return get_public_boot(engine)

@app.post("/public/select-persona")
async def select_persona(request: Request):
    body = await request.json()
    return post_public_select_persona(engine, body)

@app.post("/public/chat")
async def chat(request: Request):
    body = await request.json()
    return post_public_chat(engine, body)

@app.post("/public/empty-input")
async def empty_input(request: Request):
    body = await request.json()
    return post_public_empty_input(engine, body)

frontend_dist = Path(__file__).parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")

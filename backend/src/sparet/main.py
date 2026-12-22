"""HTTP and WebSocket endpoints."""

import asyncio
import io
import logging
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from urllib.parse import quote, urlsplit

import segno
from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    FastAPI,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import Settings
from .engine import GameError, start_game
from .hub import Connection, Hub
from .media import MAX_FILE, MAX_IMPORT, Media, MediaError, export_game, import_game
from .models import Game, game_problems, media_names
from .sample import sample_archive
from .store import LOGIN_LIFETIME, Store, hash_token

log = logging.getLogger("uvicorn.error")
COOKIE = "sparet_host"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    ),
}


class Login(BaseModel):
    pin: Annotated[str, Field(max_length=100)]


class Join(BaseModel):
    pin: Annotated[str, Field(max_length=10)]
    name: Annotated[str, Field(max_length=100)]


class StartGame(BaseModel):
    game_id: str


class App:
    """Everything the endpoints share."""

    def __init__(self, settings: Settings):
        self.settings = settings
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.store = Store(settings.data_dir / "sparet.db")
        self.media = Media(settings.data_dir / "media")
        self.hub = Hub(self.store, settings.public_url)
        self.host_pin = settings.host_pin or self.store.host_pin()
        self.login_lock = asyncio.Lock()

    def prepare(self) -> None:
        if not self.store.get("sample_added"):
            self.store.save_game(import_game(sample_archive(), self.media))
            self.store.set("sample_added", "1")
        used = {name for game in self.store.games() for name in media_names(game)}
        if self.hub.live:
            used |= media_names(self.hub.live.game)
        self.media.remove_unused(used)


def get_app(request: Request) -> App:
    return request.app.state.sparet


AppDep = Annotated[App, Depends(get_app)]


def require_host(app: AppDep, sparet_host: Annotated[str | None, Cookie()] = None) -> None:
    if not app.store.is_host(sparet_host):
        raise HTTPException(401, "Logga in som värd först.")


public = APIRouter(prefix="/api")
host = APIRouter(prefix="/api", dependencies=[Depends(require_host)])


# --- open to everyone on the network -----------------------------------------------


@public.get("/health")
def health() -> dict:
    return {"ok": True}


@public.post("/join")
async def join(body: Join, app: AppDep) -> dict:
    live = app.hub.live
    if live is None:
        raise GameError("Inget spel är igång ännu.")
    if not secrets.compare_digest(body.pin.strip().encode(), live.pin.encode()):
        raise GameError("Fel PIN-kod. Koden står på tv:n.")
    token = secrets.token_urlsafe(24)
    live.join(body.name, hash_token(token))
    app.hub.changed()
    return {"token": token}


@public.get("/qr.svg")
async def qr(app: AppDep) -> Response:
    if not app.hub.join_url:
        raise HTTPException(404)
    buffer = io.BytesIO()
    segno.make(app.hub.join_url, error="m").save(
        buffer, kind="svg", border=2, dark="#1d1710", light="#f4ead2", omitsize=True
    )
    headers = {"Cache-Control": "no-store"}
    return Response(buffer.getvalue(), media_type="image/svg+xml", headers=headers)


# --- host --------------------------------------------------------------------------


@public.post("/host/login")
async def login(body: Login, app: AppDep, request: Request, response: Response) -> dict:
    # One attempt at a time and a pause after each miss makes guessing hopeless. Counting
    # per address doesn't work, since Docker makes every phone look like the same one.
    async with app.login_lock:
        if not secrets.compare_digest(body.pin.strip().encode(), app.host_pin.encode()):
            await asyncio.sleep(0.7)
            raise HTTPException(401, "Fel värdkod.")
    response.set_cookie(
        COOKIE,
        app.store.create_login(),
        max_age=LOGIN_LIFETIME,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
    return {"ok": True}


@public.post("/host/logout")
async def logout(
    app: AppDep, response: Response, sparet_host: Annotated[str | None, Cookie()] = None
) -> dict:
    if sparet_host:
        app.store.delete_login(sparet_host)
    response.delete_cookie(COOKIE)
    return {"ok": True}


@host.get("/host/me")
async def me() -> dict:
    return {"ok": True}


def summary(game: Game) -> dict:
    return {
        "id": game.id,
        "title": game.title,
        "rounds": [round_.kind for round_ in game.rounds],
        "problems": game_problems(game),
    }


def find_game(app: App, game_id: str) -> Game:
    game = app.store.game(game_id)
    if game is None:
        raise HTTPException(404, "Spelet finns inte.")
    return game


@host.get("/games")
async def list_games(app: AppDep) -> list[dict]:
    return [summary(game) for game in app.store.games()]


@host.post("/games")
async def create_game(app: AppDep) -> dict:
    game = Game(title="Nytt spel")
    app.store.save_game(game)
    return summary(game)


@host.get("/games/{game_id}")
async def read_game(game_id: str, app: AppDep) -> Game:
    return find_game(app, game_id)


@host.put("/games/{game_id}")
async def save_game(game_id: str, game: Game, app: AppDep) -> dict:
    find_game(app, game_id)
    if game.id != game_id:
        raise HTTPException(400, "Fel spel.")
    if any(app.media.path(name) is None for name in media_names(game)):
        raise HTTPException(400, "En bild eller ljudfil finns inte längre. Ladda upp den igen.")
    app.store.save_game(game)
    return summary(game)


@host.delete("/games/{game_id}")
async def delete_game(game_id: str, app: AppDep) -> dict:
    app.store.delete_game(game_id)
    return {"ok": True}


@host.get("/games/{game_id}/export")
def export(game_id: str, app: AppDep) -> Response:
    game = find_game(app, game_id)
    name = re.sub(r"[^\w -]", "", game.title).strip() or "spel"
    disposition = (
        f"attachment; filename=\"spel.sparet.zip\"; filename*=UTF-8''{quote(name)}.sparet.zip"
    )
    return Response(
        export_game(game, app.media),
        media_type="application/zip",
        headers={"Content-Disposition": disposition},
    )


@host.post("/import")
def import_(app: AppDep, file: Annotated[UploadFile, File()]) -> dict:
    if (file.size or 0) > MAX_IMPORT:
        raise MediaError("Spelfilen är för stor.")
    game = import_game(file.file.read(), app.media)
    app.store.save_game(game)
    return summary(game)


@host.post("/media")
def upload(app: AppDep, file: Annotated[UploadFile, File()]) -> dict:
    return {"name": app.media.save(file.file.read(MAX_FILE + 1))}


@host.post("/live")
async def start(body: StartGame, app: AppDep) -> dict:
    app.hub.set_live(start_game(find_game(app, body.game_id)))
    return {"ok": True}


@host.delete("/live")
async def stop(app: AppDep) -> dict:
    app.hub.set_live(None)
    return {"ok": True}


# --- live updates ------------------------------------------------------------------


async def websocket(socket: WebSocket) -> None:
    app: App = socket.app.state.sparet
    # Browsers let any website open a socket here, so check who is asking.
    origin = socket.headers.get("origin")
    if origin and urlsplit(origin).netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return
    await socket.accept()
    try:
        hello = await asyncio.wait_for(socket.receive_json(), timeout=10)
        role, token = hello.get("role"), hello.get("token")
    except (TimeoutError, WebSocketDisconnect, RuntimeError, ValueError, AttributeError, KeyError):
        return
    if role == "host":
        cookie = socket.cookies.get(COOKIE)
        if not app.store.is_host(cookie):
            await socket.close(code=4401)
            return
        await app.hub.serve(Connection(socket, "host"), lambda: app.store.is_host(cookie))
    elif role == "team" and isinstance(token, str):
        await app.hub.serve(Connection(socket, "team", hash_token(token)), lambda: True)
    elif role == "tv":
        await app.hub.serve(Connection(socket, "tv"), lambda: True)
    else:
        await socket.close(code=1008)


# --- files -------------------------------------------------------------------------


def add_frontend(api: FastAPI, static: Path) -> None:
    api.mount("/assets", StaticFiles(directory=static / "assets"), name="assets")

    @api.get("/{path:path}", include_in_schema=False)
    def page(path: str) -> Response:
        if path.startswith(("api/", "media/")):
            raise HTTPException(404)
        file = (static / path).resolve()
        if path and file.is_relative_to(static.resolve()) and file.is_file():
            return FileResponse(file)
        return FileResponse(static / "index.html", headers={"Cache-Control": "no-cache"})


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(api: FastAPI):
        app = App(settings)
        app.prepare()
        api.state.sparet = app
        app.hub.start()
        if not settings.host_pin:
            log.info("Host code: %s", app.host_pin)
        log.info("Address for phones: %s", settings.public_url or "not set, see the host view")
        yield
        app.hub.stop()
        app.store.close()

    api = FastAPI(title="På spåret", lifespan=lifespan, docs_url=None, redoc_url=None)

    @api.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @api.exception_handler(GameError)
    @api.exception_handler(MediaError)
    async def show_error(_: Request, error: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=400)

    @api.get("/media/{name}")
    def media_file(name: str, app: AppDep) -> FileResponse:
        path = app.media.path(name)
        if path is None:
            raise HTTPException(404)
        return FileResponse(path, headers={"Cache-Control": "private, max-age=86400"})

    api.include_router(public)
    api.include_router(host)
    api.add_api_websocket_route("/ws", websocket)
    if settings.static_dir:
        add_frontend(api, settings.static_dir)
    return api

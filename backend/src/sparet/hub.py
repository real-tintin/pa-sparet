"""The running game and everybody connected to it."""

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import WebSocket, WebSocketDisconnect

from .engine import GameError, Live
from .store import Store
from .views import host_view, team_view, tv_view

log = logging.getLogger("uvicorn.error")

# Phones send what has been typed when the clock hits zero. Leave time for it to arrive.
DEADLINE_GRACE = 1.5
MAX_CONNECTIONS = 60

Role = Literal["tv", "team", "host"]


class Connection:
    """One screen. It always gets the latest state, however slow its network is."""

    def __init__(self, socket: WebSocket, role: Role, token_hash: str | None = None):
        self.socket = socket
        self.role = role
        self.token_hash = token_hash
        self.dirty = asyncio.Event()
        self.dirty.set()
        self.lock = asyncio.Lock()

    async def send(self, message: dict[str, Any]) -> None:
        async with self.lock:
            await self.socket.send_json(message)


class Hub:
    def __init__(self, store: Store, public_url: str | None):
        self.store = store
        self.public_url = public_url
        self.live: Live | None = store.load_live()
        self.connections: set[Connection] = set()
        self._timer: asyncio.Task | None = None

    # --- state ---------------------------------------------------------------------

    @property
    def base_url(self) -> str | None:
        return (self.live.base_url if self.live else None) or self.public_url

    @property
    def join_url(self) -> str | None:
        return f"{self.base_url}/play?pin={self.live.pin}" if self.live and self.base_url else None

    def set_live(self, live: Live | None) -> None:
        self.live = live
        self.changed()

    def require_live(self) -> Live:
        if self.live is None:
            raise GameError("Inget spel är igång.")
        return self.live

    def changed(self) -> None:
        """Save first, then tell everyone, so a crash never loses something people saw."""
        self.store.save_live(self.live)
        self._set_timer()
        self.refresh()

    def refresh(self) -> None:
        for connection in self.connections:
            connection.dirty.set()

    def _set_timer(self) -> None:
        if self._timer:
            self._timer.cancel()
            self._timer = None
        if self.live and self.live.deadline is not None:
            self._timer = asyncio.create_task(self._go_on_at_deadline(self.live.step))

    async def _go_on_at_deadline(self, step: str) -> None:
        live = self.live
        await asyncio.sleep(max(0, live.deadline + DEADLINE_GRACE - time.time()))
        if self.live is live and live.step == step:
            self._timer = None  # this task must not cancel itself
            live.next(time.time())
            self.changed()

    def start(self) -> None:
        self._set_timer()

    def stop(self) -> None:
        if self._timer:
            self._timer.cancel()

    # --- screens -------------------------------------------------------------------

    def team_id(self, token_hash: str | None) -> str | None:
        if self.live and token_hash:
            for team in self.live.teams:
                if team.token_hash == token_hash:
                    return team.id
        return None

    def view(self, connection: Connection) -> dict[str, Any] | None:
        if self.live is None:
            return None
        online = {self.team_id(c.token_hash) for c in self.connections if c.role == "team"}
        connected = {team_id for team_id in online if team_id}
        match connection.role:
            case "tv":
                return tv_view(self.live, connected, self.join_url)
            case "host":
                tv_count = sum(c.role == "tv" for c in self.connections)
                return host_view(self.live, connected, self.join_url, tv_count)
            case "team":
                team_id = self.team_id(connection.token_hash)
                return team_view(self.live, connected, team_id) if team_id else None

    async def _send_updates(self, connection: Connection) -> None:
        while True:
            await connection.dirty.wait()
            connection.dirty.clear()
            await connection.send(
                {"type": "state", "now": time.time(), "view": self.view(connection)}
            )

    async def serve(self, connection: Connection, still_allowed: Callable[[], bool]) -> None:
        if len(self.connections) >= MAX_CONNECTIONS:
            await connection.socket.close(code=1013)
            return
        self.connections.add(connection)
        self.refresh()
        sender = asyncio.create_task(self._send_updates(connection))
        try:
            while True:
                message = await connection.socket.receive_json()
                if not still_allowed():
                    await connection.socket.close(code=4401)
                    return
                reply: dict[str, Any] = {"type": "reply", "id": message.get("id"), "error": None}
                try:
                    self._act(connection, message)
                except GameError as error:
                    reply["error"] = str(error)
                except (KeyError, TypeError, ValueError, AttributeError):
                    log.warning("Malformed message from %s screen", connection.role)
                    reply["error"] = "Något gick fel. Försök igen."
                await connection.send(reply)
        except (WebSocketDisconnect, RuntimeError, ValueError, AttributeError):
            pass  # gone, or not speaking our protocol
        finally:
            # Tell the others first: cleaning up after a lost connection may fail.
            self.connections.discard(connection)
            self.refresh()
            sender.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await sender
            with contextlib.suppress(Exception):
                await connection.socket.close()

    # --- actions -------------------------------------------------------------------

    def _act(self, connection: Connection, message: dict[str, Any]) -> None:
        live = self.require_live()
        action = str(message["action"])
        if connection.role == "team":
            team_id = self.team_id(connection.token_hash)
            if team_id is None:
                raise GameError("Telefonen hör inte till något lag längre.")
            self._team_action(live, team_id, action, message)
        elif connection.role == "host":
            self._host_action(live, action, message)
        else:
            raise GameError("Den här skärmen kan inte styra spelet.")
        self.changed()

    def _team_action(self, live: Live, team_id: str, action: str, message: dict) -> None:
        match action:
            case "brake":
                live.brake(team_id, time.time())
            case "horn":
                live.choose_horn(team_id, str(message["horn"]))
            case "answer":
                # An answer typed for one question must not land on the next.
                if message["step"] != live.step:
                    raise GameError("Frågan är stängd.")
                texts = [str(text) for text in message["texts"]]
                live.answer(team_id, *texts, now=time.time())
            case _:
                raise ValueError(action)

    def _host_action(self, live: Live, action: str, message: dict) -> None:
        match action:
            case "next" | "skip_round" | "end_journey":
                if message["step"] != live.step:
                    raise GameError("Spelet hann ändras. Titta igen innan du går vidare.")
                if action == "next":
                    live.next(time.time())
                elif action == "skip_round":
                    live.skip_round()
                else:
                    live.end_journey_early()
            case "release_brake":
                live.release_brake(time.time())
            case "judge":
                live.judge(
                    str(message["team_id"]), message["correct"] is True, int(message["part"])
                )
            case "adjust":
                reason = str(message.get("reason", ""))
                live.adjust(str(message["team_id"]), int(message["points"]), reason)
            case "remove_team":
                live.remove_team(str(message["team_id"]), time.time())
            case "release_phone":
                live.release_phone(str(message["team_id"]))
            case "play_audio":
                live.play_audio()
            case "stop_audio":
                live.stop_audio()
            case "set_base_url":
                live.base_url = clean_base_url(str(message["url"]))
            case _:
                raise ValueError(action)


def clean_base_url(url: str) -> str | None:
    """Accept what people type, for example "192.168.1.20" or "192.168.1.20:8000"."""
    url = url.strip().rstrip("/")
    if not url:
        return None
    if "://" not in url:
        url = f"http://{url}"
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise GameError("Adressen är inte giltig.") from None
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
        raise GameError("Adressen är inte giltig.")
    if port is None and parts.scheme == "http":
        port = 8000
    return f"{parts.scheme}://{parts.hostname}" + (f":{port}" if port else "")

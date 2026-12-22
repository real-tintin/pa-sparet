"""Saved games and the running game, in one SQLite file."""

import hashlib
import secrets
import sqlite3
import time
from pathlib import Path

from .engine import Live
from .models import Game

SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, data TEXT NOT NULL, updated REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS host_logins (token_hash TEXT PRIMARY KEY, created REAL NOT NULL);
"""

LOGIN_LIFETIME = 30 * 24 * 3600


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode = WAL")
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    # --- games ---------------------------------------------------------------------

    def games(self) -> list[Game]:
        rows = self.db.execute("SELECT data FROM games ORDER BY updated DESC")
        return [Game.model_validate_json(data) for (data,) in rows]

    def game(self, game_id: str) -> Game | None:
        row = self.db.execute("SELECT data FROM games WHERE id = ?", (game_id,)).fetchone()
        return Game.model_validate_json(row[0]) if row else None

    def save_game(self, game: Game) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO games VALUES (?, ?, ?, ?)",
            (game.id, game.title, game.model_dump_json(), time.time()),
        )

    def delete_game(self, game_id: str) -> None:
        self.db.execute("DELETE FROM games WHERE id = ?", (game_id,))

    # --- settings and the running game ---------------------------------------------

    def get(self, key: str) -> str | None:
        row = self.db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def set(self, key: str, value: str | None) -> None:
        if value is None:
            self.db.execute("DELETE FROM settings WHERE key = ?", (key,))
        else:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, value))

    def load_live(self) -> Live | None:
        data = self.get("live")
        return Live.model_validate_json(data) if data else None

    def save_live(self, live: Live | None) -> None:
        self.set("live", live.model_dump_json() if live else None)

    def host_pin(self) -> str:
        pin = self.get("host_pin")
        if not pin:
            pin = f"{secrets.randbelow(900_000) + 100_000}"
            self.set("host_pin", pin)
        return pin

    # --- host logins ---------------------------------------------------------------

    def create_login(self) -> str:
        token = secrets.token_urlsafe(32)
        self.db.execute(
            "DELETE FROM host_logins WHERE created < ?", (time.time() - LOGIN_LIFETIME,)
        )
        self.db.execute("INSERT INTO host_logins VALUES (?, ?)", (hash_token(token), time.time()))
        return token

    def is_host(self, token: str | None) -> bool:
        if not token:
            return False
        row = self.db.execute(
            "SELECT 1 FROM host_logins WHERE token_hash = ? AND created > ?",
            (hash_token(token), time.time() - LOGIN_LIFETIME),
        ).fetchone()
        return row is not None

    def delete_login(self, token: str) -> None:
        self.db.execute("DELETE FROM host_logins WHERE token_hash = ?", (hash_token(token),))

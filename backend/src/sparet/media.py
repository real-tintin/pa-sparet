"""Uploaded images and sound clips, and moving whole games between machines."""

import io
import json
import re
import time
import zipfile
from pathlib import Path

from .models import AUDIO_TYPES, IMAGE_TYPES, Game, media_fields, media_names, new_id

MAX_FILE = 25 * 1024 * 1024
MAX_IMPORT = 500 * 1024 * 1024
NAME = re.compile(r"^[0-9a-f]{32}\.(" + "|".join(IMAGE_TYPES + AUDIO_TYPES) + ")$")


class MediaError(Exception):
    pass


def detect_type(data: bytes) -> str | None:
    """Trust the content, not the file name. SVG is left out since it can carry scripts."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:4] == b"RIFF":
        return {b"WEBP": "webp", b"WAVE": "wav"}.get(data[8:12])
    if data.startswith(b"OggS"):
        return "ogg"
    if data[4:8] == b"ftyp" and data[8:11] in (b"M4A", b"mp4", b"iso"):
        return "m4a"
    if data.startswith(b"ID3") or (len(data) > 1 and data[0] == 0xFF and data[1] & 0xE6 == 0xE2):
        return "mp3"
    return None


class Media:
    def __init__(self, folder: Path):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def path(self, name: str) -> Path | None:
        path = self.folder / name
        return path if NAME.match(name) and path.is_file() else None

    def save(self, data: bytes) -> str:
        if len(data) > MAX_FILE:
            raise MediaError("Filen är för stor, högst 25 MB.")
        kind = detect_type(data)
        if kind is None:
            raise MediaError("Filtypen stöds inte. Använd JPG, PNG, WebP, GIF, MP3, M4A, OGG, WAV.")
        name = f"{new_id()}.{kind}"
        (self.folder / name).write_bytes(data)
        return name

    def remove_unused(self, used: set[str], older_than: float = 24 * 3600) -> None:
        """A day's grace, so files in a game that isn't saved yet are left alone."""
        for path in self.folder.iterdir():
            if (
                NAME.match(path.name)
                and path.name not in used
                and time.time() - path.stat().st_mtime > older_than
            ):
                path.unlink()


def export_game(game: Game, media: Media) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("game.json", game.model_dump_json(indent=2))
        for name in sorted(media_names(game)):
            path = media.path(name)
            if path:
                archive.write(path, f"media/{name}")
    return buffer.getvalue()


def import_game(data: bytes, media: Media) -> Game:
    """Always creates a new game with new file names, so nothing is overwritten."""
    saved: list[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = {info.filename: info for info in archive.infolist()}
            if sum(info.file_size for info in files.values()) > MAX_IMPORT:
                raise MediaError("Spelfilen är för stor.")
            if "game.json" not in files or files["game.json"].file_size > 5 * 1024 * 1024:
                raise MediaError("Filen är inte ett exporterat spel.")
            game = Game.model_validate(json.loads(archive.read("game.json")))
            game.id = new_id()
            renamed: dict[str, str] = {}
            for owner, field in list(media_fields(game)):
                old = getattr(owner, field)
                if old not in renamed:
                    info = files.get(f"media/{old}")
                    if info is None:
                        raise MediaError("En bild eller ljudfil saknas i spelfilen.")
                    if info.file_size > MAX_FILE:
                        raise MediaError("En fil i spelet är för stor.")
                    renamed[old] = media.save(archive.read(info))
                    saved.append(renamed[old])
                if renamed[old].rpartition(".")[2] != old.rpartition(".")[2]:
                    raise MediaError("En fil i spelet har fel filtyp.")
                setattr(owner, field, renamed[old])
            return game
    except (
        zipfile.BadZipFile,
        ValueError,
        RuntimeError,
        NotImplementedError,
    ) as e:
        _discard(media, saved)
        raise MediaError("Filen är inte ett giltigt exporterat spel.") from e
    except MediaError:
        _discard(media, saved)
        raise


def _discard(media: Media, names: list[str]) -> None:
    for name in names:
        (media.folder / name).unlink(missing_ok=True)

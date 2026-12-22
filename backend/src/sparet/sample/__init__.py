"""The game that is there the first time you start."""

import io
import json
import zipfile
from pathlib import Path

FOLDER = Path(__file__).parent


def sample_archive() -> bytes:
    """Pack the sample like an exported game, so it goes through the normal import."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("game.json", json.dumps(json.loads((FOLDER / "game.json").read_text())))
        for path in sorted((FOLDER / "media").glob("*.*")):
            archive.write(path, f"media/{path.name}")
    return buffer.getvalue()

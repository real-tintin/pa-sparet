import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path("/data")
    # Built frontend. Missing in development, where Vite serves it instead.
    static_dir: Path | None = None
    # Address the phones use, for example http://192.168.1.20:8000
    public_url: str | None = None
    # Chosen by the owner, otherwise one is generated and printed at start.
    host_pin: str | None = field(default=None, repr=False)
    dev: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        static = os.environ.get("STATIC_DIR")
        return cls(
            data_dir=Path(os.environ.get("DATA_DIR") or "/data"),
            static_dir=Path(static) if static else None,
            public_url=(os.environ.get("PUBLIC_URL") or "").rstrip("/") or None,
            host_pin=os.environ.get("HOST_PIN") or None,
            dev=bool(os.environ.get("DEV")),
        )

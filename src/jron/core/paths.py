import os
from pathlib import Path


def config_dir() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "jron"


def data_dir() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "jron"


def schema_path() -> Path:
    return config_dir() / "schema.yaml"


def db_path() -> Path:
    return data_dir() / "jron.db"

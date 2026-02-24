import os
from pathlib import Path


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME", "")
    return Path(base if base else Path.home() / ".config") / "jron"


def data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME", "")
    return Path(base if base else Path.home() / ".local" / "share") / "jron"


def schema_path() -> Path:
    return config_dir() / "schema.yaml"


def db_path() -> Path:
    return data_dir() / "jron.db"

import os
from pathlib import Path

APP_NAME = "tg-declutter"
ENV_API_ID_NAMES = ("TG_DECLUTTER_API_ID", "TELEGRAM_API_ID")
ENV_API_HASH_NAMES = ("TG_DECLUTTER_API_HASH", "TELEGRAM_API_HASH")


class ConfigError(RuntimeError):
    pass


def default_home() -> Path:
    return Path.home() / ".tg-declutter"


def resolve_home(home: str | None = None) -> Path:
    if home:
        return Path(home).expanduser().resolve()
    env_home = os.environ.get("TG_DECLUTTER_HOME")
    if env_home:
        return Path(env_home).expanduser().resolve()
    return default_home().resolve()


def ensure_home(home: Path) -> Path:
    home.mkdir(parents=True, exist_ok=True)
    (home / "exports").mkdir(exist_ok=True)
    return home


def env_file_path(home: Path) -> Path:
    return home / ".env"


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _first_setting(names: tuple[str, ...], file_values: dict[str, str]) -> str:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value.strip()
    for name in names:
        value = file_values.get(name)
        if value:
            return value.strip()
    return ""


def load_credentials(home: Path) -> tuple[int, str]:
    file_values = read_env_file(env_file_path(home))
    api_id_text = _first_setting(ENV_API_ID_NAMES, file_values)
    api_hash = _first_setting(ENV_API_HASH_NAMES, file_values)
    if not api_id_text or not api_hash:
        raise ConfigError(
            "Telegram API credentials are missing. Create "
            f"{env_file_path(home)} with TELEGRAM_API_ID and TELEGRAM_API_HASH, "
            "or set TG_DECLUTTER_API_ID/TG_DECLUTTER_API_HASH environment variables."
        )
    try:
        api_id = int(api_id_text)
    except ValueError as exc:
        raise ConfigError("Telegram API ID must be an integer.") from exc
    return api_id, api_hash


def write_env_template(home: Path) -> Path:
    path = env_file_path(home)
    if not path.exists():
        path.write_text("TELEGRAM_API_ID=\nTELEGRAM_API_HASH=\n", encoding="utf-8")
    return path

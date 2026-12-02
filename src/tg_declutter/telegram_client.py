from pathlib import Path

from telethon import TelegramClient

from .config import load_credentials


def session_base_path(home: Path) -> Path:
    return home / "tg-declutter"


def session_file_path(home: Path) -> Path:
    return home / "tg-declutter.session"


def make_client(home: Path) -> TelegramClient:
    api_id, api_hash = load_credentials(home)
    return TelegramClient(str(session_base_path(home)), api_id, api_hash)
